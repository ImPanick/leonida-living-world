from dataclasses import replace
import json
from pathlib import Path
import unittest

from leonida_living_world import Actor, Config, Features, Scene, WorldLimits
from leonida_living_world.districts import CATEGORIES, CRIME, District, DistrictRegistry, Environment, RandomStream, authored_profiles
from leonida_living_world.intentions import Intention
from leonida_living_world.inventory import AtomicStash, NativeUnavailable
from leonida_living_world.world import Choice, World
from leonida_living_world.world_scenario import WorldScenario, run_world


ROOT = Path(__file__).resolve().parents[1]
CONFIG = Config.load(ROOT / "configs/world.toml")
NO_ITEMS = replace(CONFIG, features=replace(CONFIG.features, inventory=False))
SCENE = Scene("world", "slot")


def cast():
    actors = [Actor("a@1", "npc"), Actor("b@1", "npc", 1000), Actor("c@1", "npc", 2000),
              Actor("d@1", "npc", 3000), Actor("e@1", "npc", 4000), Actor("p@1", "police", 50000),
              Actor("player@1", "player", -500)]
    archetypes = ["opportunist", "private", "helpful", "buyer", "dealer", "commuter", "private"]
    intents = [Intention(a.ref, "test_district", archetypes[i], mobility="driver" if i in {0, 2} else "pedestrian") for i, a in enumerate(actors)]
    return actors, intents


def forced(kind, config=NO_ITEMS):
    profile = District("test_district", 1, "Authored test district", gang_area=True, activity=10000, weights={kind: 100})
    return World(17, [profile], config), Environment(profile.id, 100)


class DistrictTests(unittest.TestCase):
    def test_density_time_and_weather_have_explicit_bounded_effects(self):
        district = District("d", 1, "Fictional district", gang_area=True, activity=3000,
                            weights={"gathering": 100, "fictional_deal": 100, "shelter": 100},
                            time_percent={"night": 150})
        day_chance, day = district.effective(Environment("d", 50), True)
        night_chance, night = district.effective(Environment("d", 50, "night"), True)
        _, rain = district.effective(Environment("d", 50, weather="rain"), True)
        self.assertEqual(day_chance, 1500)
        self.assertGreater(night_chance, day_chance)
        self.assertGreater(night["fictional_deal"], day["fictional_deal"])
        self.assertLess(rain["gathering"], day["gathering"])
        self.assertGreater(rain["shelter"], day["shelter"])
        self.assertEqual(district.effective(Environment("d", 0), True)[0], 0)
        self.assertEqual(district.effective(Environment("d", 100), False)[1]["fictional_deal"], 0)

    def test_authored_quiet_areas_have_distinct_life_mixtures(self):
        profiles = authored_profiles()
        mixtures = []
        for district in profiles[:2]:
            chance, weights = district.effective(Environment(district.id, 25), True)
            stream = RandomStream(19)
            counts = {}
            for _ in range(3000):
                if stream.below(10000) < chance:
                    selected = stream.weighted(weights)
                    counts[selected] = counts.get(selected, 0) + 1
            self.assertTrue(counts)
            self.assertGreater(sum(v for k, v in counts.items() if k not in CRIME), sum(v for k, v in counts.items() if k in CRIME))
            mixtures.append(counts)
        self.assertNotIn("traffic_courtesy", mixtures[0])
        self.assertIn("traffic_courtesy", mixtures[1])
        self.assertIn("gathering", mixtures[0])
        self.assertNotEqual(mixtures[0], mixtures[1])

    def test_profile_revisions_and_supplied_data_are_validated(self):
        profile = District("d", 1, "Fictional")
        registry = DistrictRegistry([profile])
        registry.replace(replace(profile, revision=2, activity=500))
        self.assertEqual(registry.get("d").activity, 500)
        with self.assertRaises(ValueError):
            registry.replace(profile)
        for kwargs in ({"locations": ["unknown"]}, {"activity": True}, {"weights": {"unknown": 1}},
                       {"weather_percent": {"rain": 1001}}, {"label": "invalid\nlabel"}):
            with self.assertRaises(ValueError):
                District(**{**{"id": "d", "revision": 1, "label": "Fictional"}, **kwargs})

    def test_fixed_stream_is_repeatable_and_invalid_weights_do_not_run(self):
        first, second = RandomStream(4), RandomStream(4)
        self.assertEqual([first.below(10000) for _ in range(100)], [second.below(10000) for _ in range(100)])
        self.assertIsNone(first.weighted({"nothing": 0}))
        self.assertNotEqual(RandomStream(4).below(10000), RandomStream(5).below(10000))


