"""Deterministic ambient encounters and optional conserved simulated outcomes."""

from collections import OrderedDict
from copy import deepcopy
from dataclasses import asdict, dataclass
from itertools import combinations

from .config import Config
from .districts import BURGLARY, CRIME, MASK, District, DistrictRegistry, Environment, RandomStream
from .encounter_loot import EncounterLoot
from .engine import Engine
from .intentions import Intention, Motive, preferences
from .inventory import AtomicStash, Move, Plan, canonical
from .model import Actor, Event, Scene, identifier, integer, reference
from .rules import distance_squared


DURATIONS = {"greeting": 2000, "argument": 4000, "gathering": 8000, "lost_property": 4000,
             "breakdown": 6000, "help": 4000, "pedestrian_yield": 2000, "pedestrian_pause": 3000,
             "traffic_yield": 2000, "traffic_courtesy": 3000, "shelter": 4000,
             "fictional_deal": 4000, "theft": 3000, "mugging": 4000, "robbery": 5000,
             "dealer_mugging": 4000, "restitution": 3000, "secondary_robbery": 4000}
DURATIONS.update({kind: 8000 for kind in BURGLARY})
DURATIONS.update(intercept_burglary=2000, intercept_robbery=2000)

ACTIONS = {"greeting": "exchange_greeting", "argument": "disagree_then_disengage", "gathering": "pause_for_group_chat",
           "lost_property": "return_original_property", "breakdown": "pause_and_request_help", "help": "offer_assistance",
           "pedestrian_yield": "give_way", "pedestrian_pause": "pause_without_obstruction",
           "traffic_yield": "yield_to_local_participant", "traffic_courtesy": "courtesy_pause", "shelter": "seek_supplied_shelter"}


def stable_seed(seed, text):
    for character in text:
        seed = (seed * 131 + ord(character)) & MASK
    return seed


@dataclass(frozen=True, slots=True)
class Choice:
    kind: str
    actor: str
    target: str | None = None
    encounter: str | None = None

    def __post_init__(self):
        if self.kind not in {"dealer_mugging", "ignore", "help_victim", "rob_robber", "intercept_loot"}:
            raise ValueError("unknown abstract player choice")
        reference(self.actor)
        if self.kind == "dealer_mugging":
            reference(self.target)
            if self.encounter is not None:
                raise ValueError("dealer request cannot reference an original encounter")
        else:
            identifier(self.encounter, "original encounter")
            if self.target is not None:
                raise ValueError("branch choices resolve their target from the original encounter")


@dataclass(slots=True)
class Encounter:
    id: str
    category: str
    district: str
    revision: int
    participants: tuple[str, ...]
    roles: tuple[str, ...]
    bindings: tuple[tuple, ...]
    started_ms: int
    due_ms: int
    expires_ms: int
    plan: Plan | None = None
    state: str = "active"
    reason: str | None = None
    original: str | None = None
    location: str | None = None
    origin_district: str | None = None

    def public(self):
        return {"id": self.id, "category": self.category, "district": self.district,
                "profile_revision": self.revision, "participants": list(self.participants),
                "started_ms": self.started_ms, "due_ms": self.due_ms, "state": self.state,
                "reason": self.reason, "original": self.original,
                "location_profile": self.location, "origin_district": self.origin_district}


