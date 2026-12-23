"""Bounded v2 world inputs and transparent standalone outcome checks."""

from collections import Counter
from dataclasses import dataclass
import json
from pathlib import Path

from .config import Config
from .districts import District, DistrictRegistry, Environment, authored_profiles
from .intentions import Intention
from .inventory import AtomicStash, Bag, ITEMS
from .model import Scene, identifier, integer
from .scenario import MAX_INPUT_BYTES, actor_list, construct, invalid_constant, unique_object
from .world import Choice, World


@dataclass(frozen=True, slots=True)
class WorldFrame:
    id: str
    at_ms: int
    scene: Scene
    actors: tuple
    intentions: tuple
    environment: Environment
    request: Choice | None
    update: District | None


@dataclass(frozen=True, slots=True)
class WorldScenario:
    name: str
    seed: int
    profiles: tuple
    bags: tuple
    frames: tuple[WorldFrame, ...]
    expectations: dict

    @classmethod
    def load(cls, path: Path, config):
        with path.open("rb") as stream:
            content = stream.read(MAX_INPUT_BYTES + 1)
        if len(content) > MAX_INPUT_BYTES:
            raise ValueError("world scenario exceeds 1 MiB")
        return cls.from_dict(json.loads(content.decode("utf-8"), object_pairs_hook=unique_object, parse_constant=invalid_constant), config)

    @classmethod
    def from_dict(cls, raw, config: Config):
        allowed = {"schema_version", "name", "seed", "context", "actors", "intentions", "environment", "districts", "bags", "frames", "expectations"}
        if not isinstance(raw, dict) or set(raw) - allowed or type(raw.get("schema_version")) is not int or raw.get("schema_version") != 2:
            raise ValueError("world scenario requires schema_version 2 and known fields")
        name = identifier(raw.get("name"), "world name")
        seed = integer(raw.get("seed"), "seed", maximum=2**64 - 1)
        profiles_raw = raw.get("districts")
        if profiles_raw is not None and (not isinstance(profiles_raw, list) or not 1 <= len(profiles_raw) <= 16):
            raise ValueError("world needs 1..16 fictional districts")
        profiles = tuple(construct(District, p) for p in profiles_raw) if profiles_raw is not None else tuple(authored_profiles())
        registry = DistrictRegistry(profiles)
        scene = construct(Scene, raw.get("context"))
        actors = actor_list(raw.get("actors"), config.limits.max_actors)
        intentions = cls._intentions(raw.get("intentions"), actors, registry)
        environment = construct(Environment, raw.get("environment"))
        registry.get(environment.district)
        bags_raw = raw.get("bags", [])
        if not isinstance(bags_raw, list) or len(bags_raw) > 64:
            raise ValueError("world supports at most 64 initial bags")
        bags = tuple(construct(Bag, bag) for bag in bags_raw)
        if len({b.id for b in bags}) != len(bags):
            raise ValueError("duplicate inventory bag")
        frames_raw = raw.get("frames")
        if not isinstance(frames_raw, list) or not 1 <= len(frames_raw) <= config.limits.max_events:
            raise ValueError("world frame count exceeds its configured bound")
        frames, last_epoch, last_time, updates_seen = [], None, None, {}
        for frame in frames_raw:
            if not isinstance(frame, dict) or set(frame) - {"id", "at_ms", "context", "actors", "intentions", "environment", "request", "update"}:
                raise ValueError("unknown world frame field")
            frame_actors = actor_list(frame["actors"], config.limits.max_actors) if "actors" in frame else actors
            frame_intents = cls._intentions(frame["intentions"], frame_actors, registry) if "intentions" in frame else intentions
            if not {i.actor for i in frame_intents} <= {a.ref for a in frame_actors}:
                raise ValueError("frame intentions refer to absent actor generations")
            frame_scene = construct(Scene, frame["context"]) if "context" in frame else scene
            epoch = (frame_scene.session_id, frame_scene.save_slot)
            at_ms = integer(frame.get("at_ms"), "world time")
            if epoch == last_epoch and last_time is not None and at_ms < last_time:
                raise ValueError("world timestamps must be monotonic within a session")
            last_epoch, last_time = epoch, at_ms
            env = construct(Environment, frame["environment"]) if "environment" in frame else environment
            registry.get(env.district)
            update = construct(District, frame["update"]) if "update" in frame else None
            if update is not None:
                if updates_seen.get(frame.get("id")) != update:
                    registry.replace(update)
                    updates_seen[frame.get("id")] = update
            frames.append(WorldFrame(identifier(frame.get("id"), "frame id"), at_ms, frame_scene, frame_actors,
                                     frame_intents, env, construct(Choice, frame["request"]) if "request" in frame else None, update))
        expectations = raw.get("expectations", {})
        if not isinstance(expectations, dict) or set(expectations) - {"summary", "bags"}:
            raise ValueError("unknown world expectations")
        if any(not isinstance(value, dict) for value in expectations.values()):
            raise ValueError("world expectation sections must be objects")
        counts = {"started", "completed", "cancelled", "failed", "transactions", "police_responses", "victim_responses",
                  "restitutions", "secondary_robberies", "player_ignored", "voluntary_help", "synthetic_loot_awards"}
        for label, value in expectations.get("summary", {}).items():
            if label not in counts:
                raise ValueError("unknown world summary expectation")
            integer(value, "count expectation")
        for bag_id, items in expectations.get("bags", {}).items():
            identifier(bag_id, "expected bag")
            if not isinstance(items, dict) or set(items) - set(ITEMS):
                raise ValueError("invalid fictional inventory expectation")
            for quantity in items.values():
                integer(quantity, "expected quantity", maximum=1000000)
        return cls(name, seed, profiles, bags, tuple(frames), expectations)

    @staticmethod
    def _intentions(raw, actors, registry):
        if not isinstance(raw, list) or len(raw) > 64:
            raise ValueError("intentions must be a list of at most 64 entries")
        result = tuple(construct(Intention, i) for i in raw)
        if len({i.actor for i in result}) != len(result) or not {i.actor for i in result} <= {a.ref for a in actors}:
            raise ValueError("duplicate or absent intention actor")
        for intention in result:
            registry.get(intention.district)
            if intention.home_district is not None:
                registry.get(intention.home_district)
        return result


