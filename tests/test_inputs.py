from dataclasses import replace
import json
from pathlib import Path
import tempfile
import unittest

from leonida_living_world import Actor, Config, Event, Features, Limits, Scene, Timing
from leonida_living_world.scenario import Scenario
from leonida_living_world.witnesses import observe


class InputTests(unittest.TestCase):
    def test_invalid_feature_dependency_unknown_setting_and_types(self):
        for data in ({"features": {"police": True}}, {"features": {"social": 1}}, {"extra": {}},
                     {"limits": {"max_actors": 65}}, {"limits": {"max_actors": True}},
                     {"limits": {"imaginary": 3}}, {"timing": {"report_delay_ms": 20000}}):
            with self.subTest(data=data), self.assertRaises(ValueError):
                Config.from_dict(data)

    def test_actor_references_coordinates_and_context_are_strict(self):
        for value in ("name", "name@0", "name@1000000", "../name@1", "a@1\n"):
            with self.assertRaises(ValueError):
                Actor(value, "npc")
        for kwargs in ({"x_mm": True}, {"x_mm": 0.5}, {"role": "mission"}, {"protected": "false"}):
            with self.assertRaises(ValueError):
                Actor("a@1", kwargs.get("role", "npc"), **{k: v for k, v in kwargs.items() if k != "role"})
        with self.assertRaises(ValueError):
            Scene("test", "slot", mission_active="false")

    def test_events_cannot_invent_unsupported_actions_or_untyped_facts(self):
        cases = [lambda: Event("e", "attack", "a@1", "b@1"),
                 lambda: Event("e", "crime", "a@1", "b@1", "i"),
                 lambda: Event("e", "crime", "a@1", "b@1", "i", {"offense": "greeting"}),
                 lambda: Event("e", "greeting", "a@1", "a@1"),
                 lambda: Event("e", "standing", "a@1", "b@1"),
                 lambda: Event("e", "advance", "a@1"),
                 lambda: Event("e", "greeting", "a@1", "b@1", details={"aggression": 100}),
                 lambda: Event("e", "collision", "a@1", "b@1", "i", {"evidence_complete": 1})]
        for case in cases:
            with self.assertRaises(ValueError):
                case()

    def test_event_details_are_copied_and_immutable(self):
        raw = {"offense": "theft", "occluded_from": ["w@1"]}
        event = Event("e", "crime", "a@1", "b@1", "i", raw)
        raw["occluded_from"].append("p@1")
        self.assertEqual(event.details["occluded_from"], ("w@1",))
        with self.assertRaises(TypeError):
            event.details["offense"] = "assault"

    def test_visibility_range_facing_occlusion_and_hearing_boundaries(self):
        event = Event("e", "crime", "a@1", "b@1", "i", {"offense": "theft"})
        subject, victim = Actor("a@1", "npc"), Actor("b@1", "player", 1000000)
        cases = [(Actor("w@1", "npc", -30000, 0), "sight"),
                 (Actor("w@1", "npc", -30001, 0), None),
                 (Actor("w@1", "npc", 20000, 0), "hearing"),
                 (Actor("w@1", "npc", 20001, 0), None),
                 (Actor("w@1", "npc", 0, 1000, "east"), "sight")]
        for witness, expected in cases:
            records, checks, _ = observe(event, {a.ref: a for a in (subject, victim, witness)}, 0, 1500, 8)
            actual = next((o.sense for o in records if o.witness == witness.ref), None)
            self.assertEqual(actual, expected)
            self.assertLessEqual(checks, 2)
        witness = Actor("w@1", "npc", -1000, 0)
        occluded = replace(event, details={"offense": "theft", "occluded_from": ["w@1"]})
        records, _, _ = observe(occluded, {a.ref: a for a in (subject, victim, witness)}, 0, 1500, 8)
        self.assertEqual(records[0].sense, "hearing")
        self.assertIsNone(records[0].suspect)

    def test_protected_or_unowned_actors_are_not_witnesses(self):
        event = Event("e", "crime", "a@1", "b@1", "i", {"offense": "theft"})
        actors = [Actor("a@1", "npc"), Actor("b@1", "player", 1000000),
                  Actor("w@1", "npc", -1000, 0, protected=True),
                  Actor("q@1", "npc", -2000, 0, ambient=False)]
        records, _, _ = observe(event, {a.ref: a for a in actors}, 0, 1500, 8)
        self.assertEqual(records, ())

    def test_json_duplicate_keys_nonfinite_and_oversized_inputs_fail(self):
        with tempfile.TemporaryDirectory() as temp:
            path = Path(temp) / "scenario.json"
            for content in ('{"schema_version":1,"schema_version":1}', '{"value":NaN}', "x" * (1024 * 1024 + 1)):
                path.write_text(content)
                with self.assertRaises(ValueError):
                    Scenario.load(path, Config())

    def test_unknown_schema_and_frame_fields_are_rejected(self):
        raw = {"schema_version": 1, "name": "case", "context": {"session_id": "s", "save_slot": "a"},
               "actors": [], "frames": [{"at_ms": 0, "event": {"id": "tick", "kind": "advance"}}]}
        self.assertEqual(len(Scenario.from_dict(raw, Config()).frames), 1)
        for changed in ({**raw, "schema_version": True}, {**raw, "schema_version": 2},
                        {**raw, "native": True}, {**raw, "frames": [{"at_ms": 0, "mystery": 1}]}):
            with self.assertRaises(ValueError):
                Scenario.from_dict(changed, Config())


if __name__ == "__main__":
    unittest.main()