class World:
    def __init__(self, seed, profiles, config=None, inventory: AtomicStash | None = None):
        self.seed = integer(seed, "seed", maximum=MASK)
        self.registry = DistrictRegistry(profiles)
        self.config = config or Config()
        self.inventory = inventory
        if self.config.features.inventory and not isinstance(inventory, AtomicStash):
            raise ValueError("inventory opt-in requires the standalone atomic simulation adapter")
        self.rules = Engine(self.config)
        self.random = RandomStream(self.seed)
        self.epoch = None
        self.now_ms = None
        self.sequence = 0
        self.tick_sequence = 0
        self.last_schedule_ms = -10**12
        self.active: dict[str, Encounter] = {}
        self.history: OrderedDict[str, Encounter] = OrderedDict()
        self.cooldowns: dict[str, int] = {}
        self.motives: dict[str, Motive] = {}
        self.streams: dict[str, RandomStream] = {}
        self.seen = {}
        self.loot = EncounterLoot()
        self.next_global_ms = 0
        self.next_area_ms = {}
        self.next_crime_ms = {}
        self.starts = []

    def _reset(self, reason):
        for encounter in list(self.active.values()):
            self._finish(encounter, "cancelled", reason)
        self.history.clear()
        self.cooldowns.clear()
        self.motives.clear()
        self.streams.clear()
        self.seen.clear()
        self.rules.reset()
        self.random = RandomStream(self.seed)
        self.last_schedule_ms = -10**12
        self._clear_schedule()
        self.next_global_ms = self.at_ms + self.config.world.global_cooldown_ms

    def _clear_schedule(self):
        self.next_global_ms = 0
        self.next_area_ms.clear()
        self.next_crime_ms.clear()
        self.starts.clear()

    def _signature(self, scene, actors, intentions, environment, request, update):
        return canonical({"scene": asdict(scene), "actors": sorted((asdict(a) for a in actors), key=lambda a: a["ref"]),
                          "intentions": sorted((asdict(i) for i in intentions), key=lambda i: i["actor"]),
                          "environment": asdict(environment), "request": asdict(request) if request else None,
                          "update": {"id": update.id, "revision": update.revision, "label": update.label,
                                     "gang_area": update.gang_area, "activity": update.activity,
                                     "weights": dict(update.weights), "time_percent": dict(update.time_percent),
                                     "weather_percent": dict(update.weather_percent), "locations": update.locations,
                                     "regional_weights": dict(update.regional_weights)} if update else None})

    def step(self, frame_id, scene: Scene, actors, intentions, environment: Environment, at_ms,
             request: Choice | None = None, update: District | None = None):
        identifier(frame_id, "frame id")
        integer(at_ms, "world time")
        if not isinstance(scene, Scene) or not isinstance(environment, Environment):
            raise ValueError("world requires validated scene and environment")
        if not isinstance(actors, (list, tuple)) or len(actors) > self.config.limits.max_actors or any(not isinstance(a, Actor) for a in actors):
            raise ValueError("world actor budget/type")
        if not isinstance(intentions, (list, tuple)) or len(intentions) > 64 or any(not isinstance(i, Intention) for i in intentions):
            raise ValueError("at most 64 validated intentions are allowed")
        if request is not None and not isinstance(request, Choice) or update is not None and not isinstance(update, District):
            raise ValueError("invalid world request or district update")
        actors_by_ref = {a.ref: a for a in actors}
        intents = {i.actor: i for i in intentions}
        if len({a.ref.rsplit('@', 1)[0] for a in actors}) != len(actors) or len(intents) != len(intentions):
            raise ValueError("duplicate actor handle or intention")
        if not set(intents) <= set(actors_by_ref):
            raise ValueError("intentions must reference the current actor generation")
        self.registry.get(environment.district)
        for intention in intentions:
            self.registry.get(intention.district)
            if intention.home_district is not None:
                self.registry.get(intention.home_district)
        signature = self._signature(scene, actors, intentions, environment, request, update)
        self.effects, self.rule_results, self.reasons = [], [], set()
        self.scene, self.actors, self.intents, self.at_ms = scene, actors_by_ref, intents, at_ms
        self.environment = environment
        self.work = {"intent_checks": 0, "pair_checks": 0, "lifecycle_checks": 0}
        epoch = (scene.session_id, scene.save_slot)
        if self.epoch == epoch and self.now_ms is not None and at_ms < self.now_ms:
            raise ValueError("world time must be monotonic in a session")
        if not scene.safe:
            self._reset("unsafe_context")
            self.epoch, self.now_ms = epoch, at_ms
            self.reasons.add("unsafe_context")
            return self._result(frame_id, "blocked")
        if self.config.features.inventory and self.inventory.scope != scene.save_slot:
            self._reset("inventory_scope_mismatch")
            self.epoch, self.now_ms = epoch, at_ms
            self.reasons.add("inventory_scope_mismatch")
            return self._result(frame_id, "blocked")
        if self.epoch != epoch or self.now_ms is not None and at_ms - self.now_ms > self.config.timing.time_jump_ms:
            if self.epoch is not None:
                self._reset("session_or_time_reset")
                self.reasons.add("session_or_time_reset")
            self.epoch = epoch
        self._validate_bindings()
        self.seen = {k: v for k, v in self.seen.items() if v[0] > at_ms}
        if frame_id in self.seen:
            if self.seen[frame_id][1] != signature:
                raise ValueError("conflicting world frame id")
            self.reasons.add("duplicate_frame")
            return self._result(frame_id, "duplicate")
        self.now_ms = at_ms
        if update is not None:
            if update.revision <= self.registry.get(update.id).revision:
                raise ValueError("district revision must increase")
            self.registry.replace(update)
            self.effects.append({"kind": "district_updated", "district": update.id, "revision": update.revision})
        self.cooldowns = {k: v for k, v in self.cooldowns.items() if k in self.actors and v > at_ms}
        self.motives = {k: v for k, v in self.motives.items() if k in self.intents}
        self.streams = {k: v for k, v in self.streams.items() if k in self.intents}
        self._progress()
        self.tick_sequence += 1
        self.rule_results.append(self.rules.step(scene, actors, Event(f"tick_{self.tick_sequence}", "advance"), at_ms))
        if len(self.seen) >= min(self.config.limits.max_seen_events, self.config.world.max_seen_frames):
            self.reasons.add("world_replay_budget")
            return self._result(frame_id, "limited")
        self.seen[frame_id] = (at_ms + self.config.world.replay_ttl_ms, signature)
        if not self.config.features.ambient:
            self.reasons.add("ambient_disabled")
            return self._result(frame_id, "ignored")
        self._refresh_intentions()
        self.starts = [time for time in self.starts if time + self.config.world.event_window_ms > at_ms]
        if request is not None:
            self._choice(request)
        elif at_ms - self.last_schedule_ms >= self.config.world.interval_ms:
            self.last_schedule_ms = at_ms
            if not environment.visibility_known or not environment.scene_visible:
                self.reasons.add("scene_not_visible")
            elif at_ms < self.next_global_ms or at_ms < self.next_area_ms.get(environment.district, 0):
                self.reasons.add("area_or_global_cooldown")
            elif len(self.starts) >= self.config.world.max_starts_per_window:
                self.reasons.add("event_window_budget")
            elif len(self.active) >= self.config.world.max_active or sum(e.district == environment.district for e in self.active.values()) >= self.config.world.max_per_district:
                self.reasons.add("encounter_capacity")
            else:
                district = self.registry.get(environment.district)
                chance, weights = district.effective(environment, self.config.features.crime_events)
                if at_ms < self.next_crime_ms.get(environment.district, 0):
                    for kind in CRIME:
                        weights[kind] = 0
                if self.random.below(10000) >= chance:
                    self.reasons.add("quiet_opportunity")
                else:
                    kind = self.random.weighted(weights)
                    participants = self._select(kind) if kind else ()
                    if participants:
                        if self._start(kind, participants):
                            self.next_global_ms = at_ms + self.config.world.global_cooldown_ms
                            self.next_area_ms[environment.district] = at_ms + self.config.world.district_cooldown_ms
                            if kind in CRIME:
                                self.next_crime_ms[environment.district] = at_ms + self.config.world.crime_cooldown_ms
                            self.starts.append(at_ms)
                    else:
                        self.reasons.add("no_willing_local_pair")
        else:
            self.reasons.add("schedule_interval")
        return self._result(frame_id, "handled" if self.effects or any(r["effects"] for r in self.rule_results) else "ignored")

    def _validate_bindings(self):
        if not self.config.features.inventory:
            return
        bags = self.inventory.snapshot()["bags"]
        for intention in self.intents.values():
            for name, kind in (("pocket", "pocket"), ("stock", "stock"), ("stash", "stash"), ("property_bag", "lost_property")):
                bag_id = getattr(intention, name)
                if bag_id is not None and (bag_id not in bags or bags[bag_id]["owner"] != intention.actor or bags[bag_id]["kind"] != kind):
                    raise ValueError("bag binding must be an existing correctly owned bag of the requested kind")

    def _reserved(self):
        return {ref for encounter in self.active.values() for ref in encounter.participants}

    def _refresh_intentions(self):
        reserved = self._reserved()
        for ref, intention in sorted(self.intents.items()):
            self.work["intent_checks"] += 1
            motive = self.motives.setdefault(ref, Motive())
            stream = self.streams.setdefault(ref, RandomStream(stable_seed(self.seed, ref)))
            if ref in reserved or self.at_ms < self.cooldowns.get(ref, 0) or not self.actors[ref].eligible:
                continue
            if self.at_ms - motive.last_refresh_ms >= 5000:
                motive.need = min(1000, motive.need + 25)
                motive.goal = stream.weighted(preferences(intention.archetype))
                motive.last_refresh_ms = self.at_ms

    def _select(self, kind):
        reserved = self._reserved()
        available = [ref for ref, actor in sorted(self.actors.items()) if actor.role == "npc" and actor.eligible and actor.available and actor.visible and
                     ref in self.intents and self.intents[ref].district == self.environment.district and
                     self.intents[ref].willingness and ref not in reserved and self.at_ms >= self.cooldowns.get(ref, 0) and self._in_view_range(actor)]
        weights = {}
        for ref in available:
            intention, motive = self.intents[ref], self.motives[ref]
            multiplier = preferences(intention.archetype)[kind]
            if kind in {"traffic_yield", "traffic_courtesy", "breakdown"} and intention.mobility != "driver":
                multiplier = 0
            if kind in {"pedestrian_yield", "pedestrian_pause", "shelter"} and intention.mobility != "pedestrian":
                multiplier = 0
            regional = self.registry.get(self.environment.district).regional_weights
            region_factor = regional[intention.archetype] if intention.home_district is None or intention.home_district == intention.district else 100
            weights[ref] = multiplier * max(1, region_factor) * intention.willingness * (100 + motive.need) * (3 if motive.goal == kind else 1)
        first = self.random.weighted(weights)
        if first is None:
            return ()
        others = []
        for ref in available:
            self.work["pair_checks"] += 1
            if ref == first or distance_squared(self.actors[first], self.actors[ref]) > 6000**2:
                continue
            if kind == "fictional_deal" and self.intents[ref].archetype != "buyer":
                continue
            if kind in {"traffic_yield", "traffic_courtesy"} and self.intents[ref].mobility != "driver":
                continue
            if kind == "lost_property" and self.config.features.inventory and any(self.intents[r].property_bag for r in available) and not self.intents[ref].property_bag:
                continue
            others.append(ref)
        if kind == "gathering" and len(others) < 2 or not others:
            return ()
        second = self.random.weighted({ref: self.intents[ref].willingness for ref in others})
        participants = [first, second]
        if kind == "gathering":
            third = self.random.weighted({ref: self.intents[ref].willingness for ref in others if ref != second and
                                         distance_squared(self.actors[second], self.actors[ref]) <= 6000**2})
            if third is None:
                return ()
            participants.append(third)
        return tuple(participants)

    def _moves(self, category, participants, original):
        a, b = (self.intents[ref] for ref in participants[:2])
        if category == "fictional_deal":
            return (Move(a.stock, b.pocket, "fictional_contraband", 1), Move(b.pocket, a.pocket, "fictional_credit", 1)), "exchange", None
        if category in {"theft", "mugging", "robbery"}:
            return (Move(b.pocket, a.pocket, "fictional_credit", 1),), "loss", None
        if category == "dealer_mugging":
            return (Move(b.stock, a.stash, "fictional_contraband", 1),), "loss", None
        if category == "lost_property" and b.property_bag and b.pocket:
            return (Move(b.property_bag, b.pocket, "keepsake", 1),), "return_property", None
        if category in {"restitution", "secondary_robbery"}:
            claim = self.inventory.snapshot()["claims"].get(original)
            if not claim or claim["remaining"] <= 0:
                raise ValueError("no unconsumed verified property claim")
            destination = claim["victim_bag"] if category == "restitution" else a.stash
            return (Move(claim["custodian_bag"], destination, claim["item"], claim["remaining"]),), ("restitution" if category == "restitution" else "secondary_loss"), original
        return (), "exchange", None

    def _start(self, category, participants, original=None):
        if len(self.active) >= self.config.world.max_active or sum(e.district == self.environment.district for e in self.active.values()) >= self.config.world.max_per_district:
            self.reasons.add("encounter_capacity")
            return None
        self.sequence += 1
        prefix = stable_seed(self.seed, self.scene.session_id + ":" + self.scene.save_slot)
        encounter_id = f"e{prefix:016x}_{self.sequence}"
        district = self.registry.get(self.environment.district)
        due = self.at_ms + DURATIONS[category]
        encounter = Encounter(encounter_id, category, district.id, district.revision, participants,
                              tuple(self.actors[r].role for r in participants),
                              tuple(self.intents[r].bindings() for r in participants), self.at_ms, due, due + 10000,
                              original=original, origin_district=self.intents[participants[0]].home_district)
        if category in BURGLARY:
            encounter.location = "residential" if category == "residential_burglary" else "commercial" if category == "commercial_burglary" else district.locations[self.random.below(len(district.locations))]
            if self.config.features.encounter_loot and not self.loot.allocate(encounter_id):
                self.reasons.add("synthetic_loot_budget")
                return None
        if self.config.features.inventory:
            try:
                moves, outcome, recovery = self._moves(category, participants, original)
                if moves:
                    encounter.plan = self.inventory.plan("op_" + encounter_id, encounter_id, moves, outcome, recovery)
                    self.inventory.register(encounter.plan, self.scene, participants, due, encounter.expires_ms)
            except ValueError as error:
                self.reasons.add("inventory_request_refused:" + str(error))
                return None
        if category in CRIME or category in {"dealer_mugging", "secondary_robbery", "intercept_robbery"}:
            offense = "mugging" if category == "dealer_mugging" else "robbery" if category in {"secondary_robbery", "intercept_robbery"} else category
            event = Event("crime_" + encounter_id, "crime", participants[0], participants[1], encounter_id, {"offense": offense})
            record = self.rules.step(self.scene, list(self.actors.values()), event, self.at_ms)
            self.rule_results.append(record)
            if encounter_id not in self.rules.incidents:
                if encounter.plan:
                    self.inventory.cancel(encounter_id)
                self.loot.release(encounter_id)
                self.reasons.add("incident_rule_capacity")
                return None
        self.active[encounter.id] = encounter
        self.effects.append({"kind": "encounter_started", **encounter.public(), "abstract_only": True,
                             "action": ACTIONS.get(category, "abstract_fictional_outcome"), "forced_combat": False})
        if category in {"greeting", "argument"}:
            response = self.rules.step(self.scene, list(self.actors.values()),
                                       Event("social_" + encounter_id, "greeting", participants[0], participants[1],
                                             details={"tone": "friendly" if category == "greeting" else "rude"}), self.at_ms)
            self.rule_results.append(response)
        return encounter

    def _finish(self, encounter, state, reason=None, receipt=None):
        encounter.state, encounter.reason = state, reason
        self.active.pop(encounter.id, None)
        self.history[encounter.id] = encounter
        while len(self.history) > self.config.world.max_history:
            self.history.popitem(last=False)
        if state != "completed" and encounter.plan and self.inventory:
            self.inventory.cancel(encounter.id)
        if state != "intercepted":
            self.loot.release(encounter.original if encounter.category in {"intercept_burglary", "intercept_robbery"} else encounter.id)
        for ref in encounter.participants:
            if ref in self.actors:
                self.cooldowns[ref] = self.at_ms + self.config.world.actor_cooldown_ms
            if ref in self.motives:
                self.motives[ref].need = max(0, self.motives[ref].need - 80)
                self.motives[ref].mood = "unsettled" if encounter.category in CRIME else "reassured" if encounter.category in {"help", "restitution"} else "neutral"
        effect = {"kind": "encounter_" + state, **encounter.public(), "reward_minted": False}
        if receipt is not None:
            effect["transaction"] = receipt
        self.effects.append(effect)

    def _progress(self):
        for encounter in list(self.active.values()):
            self.work["lifecycle_checks"] += 1
            valid = self.registry.get(encounter.district).revision == encounter.revision
            for index, ref in enumerate(encounter.participants):
                actor, intention = self.actors.get(ref), self.intents.get(ref)
                valid = valid and actor is not None and actor.eligible and actor.available and actor.visible and actor.role == encounter.roles[index] and self._in_view_range(actor)
                valid = valid and intention is not None and intention.willingness > 0 and intention.district == encounter.district and intention.bindings() == encounter.bindings[index]
            if valid:
                valid = all(distance_squared(self.actors[a], self.actors[b]) <= 6000**2 for a, b in combinations(encounter.participants, 2))
            if not valid or self.at_ms >= encounter.expires_ms:
                self._finish(encounter, "cancelled", "scene_or_profile_changed" if not valid else "completion_expired")
            elif self.at_ms >= encounter.due_ms:
                receipt = self.inventory.complete(encounter.plan, self.scene, list(self.actors.values()), self.at_ms) if encounter.plan else None
                if encounter.category in {"intercept_burglary", "intercept_robbery"}:
                    receipt = self.loot.award_verified_simulation(encounter.original, encounter.participants[0])
                committed = receipt is None or receipt["status"] == "committed"
                self._finish(encounter, "completed" if committed else "failed", None if committed else receipt["reason"], receipt)

    def _choice(self, request):
        player = self.actors.get(request.actor)
        intention = self.intents.get(request.actor)
        if not player or player.role != "player" or not player.eligible or not player.available or not intention or intention.district != self.environment.district:
            self.reasons.add("player_choice_unavailable")
            return
        if request.kind == "dealer_mugging":
            target = self.actors.get(request.target)
            target_intent = self.intents.get(request.target)
            if not self.config.features.crime_events or not self.registry.get(intention.district).gang_area or not target or target.role != "npc" or not target.eligible or not target.available or not target_intent or target_intent.archetype != "dealer" or target_intent.district != intention.district:
                self.reasons.add("dealer_choice_unavailable")
                return
            participants = (request.actor, request.target)
            if not self._request_local(participants, cooldown=True):
                return
            self._start("dealer_mugging", participants)
            return
        original = self.active.get(request.encounter) or self.history.get(request.encounter)
        if not original or original.category not in ("robbery", *BURGLARY) or original.district != intention.district:
            self.reasons.add("unknown_local_robbery")
            return
        if request.kind == "ignore":
            self.effects.append({"kind": "player_ignored", "encounter": original.id, "actor": request.actor})
            return
        if request.kind == "help_victim" and original.state == "active":
            if not self._request_local((request.actor, *original.participants), cooldown=False, allow_encounter=original.id):
                return
            self._finish(original, "cancelled", "voluntary_noncombat_intervention")
            self.effects.append({"kind": "voluntary_help", "actor": request.actor, "victim": original.participants[1],
                                 "original": original.id, "reward_minted": False, "forced_combat": False})
            return
        if original.category in BURGLARY:
            if request.kind not in {"intercept_loot", "rob_robber"} or not self.config.features.encounter_loot or original.state != "active":
                self.reasons.add("synthetic_interception_unavailable")
                return
            if not self._request_local((request.actor, *original.participants), cooldown=False, allow_encounter=original.id):
                return
            if original.id not in self.loot.snapshot()["escrow"]:
                self.reasons.add("no_encounter_owned_prop")
                return
            self._finish(original, "intercepted", "voluntary_interception")
            category = "intercept_robbery" if request.kind == "rob_robber" else "intercept_burglary"
            if not self._start(category, (request.actor, *original.participants), original.id):
                self.loot.release(original.id)
            return
        if request.kind == "intercept_loot":
            self.reasons.add("synthetic_interception_unavailable")
            return
        if not self.config.features.inventory:
            self.reasons.add("recovery_requires_atomic_inventory")
            return
        claim = self.inventory.snapshot()["claims"].get(original.id)
        if not claim or claim["remaining"] <= 0:
            self.reasons.add("no_verified_property_claim")
            return
        bags = self.inventory.snapshot()["bags"]
        custodian = bags[claim["custodian_bag"]]["owner"]
        if request.kind == "rob_robber" and (not self.config.features.crime_events or custodian != original.participants[0]):
            self.reasons.add("claim_no_longer_with_robber")
            return
        participants = tuple(dict.fromkeys((request.actor, custodian, original.participants[1])))
        if not self._request_local(participants, cooldown=False):
            return
        self._start("restitution" if request.kind == "help_victim" else "secondary_robbery", participants, original.id)

    def _request_local(self, participants, cooldown, allow_encounter=None):
        reserved = self._reserved()
        allowed = set(self.active[allow_encounter].participants) if allow_encounter in self.active else set()
        for ref in participants:
            actor, intention = self.actors.get(ref), self.intents.get(ref)
            if not actor or not actor.eligible or not actor.available or not actor.visible or not self._in_view_range(actor) or not intention or not intention.willingness or intention.district != self.environment.district:
                self.reasons.add("branch_participant_unavailable")
                return False
            # Intervention may observe its original active encounter without joining it.
            if ref in reserved - allowed or cooldown and self.at_ms < self.cooldowns.get(ref, 0):
                self.reasons.add("participant_reserved_or_cooling_down")
                return False
        if any(distance_squared(self.actors[a], self.actors[b]) > 6000**2 for a, b in combinations(participants, 2)):
            self.reasons.add("branch_outside_local_range")
            return False
        return True

    def _in_view_range(self, actor):
        if not self.environment.visibility_known or not self.environment.scene_visible:
            return False
        distance = (actor.x_mm-self.environment.focus_x_mm)**2 + (actor.y_mm-self.environment.focus_y_mm)**2
        return self.config.world.min_distance_mm**2 <= distance <= self.config.world.max_distance_mm**2

    def _result(self, frame_id, status):
        return {"frame_id": frame_id, "at_ms": self.at_ms, "status": status, "reasons": sorted(self.reasons),
                "effects": deepcopy(self.effects), "rules": self.rule_results,
                "active": [e.public() for e in self.active.values()],
                "intentions": {ref: {"goal": m.goal, "need": m.need, "mood": m.mood,
                                     "cooldown_until_ms": self.cooldowns.get(ref, 0)} for ref, m in sorted(self.motives.items())},
                "encounter_loot": self.loot.snapshot(),
                "state_counts": {"active": len(self.active), "history": len(self.history), "cooldowns": len(self.cooldowns),
                                 "intentions": len(self.motives), "seen_frames": len(self.seen)}, "work": dict(self.work)}
