"""Bounded session-only rule engine. All effects are inert proposals."""

from dataclasses import dataclass, field

from .config import Config
from .model import Actor, Effect, Event, Observation, Scene, integer
from .rules import TEXT, distance_squared, responsibility, social_response
from .witnesses import observe


@dataclass(slots=True)
class PairMemory:
    window_ms: int
    expires_ms: int
    last_response_ms: int = -10**12
    count: int = 0
    irritation: int = 0


@dataclass(slots=True)
class Incident:
    id: str
    kind: str
    actor: str
    target: str
    created_ms: int
    expires_ms: int
    fingerprint: tuple
    location: tuple[int, int]
    observations: tuple[Observation, ...]
    fault: dict
    offense: str | None = None
    injury: bool = False
    reported: set[str] = field(default_factory=set)
    apologized: set[str] = field(default_factory=set)
    aftermath_actions: set[tuple[str, str]] = field(default_factory=set)
    police_state: str = "pending"
    officer: str | None = None
    response_until_ms: int = 0


class Engine:
    """Process one caller-supplied snapshot/event at a time, in integer ms.

    No clock, thread, random source, game connection or filesystem is used.
    `step` requires complete actor snapshots, not incremental entity updates.
    """

    def __init__(self, config: Config | None = None):
        self.config = config or Config()
        self.reset()

    def reset(self):
        self.session = None
        self.now_ms = None
        self.seen: dict[str, tuple[int, tuple]] = {}
        self.pairs: dict[tuple[str, str, str], PairMemory] = {}
        self.incidents: dict[str, Incident] = {}
        self.officer_cooldowns: dict[str, int] = {}

    def state_counts(self):
        return {"seen_events": len(self.seen), "pairs": len(self.pairs),
                "incidents": len(self.incidents),
                "active_responses": sum(i.police_state == "responding" for i in self.incidents.values()),
                "officer_cooldowns": len(self.officer_cooldowns)}

    def step(self, scene: Scene, actors: list[Actor] | tuple[Actor, ...], event: Event, at_ms: int) -> dict:
        integer(at_ms, "at_ms")
        if not isinstance(scene, Scene) or not isinstance(event, Event):
            raise ValueError("step requires validated Scene and Event values")
        if not isinstance(actors, (list, tuple)):
            raise ValueError("actors must be a complete list of validated Actor snapshots")
        self.effects: list[Effect] = []
        self.reasons: set[str] = set()
        self.work = {"perception_checks": 0, "incident_checks": 0, "officer_checks": 0}
        self.actors = {}
        self.at_ms = at_ms
        self.event = event
        self.limited = False
        self.observations: tuple[Observation, ...] = ()

        # Block whole scenes. Never retain deferred work through unsafe context.
        if not scene.safe:
            self.reset()
            self.reasons.add("unsafe_context")
            return self._result("blocked")
        if len(actors) > self.config.limits.max_actors:
            self.reset()
            self.reasons.add("actor_budget")
            return self._result("blocked")
        if any(not isinstance(a, Actor) for a in actors):
            raise ValueError("actors must be a complete list of validated Actor snapshots")
        self.actors = {a.ref: a for a in actors}
        if len(self.actors) != len(actors):
            raise ValueError("duplicate actor reference in snapshot")
        # Two generations of one handle cannot both be current.
        if len({a.ref.rsplit("@", 1)[0] for a in actors}) != len(actors):
            raise ValueError("multiple current generations of the same actor")
        for ref in (event.actor, event.target, *event.details.get("occluded_from", ())):
            if ref is not None and ref not in self.actors:
                raise ValueError(f"event refers to absent actor: {ref}")
        epoch = (scene.session_id, scene.save_slot)
        if self.session != epoch:
            if self.session is not None:
                self.reasons.add("session_reset")
            self.reset()
            self.session = epoch
        if self.now_ms is not None:
            if at_ms < self.now_ms:
                raise ValueError("time must be monotonic within a session")
            if at_ms - self.now_ms > self.config.timing.time_jump_ms:
                self.reset()
                self.session = epoch
                self.reasons.add("time_jump_reset")
        self._prune(at_ms)
        participants = [self.actors[r] for r in (event.actor, event.target) if r]
        if any(not a.eligible for a in participants):
            # Strong conservative guard: no deferred actions survive this event.
            self.reset()
            self.session = epoch
            self.now_ms = at_ms
            self.reasons.add("protected_or_unowned_participant")
            return self._result("blocked")
        prior = self.seen.get(event.id)
        if prior:
            if prior[1] == event.fingerprint():
                self.reasons.add("duplicate_event")
                return self._result("duplicate")
            self.reasons.add("conflicting_event_id")
            return self._result("rejected")
        self.now_ms = at_ms
        if len(self.seen) >= self.config.limits.max_seen_events:
            self.reasons.add("event_memory_budget")
            # Refuse new input, but finite report/response lifetimes keep moving.
            self._service_reports()
            return self._result("limited")
        self.seen[event.id] = (at_ms + self.config.timing.memory_ttl_ms, event.fingerprint())

        # Existing reports have bounded priority over new social proposals.
        self._service_reports()
        created_incident = None
        feature = {"greeting": "social", "dialogue": "social", "sidewalk_blocked": "sidewalks",
                   "collision": "traffic", "aftermath": "aftermath", "crime": "witnesses"}.get(event.kind)
        if feature and not getattr(self.config.features, feature):
            self.reasons.add("feature_disabled")
        elif event.kind in {"greeting", "dialogue"}:
            self._social(event)
        elif event.kind == "sidewalk_blocked":
            self._sidewalk(event)
        elif event.kind in {"crime", "collision"}:
            created_incident = self._incident(event)
        elif event.kind == "aftermath":
            self._aftermath(event)
        else:
            self.reasons.add("no_action_required")
        # Direct police sight may report immediately; civilian reports wait.
        if created_incident is not None and created_incident.kind == "crime":
            self._service_reports((created_incident,))
        return self._result("limited" if self.limited else ("handled" if self.effects else "ignored"))

    def _result(self, status):
        return {"event_id": self.event.id, "at_ms": self.at_ms, "status": status,
                "reasons": sorted(self.reasons), "effects": [e.to_dict() for e in self.effects],
                "observations": [o.to_dict() for o in self.observations],
                "state_counts": self.state_counts(), "work": dict(self.work)}

    def _emit(self, kind, actor, target=None, incident_id=None, **data):
        if len(self.effects) >= self.config.limits.max_effects:
            self.reasons.add("effect_budget")
            self.limited = True
            return False
        if any(ref and (ref not in self.actors or not self.actors[ref].eligible) for ref in (actor, target)):
            self.reasons.add("stale_or_protected_effect_target")
            return False
        self.effects.append(Effect(kind, actor, target, incident_id, data))
        return True

    def _prune(self, at_ms):
        self.seen = {k: v for k, v in self.seen.items() if v[0] > at_ms}
        self.pairs = {k: v for k, v in self.pairs.items()
                      if v.expires_ms > at_ms and k[1] in self.actors and k[2] in self.actors
                      and self.actors[k[1]].eligible and self.actors[k[2]].eligible}
        self.incidents = {k: i for k, i in self.incidents.items()
                          if i.expires_ms > at_ms and not any(
                              ref in self.actors and not self.actors[ref].eligible for ref in (i.actor, i.target))}
        self.officer_cooldowns = {k: until for k, until in self.officer_cooldowns.items()
                                  if until > at_ms and k in self.actors and self.actors[k].eligible}
        # Release inert proposals if an assigned officer disappeared or became protected.
        for incident in self.incidents.values():
            if incident.police_state == "responding" and (
                incident.officer not in self.actors or not self.actors[incident.officer].eligible
            ):
                incident.police_state = "cancelled"

    def _pair(self, channel, responder, other):
        key = (channel, responder, other)
        pair = self.pairs.get(key)
        if pair is None:
            if len(self.pairs) >= self.config.limits.max_pairs:
                self.reasons.add("pair_memory_budget")
                self.limited = True
                return None
            pair = PairMemory(self.at_ms, self.at_ms + self.config.timing.memory_ttl_ms)
            self.pairs[key] = pair
        if self.at_ms - pair.window_ms >= self.config.timing.pair_window_ms:
            pair.window_ms = self.at_ms
            pair.count = 0
        pair.expires_ms = self.at_ms + self.config.timing.memory_ttl_ms
        return pair

    def _social(self, event):
        if distance_squared(self.actors[event.actor], self.actors[event.target]) > 6000**2:
            self.reasons.add("outside_social_range")
            return
        pair = self._pair("social", event.target, event.actor)
        if not pair:
            return
        if self.at_ms - pair.last_response_ms < self.config.timing.social_cooldown_ms:
            self.reasons.add("social_cooldown")
            return
        harm = any(event.actor not in i.apologized and
                   ((i.actor == event.actor and i.target == event.target) if i.kind == "crime" else
                    ({i.actor, i.target} == {event.actor, event.target} and event.actor in i.fault["responsible"]))
                   for i in self.incidents.values())
        style, text = social_response(event, pair.count, pair.irritation, harm)
        if self._emit("dialogue_response", event.target, event.actor, style=style, text=text):
            pair.last_response_ms = self.at_ms
            pair.count = min(pair.count + 1, 100)
            pair.irritation = min(5, pair.irritation + (event.details.get("tone") == "rude"))

    def _sidewalk(self, event):
        if distance_squared(self.actors[event.actor], self.actors[event.target]) > 4000**2:
            self.reasons.add("outside_sidewalk_range")
            return
        pair = self._pair("sidewalk", event.target, event.actor)
        if not pair:
            return
        if self.at_ms - pair.last_response_ms < self.config.timing.social_cooldown_ms:
            self.reasons.add("sidewalk_cooldown")
            return
        duration = event.details["blocked_for_ms"]
        if duration < 3000:
            action = "wait_for_space"
        elif duration >= 6000 and event.details["detour_available"]:
            action = "take_detour"
        elif duration >= 6000:
            action = "wait_for_space"
        else:
            action = "request_space"
        if self._emit(action, event.target, event.actor,
                      text=TEXT["space"][0] if action == "request_space" else ""):
            pair.last_response_ms = self.at_ms
            pair.count = min(100, pair.count + 1)

    def _incident(self, event):
        previous = self.incidents.get(event.incident_id)
        if previous:
            self.reasons.add("duplicate_incident" if previous.fingerprint == event.fingerprint() else "conflicting_incident_id")
            return
        if len(self.incidents) >= self.config.limits.max_incidents:
            self.reasons.add("incident_memory_budget")
            self.limited = True
            return
        obs, checks, truncated = ((), 0, False)
        if self.config.features.witnesses:
            obs, checks, truncated = observe(event, self.actors, self.at_ms,
                                            self.config.timing.report_delay_ms, self.config.limits.max_witnesses)
        self.work["perception_checks"] += checks
        self.observations = obs
        if truncated:
            self.reasons.add("witness_budget")
            self.limited = True
        fault = responsibility(event) if event.kind == "collision" else {}
        if event.kind == "collision" and not self._emit("collision_assessment", event.actor, event.target,
                                                      event.incident_id, **fault):
            return
        subject = self.actors[event.actor]
        incident = Incident(event.incident_id, event.kind, event.actor, event.target, self.at_ms,
                            self.at_ms + self.config.timing.memory_ttl_ms, event.fingerprint(),
                            (subject.x_mm, subject.y_mm), obs, fault,
                            event.details.get("offense"), event.details["injury"],
                            police_state="pending" if event.kind == "crime" else "not_applicable")
        self.incidents[incident.id] = incident
        if event.kind == "crime" and self.config.features.victim_behavior and incident.offense != "fictional_deal":
            self._emit("victim_response", event.target, incident_id=incident.id,
                       action="seek_assistance" if incident.offense in {"assault", "mugging", "robbery"} else "report_loss",
                       abstract_only=True)
        if event.kind == "collision":
            action = "check_for_injury" if incident.injury or event.details["impact_mm_s"] > 5000 else "exchange_details"
            self._emit(action, event.target, event.actor, incident.id, nonviolent=True)
        if self.config.features.aftermath:
            # One bounded bystander response. No manufactured aggression.
            helper = next((o.witness for o in obs if o.sense == "sight" and o.witness != event.target), None)
            if helper:
                self._emit("offer_help" if incident.injury else "express_concern", helper, event.target,
                           incident.id, original_context=event.kind)
        return incident

    def _aftermath(self, event):
        incident = self.incidents.get(event.incident_id)
        if not incident:
            self.reasons.add("unknown_incident")
            return
        if {event.actor, event.target} != {incident.actor, incident.target}:
            self.reasons.add("aftermath_participant_mismatch")
            return
        action = event.details["action"]
        key = (event.actor, action)
        if key in incident.aftermath_actions:
            self.reasons.add("duplicate_aftermath")
            return
        allowed_apology = event.actor == incident.actor if incident.kind == "crime" else event.actor in incident.fault["responsible"]
        if action == "apologize" and not allowed_apology:
            self.reasons.add("responsibility_unestablished")
            return
        if self._emit("aftermath_" + action, event.target, event.actor, incident.id,
                      text=TEXT["apology"][0] if action == "apologize" else "",
                      evidence_preserved=True):
            incident.aftermath_actions.add(key)
            if action == "apologize":
                incident.apologized.add(event.actor)
                pair = self.pairs.get(("social", event.target, event.actor))
                if pair:
                    pair.irritation = max(0, pair.irritation - 1)

    def _service_reports(self, incidents=None):
        if not self.config.features.witnesses:
            return
        officers = sorted((a for a in self.actors.values() if a.role == "police" and a.eligible and a.available),
                          key=lambda a: a.ref)
        active = sum(i.police_state == "responding" for i in self.incidents.values())
        for incident in sorted(self.incidents.values() if incidents is None else incidents,
                               key=lambda i: (i.created_ms, i.id)):
            self.work["incident_checks"] += 1
            if incident.kind != "crime":
                continue
            if incident.police_state == "responding" and self.at_ms >= incident.response_until_ms:
                if self._emit("police_response_complete", incident.officer, incident_id=incident.id):
                    incident.police_state = "resolved"
                    active -= 1
            if incident.police_state != "pending":
                continue
            if self.at_ms >= incident.created_ms + self.config.timing.report_expiry_ms:
                incident.police_state = "expired"
                continue
            for observation in incident.observations:
                if observation.witness in incident.reported or observation.report_at_ms > self.at_ms:
                    continue
                witness = self.actors.get(observation.witness)
                if not witness or not witness.eligible or not witness.can_report or not observation.can_report:
                    continue
                # The suspect is testimony data; never a task target for the witness.
                if self._emit("witness_report", witness.ref, incident_id=incident.id,
                              sense=observation.sense, confidence=observation.confidence,
                              observed_suspect=observation.suspect):
                    incident.reported.add(observation.witness)
            if not self.config.features.police or not incident.reported:
                continue
            if active >= self.config.limits.max_active_responses:
                self.reasons.add("police_capacity")
                continue
            identified = any(o.witness in incident.reported and o.confidence >= 75 and o.suspect == incident.actor
                             for o in incident.observations)
            suspect = self.actors.get(incident.actor)
            suspect_local = suspect is not None and (
                (suspect.x_mm - incident.location[0]) ** 2 + (suspect.y_mm - incident.location[1]) ** 2 <= 100000**2)
            target = suspect.ref if identified and suspect and suspect.eligible and suspect_local else None
            officer = None
            for candidate in officers:
                self.work["officer_checks"] += 1
                dx, dy = candidate.x_mm - incident.location[0], candidate.y_mm - incident.location[1]
                if candidate.ref != incident.actor and dx * dx + dy * dy <= 100000**2 and candidate.ref not in self.officer_cooldowns:
                    officer = candidate
                    break
            if officer is None:
                self.reasons.add("no_eligible_local_officer")
                continue
            action = "investigate_location" if target is None else (
                "separate_and_investigate" if incident.offense in {"assault", "dangerous_driving", "mugging", "robbery"} else "contact_and_investigate")
            if self._emit("police_response", officer.ref, target, incident.id, action=action,
                          offense=incident.offense, x_mm=incident.location[0], y_mm=incident.location[1],
                          duration_ms=self.config.timing.response_duration_ms, basis="identified_sight" if target else "location_report"):
                incident.police_state = "responding"
                active += 1
                incident.officer = officer.ref
                incident.response_until_ms = self.at_ms + self.config.timing.response_duration_ms
                self.officer_cooldowns[officer.ref] = incident.response_until_ms + self.config.timing.officer_cooldown_ms
