"""Strict, bounded JSON scenarios and repeatable comparison summaries."""

from collections import Counter
from dataclasses import asdict, dataclass, replace
import json
from pathlib import Path

from .config import Config, Features
from .engine import Engine
from .model import Actor, Event, Scene, identifier, integer


MAX_INPUT_BYTES = 1024 * 1024
SUMMARY_KEYS = {"frames", "effects", "dialogue_responses", "declines", "witness_reports",
                "police_responses", "suspect_responses", "location_responses", "aggressive_effects",
                "blocked_steps", "limited_steps"}


def unique_object(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            raise ValueError(f"duplicate JSON key: {key}")
        result[key] = value
    return result


def invalid_constant(value):
    raise ValueError(f"non-finite JSON number: {value}")


def construct(kind, value):
    if not isinstance(value, dict):
        raise ValueError(f"{kind.__name__} must be an object")
    try:
        return kind(**value)
    except TypeError as error:
        raise ValueError(f"invalid {kind.__name__} fields: {error}") from error


def actor_list(value, limit):
    if not isinstance(value, list) or len(value) > limit:
        raise ValueError(f"actor snapshot must be a list of at most {limit} actors")
    result = tuple(construct(Actor, a) for a in value)
    if len({a.ref.rsplit("@", 1)[0] for a in result}) != len(result):
        raise ValueError("actor handles and current generations must be unique")
    return result


@dataclass(frozen=True, slots=True)
class Frame:
    at_ms: int
    scene: Scene
    actors: tuple[Actor, ...]
    event: Event


@dataclass(frozen=True, slots=True)
class Scenario:
    name: str
    frames: tuple[Frame, ...]
    expectations: dict

    @classmethod
    def from_dict(cls, raw, config: Config):
        allowed = {"schema_version", "name", "context", "actors", "frames", "expectations"}
        if not isinstance(raw, dict) or set(raw) - allowed:
            raise ValueError("unknown scenario field")
        if type(raw.get("schema_version")) is not int or raw["schema_version"] != 1:
            raise ValueError("only schema_version 1 is supported")
        name = identifier(raw.get("name"), "scenario name")
        context = construct(Scene, raw.get("context"))
        actors = actor_list(raw.get("actors"), config.limits.max_actors)
        frames = raw.get("frames")
        if not isinstance(frames, list) or not 1 <= len(frames) <= config.limits.max_events:
            raise ValueError(f"scenario needs 1..{config.limits.max_events} frames")
        result = []
        for frame in frames:
            if not isinstance(frame, dict) or set(frame) - {"at_ms", "event", "actors", "context"}:
                raise ValueError("unknown frame field")
            result.append(Frame(integer(frame.get("at_ms"), "at_ms"),
                                construct(Scene, frame["context"]) if "context" in frame else context,
                                actor_list(frame["actors"], config.limits.max_actors) if "actors" in frame else actors,
                                construct(Event, frame.get("event"))))
        expectations = raw.get("expectations", {})
        if not isinstance(expectations, dict) or set(expectations) - {"reference", "candidate"}:
            raise ValueError("expectations must contain reference/candidate summaries")
        for summary in expectations.values():
            if not isinstance(summary, dict) or set(summary) - SUMMARY_KEYS:
                raise ValueError("unknown summary expectation")
            for key, value in summary.items():
                integer(value, key)
        return cls(name, tuple(result), expectations)

    @classmethod
    def load(cls, path: Path, config: Config):
        with path.open("rb") as stream:
            content = stream.read(MAX_INPUT_BYTES + 1)
        if len(content) > MAX_INPUT_BYTES:
            raise ValueError("scenario exceeds 1 MiB")
        raw = json.loads(content.decode("utf-8"), object_pairs_hook=unique_object, parse_constant=invalid_constant)
        return cls.from_dict(raw, config)


def summarize(steps):
    effects = [effect for step in steps for effect in step["effects"]]
    counts = Counter(e["kind"] for e in effects)
    return {"frames": len(steps), "effects": len(effects),
            "dialogue_responses": counts["dialogue_response"],
            "declines": sum(e["kind"] == "dialogue_response" and e["data"]["style"] == "decline" for e in effects),
            "witness_reports": counts["witness_report"], "police_responses": counts["police_response"],
            "suspect_responses": sum(e["kind"] == "police_response" and e["target"] is not None for e in effects),
            "location_responses": sum(e["kind"] == "police_response" and e["target"] is None for e in effects),
            "aggressive_effects": sum(counts[k] for k in ("attack", "arrest", "wanted_change", "spawn_police")),
            "blocked_steps": sum(s["status"] == "blocked" for s in steps),
            "limited_steps": sum(s["status"] == "limited" for s in steps)}


def run(scenario: Scenario, config: Config):
    engine = Engine(config)
    steps = [engine.step(f.scene, f.actors, f.event, f.at_ms) for f in scenario.frames]
    return {"schema_version": 1, "evidence": "standalone_synthetic", "native_verified": False,
            "scenario": scenario.name, "features": asdict(config.features),
            "summary": summarize(steps), "steps": steps}


def compare(scenario: Scenario, config: Config, check=False):
    reference = run(scenario, replace(config, features=Features()))
    candidate = run(scenario, config)
    if check and not scenario.expectations:
        raise ValueError("--check requires explicit fixture expectations")
    failures = []
    if check:
        for label, report in (("reference", reference), ("candidate", candidate)):
            for key, expected in scenario.expectations.get(label, {}).items():
                actual = report["summary"][key]
                if actual != expected:
                    failures.append(f"{label}.{key}: expected {expected}, got {actual}")
    return {"schema_version": 1, "evidence": "standalone_synthetic", "native_verified": False,
            "baseline_kind": "passive_harness_reference_not_observed_game",
            "scenario": scenario.name, "reference": reference, "candidate": candidate,
            "expectations_checked": check, "expectation_failures": failures}