class WorldTests(unittest.TestCase):
    def test_every_authored_category_has_a_bounded_abstract_lifecycle(self):
        for category in CATEGORIES:
            with self.subTest(category=category):
                world, environment = forced(category)
                actors, intents = cast()
                start = world.step("start", SCENE, actors, intents, environment, 0)
                self.assertTrue(world.active, start)
                encounter = next(iter(world.active.values()))
                self.assertEqual(encounter.category, category)
                self.assertTrue(all(world.actors[r].role == "npc" for r in encounter.participants))
                self.assertFalse(start["effects"][0]["forced_combat"])
                finished = world.step("end", SCENE, actors, intents, environment, encounter.due_ms)
                self.assertTrue(any(e["kind"] == "encounter_completed" and e["id"] == encounter.id for e in finished["effects"]))
                self.assertTrue(all(e["kind"] not in {"attack", "spawn", "wanted_change"} for r in finished["rules"] for e in r["effects"]))

    def test_actor_preferences_and_goals_are_independent(self):
        world, environment = forced("fictional_deal")
        actors, intents = cast()
        result = world.step("start", SCENE, actors, intents, environment, 0)
        encounter = next(iter(world.active.values()))
        self.assertEqual(world.intents[encounter.participants[0]].archetype, "dealer")
        self.assertEqual(world.intents[encounter.participants[1]].archetype, "buyer")
        self.assertGreater(len({m["goal"] for m in result["intentions"].values()}), 1)

    def test_traffic_and_breakdowns_require_supplied_driver_roles(self):
        for category in ("traffic_yield", "traffic_courtesy", "breakdown"):
            world, environment = forced(category)
            actors, intents = cast()
            pedestrian_intents = [replace(i, mobility="pedestrian") for i in intents]
            world.step("pedestrians", SCENE, actors, pedestrian_intents, environment, 0)
            self.assertFalse(world.active)
            world.step("drivers", SCENE, actors, intents, environment, 5000)
            encounter = next(iter(world.active.values()))
            self.assertEqual(world.intents[encounter.participants[0]].mobility, "driver")

    def test_no_automatic_player_or_police_participation(self):
        world, environment = forced("greeting")
        actors, intents = cast()
        world.step("f0", SCENE, actors, intents, environment, 0)
        self.assertTrue(all(world.actors[r].role == "npc" for e in world.active.values() for r in e.participants))

    def test_unwilling_busy_protected_and_nonambient_npcs_are_excluded(self):
        for change in ("unwilling", "busy", "protected", "nonambient"):
            world, environment = forced("greeting")
            actors, intents = cast()
            actors = [a for a in actors if a.role == "npc"]
            intents = [i for i in intents if i.actor in {a.ref for a in actors}]
            if change == "unwilling":
                intents = [replace(i, willingness=0) for i in intents]
            else:
                field, value = {"busy": ("available", False), "protected": ("protected", True), "nonambient": ("ambient", False)}[change]
                actors = [replace(a, **{field: value}) for a in actors]
            result = world.step("f0", SCENE, actors, intents, environment, 0)
            self.assertFalse(world.active)
            self.assertIn("no_willing_local_pair", result["reasons"])

    def test_mission_or_unknown_native_context_cancels_without_award(self):
        for unsafe in (replace(SCENE, mission_active=True), replace(SCENE, menu_open=True),
                       replace(SCENE, mode="offline"), replace(SCENE, mode="online"), replace(SCENE, mode="unknown")):
            world, environment = forced("robbery")
            actors, intents = cast()
            world.step("start", SCENE, actors, intents, environment, 0)
            result = world.step("unsafe", unsafe, actors, intents, environment, 5000)
            self.assertEqual(result["status"], "blocked")
            self.assertFalse(world.active)
            self.assertFalse(any(e["kind"] in {"encounter_started", "encounter_completed"} for e in result["effects"]))

    def test_missing_reused_protected_or_departed_participant_cancels_scene(self):
        for change in ("missing", "reused", "protected", "distant", "district"):
            world, environment = forced("robbery")
            actors, intents = cast()
            world.step("start", SCENE, actors, intents, environment, 0)
            encounter = next(iter(world.active.values()))
            ref = encounter.participants[0]
            if change == "missing":
                actors = [a for a in actors if a.ref != ref]; intents = [i for i in intents if i.actor != ref]
            elif change == "reused":
                new_ref = ref.replace("@1", "@2")
                actors = [replace(a, ref=new_ref) if a.ref == ref else a for a in actors]
                intents = [replace(i, actor=new_ref) if i.actor == ref else i for i in intents]
            elif change == "protected":
                actors = [replace(a, protected=True) if a.ref == ref else a for a in actors]
            elif change == "distant":
                actors = [replace(a, x_mm=100000) if a.ref == ref else a for a in actors]
            else:
                other = District("elsewhere", 1, "Elsewhere")
                world.registry._profiles[other.id] = other
                intents = [replace(i, district=other.id) if i.actor == ref else i for i in intents]
            result = world.step("changed", SCENE, actors, intents, environment, 500)
            self.assertTrue(any(e["id"] == encounter.id and e["kind"] == "encounter_cancelled" for e in result["effects"]))

    def test_profile_update_cancels_stale_scene_and_duplicate_update_is_idempotent(self):
        world, environment = forced("greeting")
        actors, intents = cast()
        world.step("start", SCENE, actors, intents, environment, 0)
        update = replace(world.registry.get(environment.district), revision=2, activity=0)
        first = world.step("update", SCENE, actors, intents, environment, 1000, update=update)
        self.assertFalse(world.active)
        self.assertTrue(any(e["kind"] == "encounter_cancelled" for e in first["effects"]))
        replay = world.step("update", SCENE, actors, intents, environment, 1000, update=update)
        self.assertEqual(replay["status"], "duplicate")
        self.assertEqual(replay["effects"], [])

    def test_session_slot_and_large_time_jumps_cancel_backlog(self):
        for scene, at_ms in ((replace(SCENE, session_id="new"), 0), (replace(SCENE, save_slot="other"), 0), (SCENE, 30001)):
            world, environment = forced("greeting")
            actors, intents = cast()
            world.step("start", SCENE, actors, intents, environment, 0)
            original = next(iter(world.active))
            result = world.step("reset", scene, actors, intents, environment, at_ms)
            self.assertIn("session_or_time_reset", result["reasons"])
            self.assertFalse(any(e["kind"] == "encounter_completed" and e["id"] == original for e in result["effects"]))

    def test_global_district_actor_and_history_caps(self):
        profiles = [District(d, 1, d, activity=10000, weights={"gathering": 100}) for d in ("one", "two")]
        actors = [Actor(f"n{i}@1", "npc", i % 16 * 100) for i in range(32)]
        intents = [Intention(a.ref, "one" if i < 16 else "two") for i, a in enumerate(actors)]
        config = replace(NO_ITEMS, world=WorldLimits(max_active=3, max_per_district=2, max_history=2, interval_ms=250, actor_cooldown_ms=1000))
        world = World(3, profiles, config)
        for i in range(240):
            world.step(f"f{i}", SCENE, actors, intents, Environment("one" if i % 2 else "two", 100), i * 250)
            self.assertLessEqual(len(world.active), 3)
            self.assertTrue(all(sum(e.district == d for e in world.active.values()) <= 2 for d in ("one", "two")))
            participants = [r for e in world.active.values() for r in e.participants]
            self.assertEqual(len(set(participants)), len(participants))
            self.assertLessEqual(len(world.history), 2)

    def test_replay_backpressure_does_not_freeze_existing_completion(self):
        config = replace(NO_ITEMS, world=replace(NO_ITEMS.world, max_seen_frames=1))
        world, environment = forced("greeting", config)
        actors, intents = cast()
        world.step("start", SCENE, actors, intents, environment, 0)
        encounter = next(iter(world.active.values()))
        result = world.step("finish", SCENE, actors, intents, environment, encounter.due_ms)
        self.assertEqual(result["status"], "limited")
        self.assertTrue(any(e["kind"] == "encounter_completed" for e in result["effects"]))

    def test_duplicate_conflicting_frames_and_returned_data_do_not_replay_work(self):
        world, environment = forced("greeting")
        actors, intents = cast()
        first = world.step("f", SCENE, actors, intents, environment, 0)
        first["effects"][0]["participants"].clear()
        self.assertTrue(next(iter(world.active.values())).participants)
        self.assertEqual(world.step("f", SCENE, actors, intents, environment, 0)["status"], "duplicate")
        with self.assertRaises(ValueError):
            world.step("f", SCENE, actors, intents, replace(environment, density=20), 0)

    def test_actor_order_and_same_seed_produce_identical_outputs(self):
        actors, intents = cast()
        outputs = []
        for ordered_a, ordered_i in ((actors, intents), (list(reversed(actors)), list(reversed(intents)))):
            world, environment = forced("greeting")
            outputs.append([world.step(f"f{i}", SCENE, ordered_a, ordered_i, environment, i * 1000) for i in range(30)])
        self.assertEqual(outputs[0], outputs[1])

    def test_ambient_and_crime_opt_ins_fail_closed(self):
        actors, intents = cast()
        world, environment = forced("robbery", Config())
        self.assertEqual(world.step("f0", SCENE, actors, intents, environment, 0)["status"], "ignored")
        self.assertFalse(world.active)
        config = replace(NO_ITEMS, features=replace(NO_ITEMS.features, crime_events=False, encounter_loot=False))
        world, environment = forced("robbery", config)
        world.step("f0", SCENE, actors, intents, environment, 0)
        self.assertFalse(world.active)
        with self.assertRaises(ValueError):
            World(3, authored_profiles(), CONFIG, NativeUnavailable())


