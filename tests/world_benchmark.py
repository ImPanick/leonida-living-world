"""Host-only world/SQLite measurement; no native or real-time guarantee."""

from dataclasses import asdict
import argparse
import json
from pathlib import Path
import platform
import statistics
import sys
import time
import tracemalloc

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from leonida_living_world import Actor, Config, Scene
from leonida_living_world.districts import Environment, authored_profiles
from leonida_living_world.intentions import Intention
from leonida_living_world.inventory import AtomicStash, Bag
from leonida_living_world.world import World


def setup():
    root = Path(__file__).resolve().parents[1]
    config = Config.load(root / "configs/world.toml")
    profiles = authored_profiles()
    actors, intents, bags = [], [], []
    kinds = ("dealer", "buyer", "opportunist", "opportunist", "helpful", "helpful", "commuter",
             "commuter", "social", "social", "private", "private", "hurried", "helpful")
    for d, profile in enumerate(profiles):
        for i, archetype in enumerate(kinds):
            ref, pocket = f"n{d}_{i}@1", f"pocket_{d}_{i}"
            actors.append(Actor(ref, "npc", d * 200000 + i * 200))
            args = {"stock": f"stock_{d}"} if archetype == "dealer" else {}
            if d < 3 and i == 4:
                args["property_bag"] = f"property_{d}"
                bags.append(Bag(f"property_{d}", ref, "lost_property", 20, {"keepsake": 1}))
            intents.append(Intention(ref, profile.id, archetype, pocket=pocket,
                                      mobility="driver" if archetype == "commuter" else "pedestrian", **args))
            bags.append(Bag(pocket, ref, "pocket", 100, {"fictional_credit": 10}))
            if archetype == "dealer":
                bags.append(Bag(f"stock_{d}", ref, "stock", 100, {"fictional_contraband": 20}))
    actors += [Actor(f"police{i}@1", "police", i % 4 * 200000 + 40000, facing="west") for i in range(7)]
    actors.append(Actor("player@1", "player", -1000))
    bags.append(Bag("player_stash", "player@1", "stash", 100))
    intents.append(Intention("player@1", profiles[0].id, "private", stash="player_stash"))
    inventory = AtomicStash("benchmark-slot", bags)
    return World(171, profiles, config, inventory), actors, intents, profiles


def step(world, actors, intents, profiles, i):
    profile = profiles[i // 40 % len(profiles)]
    environment = Environment(profile.id, 75, ("morning", "afternoon", "evening", "night")[i // 100 % 4],
                              ("clear", "rain", "storm")[i // 80 % 3],
                              focus_x_mm=profiles.index(profile)*200000)
    return world.step(f"f{i}", Scene("world-benchmark", "benchmark-slot"), actors, intents, environment, i * 500)


def measure():
    world, actors, intents, profiles = setup()
    before = world.inventory.snapshot()
    wall, cpu, maxima, operations, effects = [], [], {}, {}, 0
    for i in range(2000):
        c, w = time.process_time_ns(), time.perf_counter_ns()
        report = step(world, actors, intents, profiles, i)
        cpu.append((time.process_time_ns()-c)/1000)
        wall.append((time.perf_counter_ns()-w)/1000)
        for key, value in report["state_counts"].items():
            maxima[key] = max(maxima.get(key, 0), value)
        for key, value in report["work"].items():
            operations[key] = max(operations.get(key, 0), value)
        effects = max(effects, len(report["effects"]) + sum(len(r["effects"]) for r in report["rules"]))
    after = world.inventory.snapshot()
    assert before["totals"] == after["totals"]
    world.inventory.close()
    memory_world, actors, intents, profiles = setup()
    tracemalloc.start()
    for i in range(600):
        step(memory_world, actors, intents, profiles, i)
    current, peak = tracemalloc.get_traced_memory()
    tracemalloc.stop()
    memory_world.inventory.close()

    def distribution(values):
        values = sorted(values)
        return {"p50": round(statistics.median(values), 2), "p95": round(values[int(.95*len(values))-1], 2),
                "p99": round(values[int(.99*len(values))-1], 2), "max": round(max(values), 2)}

    return {"evidence": "standalone_synthetic_world_sqlite", "native_verified": False,
            "python": sys.version, "platform": platform.platform(), "steps": 2000,
            "actors": len(actors), "bags": len(before["bags"]), "districts": len(profiles),
            "wall_us": distribution(wall), "cpu_us": distribution(cpu),
            "traced_peak_bytes": peak, "traced_current_bytes": current, "memory_replay_steps": 600,
            "state_maxima": maxima, "work_maxima": operations, "max_combined_effects": effects,
            "committed_operations": after["operations"], "conservation_passed": True,
            "world_limits": asdict(world.config.world),
            "note": "CPU excludes separate tracemalloc replay; SQLite native allocation, disk durability and GTA VI cost are not measured."}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path)
    args = parser.parse_args()
    result = json.dumps(measure(), indent=2, sort_keys=True) + "\n"
    if args.output:
        with args.output.open("x", encoding="utf-8") as stream:
            stream.write(result)
    else:
        print(result, end="")
