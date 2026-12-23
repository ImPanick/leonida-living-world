"""Validated generation-aware snapshots and typed synthetic events."""

from copy import deepcopy
from dataclasses import dataclass, field
import re
from types import MappingProxyType
from typing import Mapping


REFERENCE = re.compile(r"[A-Za-z0-9_-]{1,48}@[1-9][0-9]{0,5}\Z")
IDENTIFIER = re.compile(r"[A-Za-z0-9_-]{1,64}\Z")
KINDS = {"standing", "greeting", "dialogue", "sidewalk_blocked", "collision", "crime", "aftermath", "advance"}


def identifier(value, label="identifier"):
    if not isinstance(value, str) or not IDENTIFIER.fullmatch(value):
        raise ValueError(f"invalid {label}")
    return value


def reference(value):
    if not isinstance(value, str) or not REFERENCE.fullmatch(value):
        raise ValueError("actor reference must be id@generation (generation 1..999999)")
    return value


def integer(value, label, minimum=0, maximum=10**12):
    if type(value) is not int or not minimum <= value <= maximum:
        raise ValueError(f"{label} must be an integer in {minimum}..{maximum}")
    return value


def boolean(value, label):
    if type(value) is not bool:
        raise ValueError(f"{label} must be a boolean")
    return value


def choice(value, values, label):
    if not isinstance(value, str) or value not in values:
        raise ValueError(f"invalid {label}")
    return value


@dataclass(frozen=True, slots=True)
class Actor:
    ref: str
    role: str
    x_mm: int = 0
    y_mm: int = 0
    facing: str = "east"
    protected: bool = False
    ambient: bool = True
    can_report: bool = True
    available: bool = True
    visible: bool = True

    def __post_init__(self):
        reference(self.ref)
        choice(self.role, {"npc", "player", "police"}, "actor role")
        choice(self.facing, {"north", "south", "east", "west"}, "facing")
        integer(self.x_mm, "x_mm", -10000000, 10000000)
        integer(self.y_mm, "y_mm", -10000000, 10000000)
        for name in ("protected", "ambient", "can_report", "available", "visible"):
            boolean(getattr(self, name), name)

    @property
    def eligible(self):
        return not self.protected and self.ambient


@dataclass(frozen=True, slots=True)
class Scene:
    session_id: str
    save_slot: str
    mode: str = "standalone"
    mission_active: bool = False
    cutscene_active: bool = False
    menu_open: bool = False

    def __post_init__(self):
        identifier(self.session_id, "session_id")
        identifier(self.save_slot, "save_slot")
        choice(self.mode, {"standalone", "offline", "online", "unknown"}, "scene mode")
        for name in ("mission_active", "cutscene_active", "menu_open"):
            boolean(getattr(self, name), name)

    @property
    def safe(self):
        return self.mode == "standalone" and not (self.mission_active or self.cutscene_active or self.menu_open)


DETAILS = {
    "standing": {},
    "greeting": {"tone": "neutral"},
    "dialogue": {"intent": "small_talk"},
    "sidewalk_blocked": {"blocked_for_ms": 0, "detour_available": False},
    "collision": {"contact": "unclear", "evidence_complete": False, "actor_breach": False,
                  "target_breach": False, "rear_actor": "unknown", "moving_actor": "unknown",
                  "right_of_way": "unknown", "injury": False, "impact_mm_s": 0, "occluded_from": ()},
    "crime": {"offense": "vandalism", "injury": False, "occluded_from": ()},
    "aftermath": {"action": "apologize"},
    "advance": {},
}


@dataclass(frozen=True, slots=True)
class Event:
    id: str
    kind: str
    actor: str | None = None
    target: str | None = None
    incident_id: str | None = None
    details: Mapping = field(default_factory=dict)

    def __post_init__(self):
        identifier(self.id, "event id")
        choice(self.kind, KINDS, "event kind")
        if self.kind != "advance":
            reference(self.actor)
        elif self.actor is not None or self.target is not None or self.incident_id is not None:
            raise ValueError("advance cannot have participants or an incident")
        if self.kind not in {"advance", "standing"}:
            reference(self.target)
            if self.target == self.actor:
                raise ValueError("event participants must differ")
        elif self.target is not None:
            raise ValueError("standing and advance cannot have a target")
        if self.kind in {"collision", "crime", "aftermath"}:
            identifier(self.incident_id, "incident id")
        elif self.incident_id is not None:
            raise ValueError("incident id is only valid for collision, crime and aftermath")
        if not isinstance(self.details, Mapping) or set(self.details) - set(DETAILS[self.kind]):
            raise ValueError(f"unknown details for {self.kind}")
        if self.kind == "crime" and "offense" not in self.details:
            raise ValueError("crime requires an explicit synthetic offense")
        data = {**DETAILS[self.kind], **self.details}
        for name in ("evidence_complete", "actor_breach", "target_breach", "injury", "detour_available"):
            if name in data:
                boolean(data[name], name)
        for name in ("rear_actor", "moving_actor", "right_of_way"):
            if name in data:
                choice(data[name], {"actor", "target", "unknown"}, name)
        if "tone" in data:
            choice(data["tone"], {"friendly", "neutral", "rude"}, "tone")
        if "intent" in data:
            choice(data["intent"], {"small_talk", "directions", "decline"}, "dialogue intent")
        if "action" in data:
            choice(data["action"], {"apologize", "help", "repair_exchange", "leave"}, "aftermath action")
        if "contact" in data:
            choice(data["contact"], {"rear_end", "parked", "crossing", "unclear"}, "contact")
        if "offense" in data:
            choice(data["offense"], {"assault", "theft", "vandalism", "dangerous_driving", "fictional_deal", "mugging", "robbery", "residential_burglary", "commercial_burglary", "breaking_and_entering"}, "offense")
        for name in ("blocked_for_ms", "impact_mm_s"):
            if name in data:
                integer(data[name], name, maximum=600000)
        if "occluded_from" in data:
            raw = data["occluded_from"]
            if not isinstance(raw, (list, tuple)) or len(raw) > 64:
                raise ValueError("occluded_from must contain at most 64 references")
            data["occluded_from"] = tuple(sorted({reference(r) for r in raw}))
        object.__setattr__(self, "details", MappingProxyType(data))

    def fingerprint(self):
        return (self.kind, self.actor, self.target, self.incident_id, tuple(sorted(self.details.items())))


@dataclass(frozen=True, slots=True)
class Effect:
    kind: str
    actor: str | None
    target: str | None = None
    incident_id: str | None = None
    data: Mapping = field(default_factory=dict)

    def to_dict(self):
        return {"kind": self.kind, "actor": self.actor, "target": self.target,
                "incident_id": self.incident_id, "data": deepcopy(dict(self.data))}


@dataclass(frozen=True, slots=True)
class Observation:
    witness: str
    sense: str
    confidence: int
    suspect: str | None
    report_at_ms: int
    can_report: bool

    def to_dict(self):
        return {name: getattr(self, name) for name in self.__dataclass_fields__}
