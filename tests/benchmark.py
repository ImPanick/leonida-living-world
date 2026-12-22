"""Optional dense synthetic measurement; never an in-game frame-cost claim."""

import argparse
from dataclasses import asdict
import json
from pathlib import Path
import platform
import statistics
import sys
import time
import tracemalloc

# Allow direct execution from a fresh extracted checkout.
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from leonida_living_world import Actor, Config, Engine, Event, Features, Scene


def measure():
    config = Config(features=Features(True, True, True, True, True, True))
    scene = Scene("benchmark", "synthetic-slot")
    actors = [Actor("offender@1", "npc"), Actor("victim@1", "player", 1000, 0, "west")]
    actors += [Actor(f"w{i}@1", "npc", -1000 - i * 100, 0) for i in range(8)]
    # Available officers outside the 100 m response radius force bounded scans.
    actors += [Actor(f"p{i}@1", "police", 150000 + i * 100, 0, "west") for i in range(54)]
    engine = Engine(config)
    cpu_us, wall_us = [], []
    maxima = {}
    operation_maxima = {}
    for i in range(2000):
        event = (Event(f"e{i}", "crime", "offender@1", "victim@1", f"incident{i}", {"offense": "theft"})
                 if i < 64 else Event(f"e{i}", "advance"))
        at_ms = i * 100 if i < 64 else 6400 + (i - 64) * 4
        cpu_start, wall_start = time.process_time_ns(), time.perf_counter_ns()
        result = engine.step(scene, actors, event, at_ms)
        cpu_us.append((time.process_time_ns() - cpu_start) / 1000)
        wall_us.append((time.perf_counter_ns() - wall_start) / 1000)
        for key, value in result["state_counts"].items():
            maxima[key] = max(maxima.get(key, 0), value)
        for key, value in result["work"].items():
            operation_maxima[key] = max(operation_maxima.get(key, 0), value)
        assert len(result["effects"]) <= config.limits.max_effects
    # Measure memory in a separate replay so tracing does not distort CPU timing.
    engine.reset()
    tracemalloc.start()
    for i in range(600):
        event = (Event(f"e{i}", "crime", "offender@1", "victim@1", f"incident{i}", {"offense": "theft"})
                 if i < 64 else Event(f"e{i}", "advance"))
        at_ms = i * 100 if i < 64 else 6400 + (i - 64) * 4
        engine.step(scene, actors, event, at_ms)
    current, peak = tracemalloc.get_traced_memory()
    tracemalloc.stop()

    def distribution(values):
        ordered = sorted(values)
        return {"p50": round(statistics.median(ordered), 2), "p95": round(ordered[int(len(ordered) * .95) - 1], 2),
                "p99": round(ordered[int(len(ordered) * .99) - 1], 2), "max": round(max(ordered), 2)}

    return {"evidence": "standalone_synthetic", "native_verified": False,
            "python": sys.version, "platform": platform.platform(), "steps": len(cpu_us), "actors": len(actors),
            "cpu_us": distribution(cpu_us), "wall_us": distribution(wall_us),
            "traced_current_bytes": current, "traced_peak_bytes": peak,
            "memory_replay_steps": 600, "memory_instrumentation": "separate_tracemalloc_replay",
            "state_maxima": maxima, "operation_maxima": operation_maxima, "limits": asdict(config.limits),
            "note": "Host measurement of this bounded fixture, not a real-time guarantee or GTA VI frame budget."}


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
