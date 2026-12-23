"""Opt-in modules and hard, user-reducible resource bounds."""

from dataclasses import dataclass, fields
from pathlib import Path
import tomllib


@dataclass(frozen=True, slots=True)
class Features:
    social: bool = False
    sidewalks: bool = False
    traffic: bool = False
    aftermath: bool = False
    witnesses: bool = False
    police: bool = False
    ambient: bool = False
    crime_events: bool = False
    inventory: bool = False
    victim_behavior: bool = False
    encounter_loot: bool = False

    def __post_init__(self):
        if any(type(getattr(self, f.name)) is not bool for f in fields(self)):
            raise ValueError("feature switches must be booleans")
        if self.police and not self.witnesses:
            raise ValueError("police requires the witnesses module")
        if self.crime_events and not (self.ambient and self.witnesses):
            raise ValueError("ambient crime_events requires ambient and witnesses")
        if self.inventory and not self.ambient:
            raise ValueError("inventory requires ambient")
        if self.encounter_loot and not self.crime_events:
            raise ValueError("encounter_loot requires ambient crime_events")


@dataclass(frozen=True, slots=True)
class Limits:
    max_actors: int = 64
    max_events: int = 4096
    max_incidents: int = 64
    max_pairs: int = 128
    max_seen_events: int = 512
    max_witnesses: int = 8
    max_effects: int = 16
    max_active_responses: int = 4

    def __post_init__(self):
        for f in fields(self):
            value = getattr(self, f.name)
            if type(value) is not int or not 1 <= value <= f.default:
                raise ValueError(f"{f.name} must be an integer in 1..{f.default}")


@dataclass(frozen=True, slots=True)
class Timing:
    social_cooldown_ms: int = 5000
    pair_window_ms: int = 30000
    memory_ttl_ms: int = 120000
    report_delay_ms: int = 1500
    report_expiry_ms: int = 15000
    response_duration_ms: int = 4000
    officer_cooldown_ms: int = 10000
    time_jump_ms: int = 30000

    def __post_init__(self):
        for f in fields(self):
            value = getattr(self, f.name)
            if type(value) is not int or not 1 <= value <= 600000:
                raise ValueError(f"{f.name} must be an integer in 1..600000")
        if self.report_delay_ms >= self.report_expiry_ms:
            raise ValueError("report delay must be shorter than report expiry")
        if self.memory_ttl_ms <= self.report_expiry_ms + self.response_duration_ms:
            raise ValueError("memory TTL must cover report expiry and response")
        if self.pair_window_ms > self.memory_ttl_ms:
            raise ValueError("social window must fit in memory TTL")


@dataclass(frozen=True, slots=True)
class WorldLimits:
    max_active: int = 8
    max_per_district: int = 4
    max_history: int = 128
    max_seen_frames: int = 128
    replay_ttl_ms: int = 30000
    interval_ms: int = 5000
    actor_cooldown_ms: int = 15000
    global_cooldown_ms: int = 10000
    district_cooldown_ms: int = 45000
    crime_cooldown_ms: int = 120000
    event_window_ms: int = 60000
    max_starts_per_window: int = 3
    min_distance_mm: int = 0
    max_distance_mm: int = 60000

    def __post_init__(self):
        for name, ceiling in (("max_active", 8), ("max_per_district", 4), ("max_history", 128), ("max_seen_frames", 128)):
            value = getattr(self, name)
            if type(value) is not int or not 1 <= value <= ceiling:
                raise ValueError(f"{name} must be an integer in 1..{ceiling}")
        if type(self.interval_ms) is not int or not 250 <= self.interval_ms <= 60000:
            raise ValueError("world interval must be 250..60000 ms")
        if type(self.actor_cooldown_ms) is not int or not self.interval_ms <= self.actor_cooldown_ms <= 120000:
            raise ValueError("actor cooldown must cover the interval and be <=120000 ms")
        if type(self.replay_ttl_ms) is not int or not self.interval_ms <= self.replay_ttl_ms <= 120000:
            raise ValueError("world replay TTL must cover the interval and be <=120000 ms")
        for name in ("global_cooldown_ms", "district_cooldown_ms", "crime_cooldown_ms", "event_window_ms"):
            value = getattr(self, name)
            if type(value) is not int or not 0 <= value <= 600000:
                raise ValueError(f"{name} must be 0..600000 ms")
        if self.event_window_ms < self.interval_ms:
            raise ValueError("event budget window must cover the scheduling interval")
        if type(self.max_starts_per_window) is not int or not 1 <= self.max_starts_per_window <= 16:
            raise ValueError("max_starts_per_window must be 1..16")
        if type(self.min_distance_mm) is not int or type(self.max_distance_mm) is not int or not 0 <= self.min_distance_mm < self.max_distance_mm <= 100000:
            raise ValueError("encounter distance range must be 0 <= min < max <=100000 mm")


@dataclass(frozen=True, slots=True)
class Config:
    features: Features = Features()
    limits: Limits = Limits()
    timing: Timing = Timing()
    world: WorldLimits = WorldLimits()

    def __post_init__(self):
        if not isinstance(self.features, Features) or not isinstance(self.limits, Limits) or not isinstance(self.timing, Timing):
            raise ValueError("Config requires validated Features, Limits and Timing")
        if not isinstance(self.world, WorldLimits):
            raise ValueError("Config requires validated WorldLimits")

    @classmethod
    def from_dict(cls, data: dict):
        if not isinstance(data, dict) or set(data) - {"features", "limits", "timing", "world"}:
            raise ValueError("unknown configuration section")
        values = {}
        for name, kind in (("features", Features), ("limits", Limits), ("timing", Timing), ("world", WorldLimits)):
            raw = data.get(name, {})
            if not isinstance(raw, dict) or set(raw) - {f.name for f in fields(kind)}:
                raise ValueError(f"unknown {name} setting")
            values[name] = kind(**raw)
        return cls(**values)

    @classmethod
    def load(cls, path: Path):
        with path.open("rb") as stream:
            content = stream.read(65537)
        if len(content) > 65536:
            raise ValueError("configuration exceeds 64 KiB")
        return cls.from_dict(tomllib.loads(content.decode("utf-8")))
