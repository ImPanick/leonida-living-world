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

    def __post_init__(self):
        if any(type(getattr(self, f.name)) is not bool for f in fields(self)):
            raise ValueError("feature switches must be booleans")
        if self.police and not self.witnesses:
            raise ValueError("police requires the witnesses module")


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
class Config:
    features: Features = Features()
    limits: Limits = Limits()
    timing: Timing = Timing()

    def __post_init__(self):
        if not isinstance(self.features, Features) or not isinstance(self.limits, Limits) or not isinstance(self.timing, Timing):
            raise ValueError("Config requires validated Features, Limits and Timing")

    @classmethod
    def from_dict(cls, data: dict):
        if not isinstance(data, dict) or set(data) - {"features", "limits", "timing"}:
            raise ValueError("unknown configuration section")
        values = {}
        for name, kind in (("features", Features), ("limits", Limits), ("timing", Timing)):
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
