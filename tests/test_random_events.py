"""Rare emergent events, protected rewards and actor-attributed fictional outcomes."""
from collections import Counter
from dataclasses import replace
from pathlib import Path
import unittest

from leonida_living_world import Actor, Scene
from leonida_living_world.config import Config, Features
from leonida_living_world.districts import BURGLARY, CRIME, District, Environment, RandomStream, authored_profiles
from leonida_living_world.encounter_loot import EncounterLoot, NativeLootUnavailable
from leonida_living_world.intentions import Intention
from leonida_living_world.inventory import AtomicStash, Bag
from leonida_living_world.world import Choice, World

ROOT = Path(__file__).resolve().parents[1]
CONFIG = Config.load(ROOT / "configs/world.toml")
CONFIG = replace(CONFIG, features=replace(CONFIG.features, encounter_loot=True))
SCENE = Scene("synthetic-field", "slot")


def sample(district, opportunities=100000, seed=171):
    stream = RandomStream(seed)
    chance, weights = district.effective(Environment(district.id, 50), True)
    counts = Counter()
    for _ in range(opportunities):
        if stream.below(10000) < chance:
            counts[stream.weighted(weights)] += 1
    return counts


def fixture(category="residential_burglary", config=CONFIG):
    destination = District("affluent", 1, "Fictional affluent setting", activity=10000, weights={category: 100})
    origin = District("origin", 1, "Fictional origin district", gang_area=True)
    actors = [Actor("offender@1", "npc"), Actor("resident@1", "npc", 1000, facing="west"),
              Actor("player@1", "player", -500), Actor("witness@1", "npc", -2000),
              Actor("officer@1", "police", 50000, facing="west"), Actor("officer2@1", "police", 60000, facing="west")]
    intents = [Intention("offender@1", "affluent", "opportunist", home_district="origin"),
               Intention("resident@1", "affluent", "resident"), Intention("player@1", "affluent", "private")]
    inventory = AtomicStash("slot", [Bag("saved_reward", "player@1", "stash", 10, {"keepsake": 3, "fictional_credit": 2}),
                                     Bag("mission_valuable", "resident@1", "pocket", 10, {"keepsake": 4})])
    world = World(17, [destination, origin], config, inventory if config.features.inventory else None)
    environment = Environment("affluent", 100)
    return world, actors, intents, environment, inventory


def start(world, actors, intents, environment):
    report = world.step("start", SCENE, actors, intents, environment, 0)
    assert len(world.active) == 1, report
    return next(iter(world.active))


