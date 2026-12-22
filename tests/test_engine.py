from dataclasses import replace
import random
import unittest

from leonida_living_world import Actor, Config, Engine, Event, Features, Limits, Scene
from leonida_living_world.rules import responsibility


ALL = Config(features=Features(True, True, True, True, True, True))
SCENE = Scene("test", "slot-a")
ACTORS = [Actor("a@1", "npc"), Actor("b@1", "player", 1000, 0, "west"),
          Actor("w@1", "npc", -5000, 0), Actor("p@1", "police", 40000, 0, "west")]


def crime(event_id="crime", incident="incident", **details):
    return Event(event_id, "crime", "a@1", "b@1", incident, {"offense": "assault", **details})


def greeting(event_id="g", **details):
    return Event(event_id, "greeting", "a@1", "b@1", details=details)


def advance(event_id="tick"):
    return Event(event_id, "advance")


def effects(result, kind):
    return [e for e in result["effects"] if e["kind"] == kind]


class EngineTests(unittest.TestCase):
    def test_all_features_are_opt_in(self):
        engine = Engine()
        for index, event in enumerate((greeting(), crime(), Event("c", "collision", "a@1", "b@1", "c"))):
            result = engine.step(SCENE, ACTORS, event, index)
            self.assertEqual(result["effects"], [])
            self.assertIn("feature_disabled", result["reasons"])
        self.assertEqual(engine.state_counts()["incidents"], 0)

    def test_repeated_harmless_greetings_are_bounded_and_noncriminal(self):
        engine = Engine(ALL)
        results = [engine.step(SCENE, ACTORS, greeting(f"g{i}"), t)
                   for i, t in enumerate((0, 1000, 5000, 10000, 15000, 20000, 25000, 30000))]
        responses = [e for r in results for e in r["effects"]]
        self.assertEqual(len(responses), 7)
        self.assertEqual(sum(e["data"]["style"] == "decline" for e in responses), 3)
        self.assertEqual({e["kind"] for e in responses}, {"dialogue_response"})
        self.assertEqual(engine.state_counts()["incidents"], 0)
        self.assertIn("social_cooldown", results[1]["reasons"])

    def test_original_dialogue_varies_and_handles_directions_and_decline(self):
        engine = Engine(ALL)
        friendly = [engine.step(SCENE, ACTORS, greeting(f"g{i}", tone="friendly"), i * 5000)
                    for i in range(3)]
        self.assertEqual(len({r["effects"][0]["data"]["text"] for r in friendly}), 3)
        for intent, expected in (("directions", "directions"), ("decline", "decline")):
            fresh = Engine(ALL).step(SCENE, ACTORS, Event("d", "dialogue", "a@1", "b@1", details={"intent": intent}), 0)
            self.assertEqual(fresh["effects"][0]["data"]["style"], expected)

    def test_rude_words_do_not_fabricate_crime_or_violence(self):
        engine = Engine(ALL)
        for i in range(20):
            result = engine.step(SCENE, ACTORS, greeting(f"r{i}", tone="rude"), i * 5000)
            self.assertEqual({e["kind"] for e in result["effects"]}, {"dialogue_response"})
            self.assertEqual(result["effects"][0]["data"]["style"], "cautious")
        self.assertEqual(engine.state_counts()["incidents"], 0)

    def test_social_and_sidewalk_proposals_stay_local(self):
        actors = [replace(a, x_mm=6001) if a.ref == "b@1" else a for a in ACTORS]
        for event, reason in ((greeting(), "outside_social_range"),
                              (Event("block", "sidewalk_blocked", "a@1", "b@1"), "outside_sidewalk_range")):
            result = Engine(ALL).step(SCENE, actors, event, 0)
            self.assertEqual(result["effects"], [])
            self.assertIn(reason, result["reasons"])
            self.assertEqual(result["state_counts"]["pairs"], 0)

    def test_sidewalk_has_wait_request_and_safe_detour(self):
        for duration, detour, expected in ((1000, False, "wait_for_space"), (4000, False, "request_space"),
                                           (8000, True, "take_detour"), (8000, False, "wait_for_space")):
            with self.subTest(duration=duration, detour=detour):
                engine = Engine(ALL)
                event = Event("block", "sidewalk_blocked", "a@1", "b@1",
                              details={"blocked_for_ms": duration, "detour_available": detour})
                result = engine.step(SCENE, ACTORS, event, 0)
                self.assertEqual([e["kind"] for e in result["effects"]], [expected])
                self.assertEqual(engine.state_counts()["incidents"], 0)
                again = engine.step(SCENE, ACTORS, replace(event, id="again"), 1000)
                self.assertIn("sidewalk_cooldown", again["reasons"])

    def test_collision_responsibility_matrix_and_role_parity(self):
        cases = [({"contact": "rear_end", "rear_actor": "actor"}, ["a@1"], "rear_contact"),
                 ({"contact": "rear_end", "rear_actor": "target"}, ["b@1"], "rear_contact"),
                 ({"contact": "parked", "moving_actor": "actor"}, ["a@1"], "moving_into_parked"),
                 ({"contact": "crossing", "right_of_way": "actor"}, ["b@1"], "yield_failure"),
                 ({"actor_breach": True}, ["a@1"], "single_breach"),
                 ({"actor_breach": True, "target_breach": True}, ["a@1", "b@1"], "shared_breach"),
                 ({}, [], "insufficient_evidence"),
                 ({"evidence_complete": False, "actor_breach": True}, [], "insufficient_evidence")]
        swapped = [replace(a, role="player" if a.ref == "a@1" else "npc") if a.ref in {"a@1", "b@1"} else a for a in ACTORS]
        for facts, expected, reason in cases:
            with self.subTest(facts=facts):
                event = Event("crash", "collision", "a@1", "b@1", "crash", {"evidence_complete": True, **facts})
                normal = Engine(ALL).step(SCENE, ACTORS, event, 0)
                reverse = Engine(ALL).step(SCENE, swapped, event, 0)
                self.assertEqual(normal, reverse)
                fault = effects(normal, "collision_assessment")[0]["data"]
                self.assertEqual(fault["responsible"], expected)
                self.assertEqual(fault["reason"], reason)

    def test_collision_does_not_automatically_become_a_crime(self):
        engine = Engine(ALL)
        event = Event("crash", "collision", "a@1", "b@1", "crash",
                      {"evidence_complete": True, "actor_breach": True, "injury": True, "impact_mm_s": 10000})
        result = engine.step(SCENE, ACTORS, event, 0)
        self.assertTrue(effects(result, "check_for_injury"))
        later = engine.step(SCENE, ACTORS, advance(), 2000)
        self.assertEqual(later["effects"], [])

    def test_mutating_a_returned_report_cannot_change_engine_responsibility(self):
        engine = Engine(ALL)
        event = Event("crash", "collision", "a@1", "b@1", "crash",
                      {"evidence_complete": True, "actor_breach": True})
        result = engine.step(SCENE, ACTORS, event, 0)
        effects(result, "collision_assessment")[0]["data"]["responsible"].clear()
        effects(result, "collision_assessment")[0]["data"]["shares_percent"].clear()
        self.assertEqual(engine.incidents["crash"].fault["responsible"], ["a@1"])
        self.assertEqual(engine.incidents["crash"].fault["shares_percent"], {"a@1": 100})

    def test_active_police_response_capacity_is_a_hard_ceiling(self):
        actors = ACTORS + [Actor(f"extra{i}@1", "police", 50000 + i * 1000, 0, "west") for i in range(5)]
        config = replace(ALL, limits=replace(ALL.limits, max_active_responses=2))
        engine = Engine(config)
        for i in range(4):
            engine.step(SCENE, actors, crime(f"c{i}", f"incident{i}"), i)
        result = engine.step(SCENE, actors, advance(), 2000)
        self.assertEqual(len(effects(result, "police_response")), 2)
        self.assertEqual(result["state_counts"]["active_responses"], 2)
        self.assertIn("police_capacity", result["reasons"])

    def test_context_and_apology_in_both_collision_participant_orders(self):
        for culprit in ("actor", "target"):
            engine = Engine(ALL)
            event = Event("crash", "collision", "a@1", "b@1", "crash",
                          {"evidence_complete": True, "contact": "rear_end", "rear_actor": culprit})
            engine.step(SCENE, ACTORS, event, 0)
            wrongdoer, other = ("a@1", "b@1") if culprit == "actor" else ("b@1", "a@1")
            greet = Event("g", "greeting", wrongdoer, other)
            first = engine.step(SCENE, ACTORS, greet, 5000)
            self.assertEqual(first["effects"][0]["data"]["style"], "cautious")
            apology = Event("a", "aftermath", wrongdoer, other, "crash", {"action": "apologize"})
            engine.step(SCENE, ACTORS, apology, 6000)
            second = engine.step(SCENE, ACTORS, replace(greet, id="g2"), 10000)
            self.assertEqual(second["effects"][0]["data"]["style"], "neutral")

    def test_apology_preserves_witness_evidence_and_reports(self):
        engine = Engine(ALL)
        engine.step(SCENE, ACTORS, crime(injury=True), 0)
        apology = Event("apology", "aftermath", "a@1", "b@1", "incident", {"action": "apologize"})
        result = engine.step(SCENE, ACTORS, apology, 500)
        self.assertTrue(result["effects"][0]["data"]["evidence_preserved"])
        duplicate = engine.step(SCENE, ACTORS, replace(apology, id="apology2"), 1000)
        self.assertIn("duplicate_aftermath", duplicate["reasons"])
        response = engine.step(SCENE, ACTORS, advance(), 1500)
        self.assertEqual(len(effects(response, "witness_report")), 2)
        self.assertEqual(effects(response, "police_response")[0]["target"], "a@1")

    def test_aftermath_requires_known_incident_correct_people_and_known_fault(self):
        engine = Engine(ALL)
        event = Event("apology", "aftermath", "a@1", "b@1", "incident")
        self.assertIn("unknown_incident", engine.step(SCENE, ACTORS, event, 0)["reasons"])
        engine.step(SCENE, ACTORS, Event("c", "collision", "a@1", "b@1", "incident"), 1000)
        mismatch = replace(event, id="a2", actor="w@1")
        self.assertIn("aftermath_participant_mismatch", engine.step(SCENE, ACTORS, mismatch, 2000)["reasons"])
        self.assertIn("responsibility_unestablished", engine.step(SCENE, ACTORS, replace(event, id="a3"), 3000)["reasons"])

    def test_civilian_report_delay_is_respected(self):
        engine = Engine(ALL)
        result = engine.step(SCENE, ACTORS, crime(), 0)
        self.assertEqual(len(result["observations"]), 2)
        self.assertFalse(effects(result, "police_response"))
        before = engine.step(SCENE, ACTORS, advance("t1"), 1499)
        self.assertFalse(effects(before, "witness_report"))
        after = engine.step(SCENE, ACTORS, advance("t2"), 1500)
        self.assertEqual(len(effects(after, "witness_report")), 2)
        self.assertEqual(len(effects(after, "police_response")), 1)

    def test_direct_police_sight_is_immediate(self):
        actors = [replace(a, x_mm=-6000, facing="east") if a.role == "police" else a for a in ACTORS]
        result = Engine(ALL).step(SCENE, actors, crime(), 0)
        self.assertEqual(len(effects(result, "witness_report")), 1)
        self.assertEqual(effects(result, "police_response")[0]["actor"], "p@1")

    def test_no_reporters_means_no_police_knowledge(self):
        actors = [replace(a, can_report=False) if a.role != "police" else a for a in ACTORS]
        engine = Engine(ALL)
        engine.step(SCENE, actors, crime(), 0)
        result = engine.step(SCENE, actors, advance(), 2000)
        self.assertEqual(result["effects"], [])

    def test_no_actor_in_perception_range_means_no_observations_or_response(self):
        actors = [Actor("a@1", "npc"), Actor("b@1", "npc", 1000000),
                  Actor("p@1", "police", 500000)]
        engine = Engine(ALL)
        first = engine.step(SCENE, actors, crime(offense="vandalism"), 0)
        self.assertEqual(first["observations"], [])
        later = engine.step(SCENE, actors, advance(), 2000)
        self.assertEqual(later["effects"], [])

    def test_submitted_testimony_survives_reporter_departure(self):
        unavailable = [replace(a, available=False) if a.role == "police" else a for a in ACTORS]
        engine = Engine(ALL)
        engine.step(SCENE, unavailable, crime(), 0)
        submitted = engine.step(SCENE, unavailable, advance("report"), 1500)
        self.assertEqual(len(effects(submitted, "witness_report")), 2)
        remaining = [a for a in ACTORS if a.ref not in {"b@1", "w@1"}]
        result = engine.step(SCENE, remaining, advance("dispatch"), 2000)
        self.assertEqual(len(effects(result, "witness_report")), 0)
        self.assertEqual(effects(result, "police_response")[0]["target"], "a@1")

    def test_hearing_only_produces_location_investigation_without_identification(self):
        engine = Engine(ALL)
        result = engine.step(SCENE, ACTORS, crime(occluded_from=["b@1", "w@1"]), 0)
        self.assertEqual({o["sense"] for o in result["observations"]}, {"hearing"})
        self.assertTrue(all(o["suspect"] is None for o in result["observations"]))
        later = engine.step(SCENE, ACTORS, advance(), 1500)
        response = effects(later, "police_response")[0]
        self.assertIsNone(response["target"])
        self.assertEqual(response["data"]["action"], "investigate_location")

    def test_police_response_is_identical_for_npc_and_player_offender(self):
        swapped = [replace(a, role="player" if a.ref == "a@1" else "npc") if a.ref in {"a@1", "b@1"} else a for a in ACTORS]
        for offense in ("assault", "theft", "vandalism", "dangerous_driving", "fictional_deal", "mugging", "robbery"):
            records = []
            for actors in (ACTORS, swapped):
                engine = Engine(ALL)
                first = engine.step(SCENE, actors, crime(offense=offense), 0)
                second = engine.step(SCENE, actors, advance(), 1500)
                records.append((first, second))
            self.assertEqual(records[0], records[1])

    def test_duplicate_events_and_incidents_do_not_duplicate_reports(self):
        engine = Engine(ALL)
        event = crime()
        engine.step(SCENE, ACTORS, event, 0)
        self.assertEqual(engine.step(SCENE, ACTORS, event, 0)["status"], "duplicate")
        same_incident = engine.step(SCENE, ACTORS, replace(event, id="duplicate-observer-event"), 1000)
        self.assertIn("duplicate_incident", same_incident["reasons"])
        dispatched = engine.step(SCENE, ACTORS, advance("t1"), 1500)
        later = engine.step(SCENE, ACTORS, advance("t2"), 2000)
        self.assertEqual(len(effects(dispatched, "police_response")), 1)
        self.assertEqual(later["effects"], [])

    def test_conflicting_event_and_incident_ids_do_not_replace_evidence(self):
        engine = Engine(ALL)
        event = crime()
        engine.step(SCENE, ACTORS, event, 0)
        conflict = replace(event, details={"offense": "theft"})
        self.assertEqual(engine.step(SCENE, ACTORS, conflict, 0)["status"], "rejected")
        conflict_incident = engine.step(SCENE, ACTORS, replace(conflict, id="other"), 500)
        self.assertIn("conflicting_incident_id", conflict_incident["reasons"])
        self.assertEqual(engine.incidents["incident"].offense, "assault")

    def test_disappeared_or_reused_witness_cannot_submit_a_pending_report(self):
        actors = [replace(a, can_report=False) if a.ref == "b@1" else a for a in ACTORS]
        for replacement in (None, Actor("w@2", "npc", -5000, 0), replace(actors[2], protected=True)):
            engine = Engine(ALL)
            engine.step(SCENE, actors, crime(), 0)
            changed = [a for a in actors if a.ref != "w@1"] + ([replacement] if replacement else [])
            result = engine.step(SCENE, changed, advance(), 1500)
            self.assertFalse(effects(result, "witness_report"))
            self.assertFalse(effects(result, "police_response"))

    def test_reused_offender_handle_never_becomes_a_police_target(self):
        engine = Engine(ALL)
        engine.step(SCENE, ACTORS, crime(), 0)
        actors = [replace(a, ref="a@2") if a.ref == "a@1" else a for a in ACTORS]
        result = engine.step(SCENE, actors, advance(), 1500)
        self.assertIsNone(effects(result, "police_response")[0]["target"])

    def test_departed_offender_produces_local_inquiry_instead_of_distant_target(self):
        engine = Engine(ALL)
        engine.step(SCENE, ACTORS, crime(), 0)
        actors = [replace(a, x_mm=100001) if a.ref == "a@1" else a for a in ACTORS]
        result = engine.step(SCENE, actors, advance(), 1500)
        response = effects(result, "police_response")[0]
        self.assertIsNone(response["target"])
        self.assertEqual(response["data"]["action"], "investigate_location")

    def test_no_available_police_does_not_spawn_or_target_the_player(self):
        actors = [replace(a, available=False) if a.role == "police" else a for a in ACTORS]
        engine = Engine(ALL)
        engine.step(SCENE, actors, crime(), 0)
        result = engine.step(SCENE, actors, advance(), 1500)
        self.assertEqual({e["kind"] for e in result["effects"]}, {"witness_report"})
        self.assertIn("no_eligible_local_officer", result["reasons"])

    def test_police_offender_cannot_investigate_itself(self):
        actors = [replace(a, role="police") if a.ref == "a@1" else replace(a, available=False) if a.ref == "p@1" else a for a in ACTORS]
        engine = Engine(ALL)
        engine.step(SCENE, actors, crime(), 0)
        result = engine.step(SCENE, actors, advance(), 1500)
        self.assertFalse(effects(result, "police_response"))

    def test_response_lifetime_officer_cooldown_and_delayed_second_response(self):
        engine = Engine(ALL)
        engine.step(SCENE, ACTORS, crime(), 0)
        engine.step(SCENE, ACTORS, advance("t1"), 1500)
        complete = engine.step(SCENE, ACTORS, advance("t2"), 5500)
        self.assertEqual(len(effects(complete, "police_response_complete")), 1)
        self.assertEqual(complete["state_counts"]["active_responses"], 0)
        engine.step(SCENE, ACTORS, crime("crime2", "incident2"), 6000)
        busy = engine.step(SCENE, ACTORS, advance("t3"), 7500)
        self.assertFalse(effects(busy, "police_response"))
        ready = engine.step(SCENE, ACTORS, advance("t4"), 15500)
        self.assertEqual(len(effects(ready, "police_response")), 1)

    def test_expired_report_cannot_trigger_late_response(self):
        unavailable = [replace(a, available=False) if a.role == "police" else a for a in ACTORS]
        engine = Engine(ALL)
        engine.step(SCENE, unavailable, crime(), 0)
        engine.step(SCENE, unavailable, advance("t1"), 1500)
        result = engine.step(SCENE, ACTORS, advance("t2"), 15000)
        self.assertFalse(effects(result, "police_response"))
        self.assertEqual(engine.incidents["incident"].police_state, "expired")

    def test_lost_or_protected_officer_releases_active_proposal(self):
        for changed in ([a for a in ACTORS if a.ref != "p@1"],
                        [replace(a, protected=True) if a.ref == "p@1" else a for a in ACTORS]):
            engine = Engine(ALL)
            engine.step(SCENE, ACTORS, crime(), 0)
            engine.step(SCENE, ACTORS, advance("t1"), 1500)
            result = engine.step(SCENE, changed, advance("t2"), 2000)
            self.assertEqual(result["state_counts"]["active_responses"], 0)
            self.assertEqual(result["effects"], [])

    def test_unsafe_modes_and_context_clear_pending_work(self):
        scenes = [replace(SCENE, mode=mode) for mode in ("offline", "online", "unknown")]
        scenes += [replace(SCENE, **{flag: True}) for flag in ("mission_active", "cutscene_active", "menu_open")]
        for unsafe in scenes:
            with self.subTest(scene=unsafe):
                engine = Engine(ALL)
                engine.step(SCENE, ACTORS, crime(), 0)
                blocked = engine.step(unsafe, ACTORS, advance("blocked"), 1000)
                self.assertEqual(blocked["status"], "blocked")
                self.assertEqual(blocked["effects"], [])
                self.assertTrue(all(v == 0 for v in blocked["state_counts"].values()))
                resumed = engine.step(SCENE, ACTORS, advance("resumed"), 2000)
                self.assertEqual(resumed["effects"], [])

    def test_protected_and_unowned_participants_fail_closed(self):
        for flag in ({"protected": True}, {"ambient": False}):
            actors = [replace(a, **flag) if a.ref == "b@1" else a for a in ACTORS]
            result = Engine(ALL).step(SCENE, actors, greeting(), 0)
            self.assertEqual(result["status"], "blocked")
            self.assertEqual(result["effects"], [])

    def test_save_slot_session_switch_and_time_jump_reset_memory(self):
        for scene, at_ms, reason in ((replace(SCENE, save_slot="slot-b"), 0, "session_reset"),
                                     (replace(SCENE, session_id="new"), 0, "session_reset"),
                                     (SCENE, 30001, "time_jump_reset")):
            engine = Engine(ALL)
            engine.step(SCENE, ACTORS, crime(), 0)
            result = engine.step(scene, ACTORS, advance(), at_ms)
            self.assertIn(reason, result["reasons"])
            self.assertEqual(result["effects"], [])
            self.assertEqual(result["state_counts"]["incidents"], 0)

    def test_nonmonotonic_time_and_invalid_snapshots_are_rejected(self):
        engine = Engine(ALL)
        engine.step(SCENE, ACTORS, greeting(), 100)
        with self.assertRaisesRegex(ValueError, "monotonic"):
            engine.step(SCENE, ACTORS, advance(), 99)
        for actors in (ACTORS + [ACTORS[0]], ACTORS + [replace(ACTORS[0], ref="a@2")], ACTORS[1:]):
            with self.assertRaises(ValueError):
                Engine(ALL).step(SCENE, actors, greeting(), 0)

    def test_actor_budget_clears_state_instead_of_truncating_actors(self):
        config = replace(ALL, limits=replace(ALL.limits, max_actors=3))
        result = Engine(config).step(SCENE, ACTORS, greeting(), 0)
        self.assertEqual(result["status"], "blocked")
        self.assertEqual(result["state_counts"]["pairs"], 0)

    def test_event_pair_and_incident_budgets_apply_backpressure(self):
        config = replace(ALL, limits=replace(ALL.limits, max_seen_events=1))
        engine = Engine(config)
        event = greeting()
        engine.step(SCENE, ACTORS, event, 0)
        self.assertEqual(engine.step(SCENE, ACTORS, event, 0)["status"], "duplicate")
        self.assertIn("event_memory_budget", engine.step(SCENE, ACTORS, advance(), 1)["reasons"])
        config = replace(ALL, limits=replace(ALL.limits, max_pairs=1, max_incidents=1))
        engine = Engine(config)
        engine.step(SCENE, ACTORS, greeting(), 0)
        second = engine.step(SCENE, ACTORS, replace(greeting(), id="g2", target="w@1"), 1)
        self.assertIn("pair_memory_budget", second["reasons"])
        engine.step(SCENE, ACTORS, crime(), 2)
        result = engine.step(SCENE, ACTORS, crime("c2", "i2"), 3)
        self.assertIn("incident_memory_budget", result["reasons"])
        self.assertEqual(result["state_counts"]["incidents"], 1)

    def test_effect_budget_does_not_commit_unemitted_dispatch(self):
        config = replace(ALL, limits=replace(ALL.limits, max_effects=1))
        engine = Engine(config)
        engine.step(SCENE, ACTORS, crime(), 0)
        results = [engine.step(SCENE, ACTORS, advance(f"t{i}"), 1500 + i) for i in range(3)]
        self.assertTrue(all(len(r["effects"]) <= 1 for r in results))
        self.assertEqual(results[0]["state_counts"]["active_responses"], 0)
        self.assertEqual(results[1]["state_counts"]["active_responses"], 0)
        self.assertEqual(sum(len(effects(r, "police_response")) for r in results), 1)

    def test_saturated_replay_memory_cannot_freeze_response_lifetimes(self):
        config = replace(ALL, limits=replace(ALL.limits, max_seen_events=2))
        engine = Engine(config)
        engine.step(SCENE, ACTORS, crime(), 0)
        engine.step(SCENE, ACTORS, advance("dispatch"), 1500)
        result = engine.step(SCENE, ACTORS, advance("complete"), 5500)
        self.assertEqual(result["status"], "limited")
        self.assertEqual(len(effects(result, "police_response_complete")), 1)
        self.assertEqual(result["state_counts"]["active_responses"], 0)
        self.assertEqual(result["state_counts"]["seen_events"], 2)

    def test_witness_capacity_prefers_sight_before_hearing(self):
        config = replace(ALL, limits=replace(ALL.limits, max_witnesses=1))
        result = Engine(config).step(SCENE, ACTORS, crime(occluded_from=["b@1"]), 0)
        self.assertEqual(len(result["observations"]), 1)
        self.assertEqual(result["observations"][0]["witness"], "w@1")
        self.assertEqual(result["status"], "limited")

    def test_actor_input_order_cannot_change_results(self):
        outputs = []
        for actors in (ACTORS, list(reversed(ACTORS))):
            engine = Engine(ALL)
            outputs.append([engine.step(SCENE, actors, crime(), 0), engine.step(SCENE, actors, advance(), 1500)])
        self.assertEqual(outputs[0], outputs[1])

    def test_seeded_dense_harmless_stream_stays_noncriminal_and_bounded(self):
        random_source = random.Random(171)
        actors = [Actor(f"n{i}@1", "npc", i * 100, 0) for i in range(60)]
        engine = Engine(ALL)
        for i in range(700):
            a, b = random_source.sample(actors, 2)
            event = Event(f"e{i}", random_source.choice(["greeting", "dialogue", "sidewalk_blocked"]), a.ref, b.ref)
            result = engine.step(SCENE, actors, event, i * 250)
            self.assertTrue(all(e["kind"] in {"dialogue_response", "wait_for_space"} for e in result["effects"]))
            counts = result["state_counts"]
            self.assertLessEqual(counts["pairs"], ALL.limits.max_pairs)
            self.assertLessEqual(counts["seen_events"], ALL.limits.max_seen_events)
            self.assertEqual(counts["incidents"], 0)


if __name__ == "__main__":
    unittest.main()