def run_world(scenario: WorldScenario, config: Config, check=False):
    if check and not scenario.expectations:
        raise ValueError("--check requires explicit world expectations")
    inventory = AtomicStash(scenario.frames[0].scene.save_slot, scenario.bags) if config.features.inventory else None
    try:
        world = World(scenario.seed, scenario.profiles, config, inventory)
        before = inventory.snapshot() if inventory else None
        steps = [world.step(f.id, f.scene, f.actors, f.intentions, f.environment, f.at_ms, f.request, f.update) for f in scenario.frames]
        after = inventory.snapshot() if inventory else None
        events = [e for step in steps for e in step["effects"]]
        rules = [e for step in steps for record in step["rules"] for e in record["effects"]]
        kinds = Counter(e["kind"] for e in events)
        summary = {"started": kinds["encounter_started"], "completed": kinds["encounter_completed"],
                   "cancelled": kinds["encounter_cancelled"], "failed": kinds["encounter_failed"],
                   "transactions": after["operations"] if after else 0,
                   "police_responses": sum(e["kind"] == "police_response" for e in rules),
                   "victim_responses": sum(e["kind"] == "victim_response" for e in rules),
                   "restitutions": sum(e["kind"] == "encounter_completed" and e["category"] == "restitution" for e in events),
                   "secondary_robberies": sum(e["kind"] == "encounter_started" and e["category"] == "secondary_robbery" for e in events),
                   "player_ignored": kinds["player_ignored"], "voluntary_help": kinds["voluntary_help"],
                   "synthetic_loot_awards": world.loot.snapshot()["awarded"]}
        failures = []
        if check:
            for key, value in scenario.expectations.get("summary", {}).items():
                if summary[key] != value:
                    failures.append(f"summary.{key}: expected {value}, got {summary[key]}")
            for bag_id, contents in scenario.expectations.get("bags", {}).items():
                for item, expected in contents.items():
                    actual = after["bags"].get(bag_id, {}).get("items", {}).get(item, 0) if after else None
                    if actual != expected:
                        failures.append(f"bags.{bag_id}.{item}: expected {expected}, got {actual}")
        return {"schema_version": 2, "evidence": "standalone_synthetic", "native_verified": False,
                "name": scenario.name, "seed": scenario.seed, "summary": summary, "steps": steps,
                "inventory_before": before, "inventory_after": after,
                "encounter_loot": world.loot.snapshot(),
                "conservation_passed": before["totals"] == after["totals"] if before else None,
                "expectation_failures": failures, "expectations_checked": check}
    finally:
        if inventory:
            inventory.close()