class RandomEventTests(unittest.TestCase):
    def test_10000_full_world_opportunities_stay_rare_bounded_and_npc_led(self):
        config = Config(features=Features(ambient=True, crime_events=True, witnesses=True, police=True, victim_behavior=True))
        summaries = []
        for profile in (authored_profiles()[0], authored_profiles()[2]):
            actors = [Actor(f"n{i}@1", "npc", i*500) for i in range(5)]
            archetypes = ("opportunist", "resident", "helpful", "social", "commuter")
            intents = [Intention(a.ref, profile.id, archetypes[i], mobility="driver" if i==4 else "pedestrian") for i,a in enumerate(actors)]
            world = World(171, [profile], config)
            counts = Counter()
            for i in range(5000):
                report = world.step(f"f{i}", SCENE, actors, intents, Environment(profile.id, 50), i*5000)
                for event in report["effects"]:
                    if event["kind"] == "encounter_started":
                        counts[event["category"]] += 1
                        self.assertTrue(all(world.actors[r].role == "npc" for r in event["participants"]))
                self.assertLessEqual(len(world.active), 8)
                self.assertLessEqual(len(world.history), 128)
                self.assertLessEqual(len(world.starts), 3)
            self.assertTrue(0 < sum(counts.values()) < 100)
            self.assertLess(sum(counts[k] for k in CRIME), sum(counts.values()) / 4)
            summaries.append(counts)
        self.assertNotEqual(summaries[0], summaries[1])

    def test_positive_affluent_crime_is_not_rounded_out_by_weather_or_night(self):
        for district in authored_profiles()[:2]:
            for weather in ("clear", "rain", "storm"):
                for time in ("morning", "night"):
                    _, weights = district.effective(Environment(district.id, 50, time, weather), True)
                    self.assertGreater(sum(weights[k] for k in CRIME), 0)

    def test_large_sample_rare_nonzero_affluent_crime_and_life_predominance(self):
        profiles = authored_profiles()
        samples = [sample(d) for d in profiles]
        crimes = [sum(c[k] for k in CRIME) for c in samples]
        for counts, crime in zip(samples, crimes):
            self.assertGreater(sum(counts.values()), 100)
            self.assertLess(sum(counts.values()), 2000)  # <2% of opportunities at density 50
            self.assertGreater(sum(counts.values()) - crime, 4 * crime)
        self.assertTrue(0 < crimes[0] < crimes[2])
        self.assertTrue(0 < crimes[1] < crimes[2])
        self.assertNotEqual(samples[0], samples[1])
        self.assertEqual(samples[2], sample(profiles[2]))

    def test_distribution_tracks_configured_weights_with_deterministic_tolerance(self):
        stream = RandomStream(97)
        counts = Counter(stream.weighted({"greeting": 90, "robbery": 10}) for _ in range(100000))
        self.assertTrue(9500 < counts["robbery"] < 10500)

    def test_visibility_and_distance_prevent_spawning_fixed_scenes(self):
        for change in ("unseen", "unknown", "far", "hidden_actor", "near_exclusion"):
            config = CONFIG if change != "near_exclusion" else replace(CONFIG, world=replace(CONFIG.world, min_distance_mm=5000))
            world, actors, intents, env, inventory = fixture(config=config)
            self.addCleanup(inventory.close)
            if change == "unseen": env = replace(env, scene_visible=False)
            if change == "unknown": env = replace(env, visibility_known=False)
            if change == "far": env = replace(env, focus_x_mm=1000000)
            if change == "hidden_actor": actors = [replace(a, visible=False) for a in actors]
            world.step("start", SCENE, actors, intents, env, 0)
            self.assertFalse(world.active, change)
            self.assertEqual(world.loot.snapshot()["reserve"], 64)

    def test_density_zero_and_features_off_produce_no_random_encounters(self):
        for off in ("density", "module"):
            config = CONFIG if off == "density" else Config()
            world, actors, intents, env, inventory = fixture(config=config)
            self.addCleanup(inventory.close)
            if off == "density": env = replace(env, density=0)
            for i in range(100): world.step(f"f{i}", SCENE, actors, intents, env, i * 5000)
            self.assertFalse(world.active)
            self.assertEqual(world.sequence, 0)

    def test_window_budget_bounds_all_random_starts(self):
        limits = replace(CONFIG.world, global_cooldown_ms=0, district_cooldown_ms=0, crime_cooldown_ms=0,
                         max_starts_per_window=2, event_window_ms=60000)
        world, actors, intents, env, inventory = fixture("greeting", replace(CONFIG, world=limits))
        self.addCleanup(inventory.close)
        counts = 0
        for i in range(60):
            report = world.step(f"f{i}", SCENE, actors, intents, env, i * 1000)
            counts += sum(e["kind"] == "encounter_started" for e in report["effects"])
            self.assertLessEqual(len(world.starts), 2)
        self.assertEqual(counts, 2)

    def test_global_area_and_crime_cooldowns_are_independent(self):
        config = replace(CONFIG, world=replace(CONFIG.world, global_cooldown_ms=1000, district_cooldown_ms=2000, crime_cooldown_ms=120000))
        world, actors, intents, env, inventory = fixture("robbery", config)
        self.addCleanup(inventory.close)
        # No generic bag transfer in this test: the pure rule event can be observed.
        world.config = replace(config, features=replace(config.features, inventory=False))
        start(world, actors, intents, env)
        self.assertEqual(world.next_global_ms, 1000)
        self.assertEqual(world.next_area_ms["affluent"], 2000)
        self.assertEqual(world.next_crime_ms["affluent"], 120000)
        for i in range(1,30): world.step(f"f{i}", SCENE, actors, intents, env, i*1000)
        self.assertEqual(world.sequence, 1)

    def test_location_profiles_restrict_burglary_categories(self):
        district = District("d", 1, "Fictional commercial setting", locations=("commercial",),
                            weights={"residential_burglary": 10, "commercial_burglary": 10})
        _, weights = district.effective(Environment("d"), True)
        self.assertEqual(weights["residential_burglary"], 0)
        self.assertGreater(weights["commercial_burglary"], 0)