class ChoiceTests(unittest.TestCase):
    def load(self, name):
        return WorldScenario.load(ROOT / "examples/world" / (name + ".json"), CONFIG)

    def test_all_world_fixtures_match_and_conserve(self):
        for path in sorted((ROOT / "examples/world").glob("*.json")):
            with self.subTest(path=path.name):
                report = run_world(WorldScenario.load(path, CONFIG), CONFIG, True)
                self.assertEqual(report["expectation_failures"], [])
                self.assertTrue(report["conservation_passed"])
                self.assertFalse(report["native_verified"])

    def test_intervention_preserves_original_crime_without_player_reward_or_crime(self):
        report = run_world(self.load("robbery_intervention"), CONFIG, True)
        police = [e for s in report["steps"] for r in s["rules"] for e in r["effects"] if e["kind"] == "police_response"]
        self.assertEqual({e["target"] for e in police}, {"robber@1"})
        self.assertEqual(report["inventory_before"]["bags"], report["inventory_after"]["bags"])

    def test_secondary_robbery_is_player_attributed_then_restitution_does_not_erase_it(self):
        report = run_world(self.load("robbery_secondary_and_return"), CONFIG, True)
        police = [e for s in report["steps"] for r in s["rules"] for e in r["effects"] if e["kind"] == "police_response"]
        self.assertEqual({e["target"] for e in police}, {"robber@1", "player@1"})
        self.assertEqual(report["summary"]["transactions"], 3)
        self.assertTrue(all(c["remaining"] == 0 for c in report["inventory_after"]["claims"].values()))
        self.assertEqual(report["inventory_after"]["bags"]["player_stash"]["items"], {})

    def test_dealer_transfer_uses_existing_stash_and_deduplicates_completion(self):
        report = run_world(self.load("dealer_stash"), CONFIG, True)
        self.assertEqual(report["summary"]["transactions"], 1)
        self.assertEqual(report["steps"][3]["status"], "duplicate")
        self.assertEqual(report["inventory_after"]["bags"]["player_stash"]["items"]["fictional_contraband"], 1)

    def test_missing_stash_refuses_without_creating_it_or_crime(self):
        raw = json.loads((ROOT / "examples/world/dealer_stash.json").read_text())
        for intent in raw["intentions"]:
            if intent["actor"] == "player@1":
                intent.pop("stash")
        raw["bags"] = [b for b in raw["bags"] if b["id"] != "player_stash"]
        raw.pop("expectations")
        report = run_world(WorldScenario.from_dict(raw, CONFIG), CONFIG)
        self.assertEqual(report["summary"]["transactions"], 0)
        self.assertEqual(report["summary"]["started"], 0)
        self.assertNotIn("player_stash", report["inventory_after"]["bags"])

    def test_mission_at_completion_cancels_registered_transfer(self):
        scenario = self.load("dealer_stash")
        frames = (scenario.frames[0], replace(scenario.frames[1], at_ms=4000, scene=replace(scenario.frames[1].scene, mission_active=True)))
        report = run_world(replace(scenario, frames=frames), CONFIG)
        self.assertEqual(report["summary"]["transactions"], 0)
        self.assertEqual(report["inventory_before"], report["inventory_after"])

    def test_rob_robber_requires_a_committed_claim_and_existing_stash(self):
        raw = json.loads((ROOT / "examples/world/robbery_secondary_and_return.json").read_text())
        raw["frames"] = raw["frames"][:1] + [{**raw["frames"][2], "at_ms": 1000}]
        raw.pop("expectations")
        report = run_world(WorldScenario.from_dict(raw, CONFIG), CONFIG)
        self.assertEqual(report["summary"]["transactions"], 0)
        self.assertIn("no_verified_property_claim", report["steps"][1]["reasons"])

    def test_quiet_life_contains_multiple_noncrime_encounter_types(self):
        report = run_world(self.load("quiet_life"), CONFIG)
        categories = {e["category"] for step in report["steps"] for e in step["effects"] if e["kind"] == "encounter_started"}
        self.assertGreaterEqual(len(categories), 4)
        self.assertFalse(categories & set(CRIME))


if __name__ == "__main__":
    unittest.main()