class BurglaryTests(unittest.TestCase):
    def test_all_categories_preserve_player_and_mission_valuables_when_ignored(self):
        for category in BURGLARY:
            world, actors, intents, env, inventory = fixture(category)
            self.addCleanup(inventory.close)
            before = inventory.snapshot()
            original = start(world, actors, intents, env)
            encounter = world.active[original]
            self.assertEqual(encounter.origin_district, "origin")
            self.assertTrue(all(world.actors[r].role == "npc" for r in encounter.participants))
            world.step("ignore", SCENE, actors, intents, env, 500, Choice("ignore", "player@1", encounter=original))
            report = world.step("end", SCENE, actors, intents, env, encounter.due_ms)
            self.assertEqual(inventory.snapshot(), before)
            self.assertEqual(world.loot.snapshot()["reserve"], 64)
            self.assertFalse(world.loot.snapshot()["escrow"])
            self.assertTrue(report["encounter_loot"]["conserved"])
            responses = [e for r in report["rules"] for e in r["effects"] if e["kind"] == "police_response"]
            self.assertTrue(responses)
            self.assertEqual({e["target"] for e in responses}, {"offender@1"})

    def test_help_cancels_without_award_or_forced_combat(self):
        world, actors, intents, env, inventory = fixture()
        self.addCleanup(inventory.close)
        before = inventory.snapshot()
        original = start(world, actors, intents, env)
        report = world.step("help", SCENE, actors, intents, env, 500, Choice("help_victim", "player@1", encounter=original))
        self.assertFalse(world.active)
        self.assertEqual(world.loot.snapshot()["reserve"], 64)
        self.assertEqual(inventory.snapshot(), before)
        self.assertTrue(any(e["kind"] == "voluntary_help" and not e["forced_combat"] for e in report["effects"]))

    def test_interception_has_one_timed_synthetic_award_and_never_edits_stash(self):
        world, actors, intents, env, inventory = fixture()
        self.addCleanup(inventory.close)
        before = inventory.snapshot()
        original = start(world, actors, intents, env)
        request = Choice("intercept_loot", "player@1", encounter=original)
        world.step("intercept", SCENE, actors, intents, env, 500, request)
        self.assertEqual(world.loot.snapshot()["awarded"], 0)
        world.step("complete", SCENE, actors, intents, env, 2500)
        for i in range(3,8): world.step(f"retry{i}", SCENE, actors, intents, env, i*1000, request)
        self.assertEqual(world.loot.snapshot()["awarded"], 1)
        self.assertEqual(len(world.loot.snapshot()["receipts"]), 1)
        self.assertTrue(world.loot.snapshot()["conserved"])
        self.assertEqual(inventory.snapshot(), before)

    def test_missing_reused_protected_busy_hidden_distant_or_changed_binding_cancels_award(self):
        for change in ("missing", "generation", "protected", "busy", "hidden", "distance", "origin", "unwilling", "mission", "profile", "session"):
            with self.subTest(change=change):
                world, actors, intents, env, inventory = fixture()
                self.addCleanup(inventory.close)
                before = inventory.snapshot()
                original = start(world, actors, intents, env)
                world.step("intercept", SCENE, actors, intents, env, 500, Choice("intercept_loot", "player@1", encounter=original))
                scene = SCENE
                update = None
                if change == "missing":
                    actors = [a for a in actors if a.ref != "offender@1"]
                    intents = [i for i in intents if i.actor != "offender@1"]
                elif change == "generation":
                    actors = [replace(a, ref="offender@2") if a.ref == "offender@1" else a for a in actors]
                    intents = [replace(i, actor="offender@2") if i.actor == "offender@1" else i for i in intents]
                elif change in {"protected", "busy", "hidden", "distance"}:
                    field, value = {"protected": ("protected", True), "busy": ("available", False), "hidden": ("visible", False), "distance": ("x_mm", 100000)}[change]
                    actors = [replace(a, **{field: value}) if a.ref == "offender@1" else a for a in actors]
                elif change == "origin": intents = [replace(i, home_district="affluent") if i.actor == "offender@1" else i for i in intents]
                elif change == "unwilling": intents = [replace(i, willingness=0) if i.actor == "offender@1" else i for i in intents]
                elif change == "mission": scene = replace(scene, mission_active=True)
                elif change == "session": scene = replace(scene, session_id="new-session")
                else: update = replace(world.registry.get("affluent"), revision=2, activity=0)
                world.step("cancel", scene, actors, intents, env, 2500, update=update)
                self.assertEqual(world.loot.snapshot()["awarded"], 0)
                self.assertFalse(world.loot.snapshot()["escrow"])
                self.assertEqual(world.loot.snapshot()["reserve"], 64)
                self.assertEqual(inventory.snapshot(), before)

    def test_robbing_burglars_adds_player_attribution_without_erasing_original(self):
        world, actors, intents, env, inventory = fixture()
        self.addCleanup(inventory.close)
        original = start(world, actors, intents, env)
        world.step("rob", SCENE, actors, intents, env, 500, Choice("rob_robber", "player@1", encounter=original))
        reports = [world.step(f"f{i}", SCENE, actors, intents, env, i*1000) for i in (2,3,8,15)]
        self.assertEqual({i.actor for i in world.rules.incidents.values()}, {"offender@1", "player@1"})
        targets = {e.get("target") for r in reports for record in r["rules"] for e in record["effects"] if e["kind"] == "police_response"}
        self.assertEqual(targets, {"offender@1", "player@1"})
        self.assertEqual(world.loot.snapshot()["awarded"], 1)

    def test_native_awards_always_fail_closed(self):
        receipt = NativeLootUnavailable().award("arbitrary_native_completion")
        self.assertEqual(receipt["status"], "refused")
        self.assertFalse(receipt["player_stash_modified"])


class SyntheticLedgerTests(unittest.TestCase):
    def test_conservation_cleanup_exact_once_and_receipt_capacity(self):
        pool = EncounterLoot(4, 2)
        self.assertTrue(pool.allocate("one"))
        self.assertTrue(pool.allocate("two"))
        self.assertFalse(pool.allocate("three"))
        pool.release("two");pool.release("two")
        first = pool.award_verified_simulation("one", "player@1")
        first["quantity"] = 999
        replay = pool.award_verified_simulation("one", "player@1")
        self.assertTrue(replay["duplicate"])
        self.assertEqual(replay["quantity"], 1)
        with self.assertRaises(ValueError): pool.award_verified_simulation("one", "other@1")
        self.assertTrue(pool.allocate("three"))
        pool.award_verified_simulation("three", "player@1")
        self.assertFalse(pool.allocate("four"))
        pool.release("one")
        self.assertTrue(pool.snapshot()["conserved"])
        self.assertEqual(pool.snapshot()["awarded"], 2)
        self.assertEqual(pool.snapshot()["reserve"], 2)


if __name__ == "__main__":
    unittest.main()
