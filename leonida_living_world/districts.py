"""Original fictional profiles, explicit context modulation and portable PRNG."""

from dataclasses import dataclass, field
from types import MappingProxyType
from typing import Mapping

from .model import boolean, choice, identifier, integer


LIFE = ("greeting", "argument", "gathering", "lost_property", "breakdown", "help",
        "pedestrian_yield", "pedestrian_pause", "traffic_yield", "traffic_courtesy", "shelter")
BURGLARY = ("residential_burglary", "commercial_burglary", "breaking_and_entering")
CRIME = ("fictional_deal", "theft", "mugging", "robbery") + BURGLARY
CATEGORIES = LIFE + CRIME
REGIONAL_ARCHETYPES = ("social", "private", "helpful", "hurried", "commuter", "opportunist", "dealer", "buyer", "resident", "visitor", "worker")
TIMES = ("morning", "afternoon", "evening", "night")
WEATHERS = ("clear", "rain", "storm")
MASK = 2**64 - 1


class RandomStream:
    """Fixed 64-bit LCG for reproducible simulation, never security use."""

    def __init__(self, seed):
        self.state = integer(seed, "seed", maximum=MASK)

    def below(self, bound):
        integer(bound, "random bound", minimum=1, maximum=10**18)
        self.state = (self.state * 6364136223846793005 + 1442695040888963407) & MASK
        return (self.state * bound) >> 64

    def weighted(self, weights):
        candidates = sorted((k, v) for k, v in weights.items() if v > 0)
        if not candidates:
            return None
        ticket = self.below(sum(v for _, v in candidates))
        for key, weight in candidates:
            if ticket < weight:
                return key
            ticket -= weight
        raise AssertionError("weighted draw exhausted")


def bounded_weights(raw, keys, default, label):
    if not isinstance(raw, Mapping) or set(raw) - set(keys):
        raise ValueError(f"unknown {label}")
    values = {key: integer(raw.get(key, default), label, maximum=1000) for key in keys}
    return MappingProxyType(values)


@dataclass(frozen=True, slots=True)
class District:
    id: str
    revision: int
    label: str
    gang_area: bool = False
    activity: int = 120
    weights: Mapping = field(default_factory=lambda: {"greeting": 100, "help": 30})
    time_percent: Mapping = field(default_factory=dict)
    weather_percent: Mapping = field(default_factory=dict)
    locations: tuple = ("residential", "commercial", "public")
    regional_weights: Mapping = field(default_factory=lambda: {"social": 100, "helpful": 50, "private": 50})

    def __post_init__(self):
        identifier(self.id, "district id")
        integer(self.revision, "district revision", minimum=1, maximum=1000000)
        if not isinstance(self.label, str) or not 1 <= len(self.label) <= 100 or any(ord(c) < 32 for c in self.label):
            raise ValueError("district label must be 1..100 printable characters")
        boolean(self.gang_area, "gang_area")
        integer(self.activity, "activity", maximum=10000)
        object.__setattr__(self, "weights", bounded_weights(self.weights, CATEGORIES, 0, "event weights"))
        object.__setattr__(self, "time_percent", bounded_weights(self.time_percent, TIMES, 100, "time multipliers"))
        object.__setattr__(self, "weather_percent", bounded_weights(self.weather_percent, WEATHERS, 100, "weather multipliers"))
        if not isinstance(self.locations, (tuple, list)) or not self.locations or len(self.locations) > 4 or len(set(self.locations)) != len(self.locations):
            raise ValueError("supply 1..4 unique fictional location profiles")
        for location in self.locations:
            choice(location, {"residential", "commercial", "public", "industrial"}, "location profile")
        object.__setattr__(self, "locations", tuple(self.locations))
        object.__setattr__(self, "regional_weights", bounded_weights(self.regional_weights, REGIONAL_ARCHETYPES, 0, "regional archetypes"))

    def effective(self, context, allow_crime):
        chance = min(10000, self.activity * context.density * self.time_percent[context.time] *
                     self.weather_percent[context.weather] // 1000000)
        weights = dict(self.weights)
        for kind in CATEGORIES:
            if kind in CRIME and not allow_crime or kind == "residential_burglary" and "residential" not in self.locations or kind == "commercial_burglary" and "commercial" not in self.locations:
                weights[kind] = 0
            if context.time == "night":
                weights[kind] = weights[kind] * (150 if kind in CRIME else 60 if kind in {"greeting", "gathering"} else 100) // 100
            if context.weather != "clear":
                weights[kind] = weights[kind] * (180 if kind in {"shelter", "breakdown", "help"} else
                                                25 if kind in {"gathering", "fictional_deal"} else 80) // 100
            # Preserve a positive rare category through integer modulation.
            # Explicit opt-out/location zeros stay zero.
            if self.weights[kind] and (kind not in CRIME or allow_crime) and (
                    kind != "residential_burglary" or "residential" in self.locations) and (
                    kind != "commercial_burglary" or "commercial" in self.locations):
                weights[kind] = max(1, weights[kind])
        return chance, weights


@dataclass(frozen=True, slots=True)
class Environment:
    district: str
    density: int = 50
    time: str = "afternoon"
    weather: str = "clear"
    focus_x_mm: int = 0
    focus_y_mm: int = 0
    visibility_known: bool = True
    scene_visible: bool = True

    def __post_init__(self):
        identifier(self.district, "district id")
        integer(self.density, "density", maximum=100)
        choice(self.time, TIMES, "time band")
        choice(self.weather, WEATHERS, "weather")
        integer(self.focus_x_mm, "focus_x_mm", -10000000, 10000000)
        integer(self.focus_y_mm, "focus_y_mm", -10000000, 10000000)
        boolean(self.visibility_known, "visibility_known")
        boolean(self.scene_visible, "scene_visible")


class DistrictRegistry:
    def __init__(self, profiles):
        if not isinstance(profiles, (list, tuple)) or not 1 <= len(profiles) <= 16:
            raise ValueError("provide 1..16 fictional district profiles")
        self._profiles = {}
        for profile in profiles:
            if not isinstance(profile, District) or profile.id in self._profiles:
                raise ValueError("district profiles must be validated and unique")
            self._profiles[profile.id] = profile

    def get(self, key):
        if key not in self._profiles:
            raise ValueError("unknown district")
        return self._profiles[key]

    def replace(self, profile):
        old = self.get(profile.id)
        if profile.revision <= old.revision:
            raise ValueError("district revision must increase")
        self._profiles[profile.id] = profile

    def profiles(self):
        return tuple(self._profiles[key] for key in sorted(self._profiles))


def authored_profiles():
    """Invented schematic places; no Rockstar location, faction or map data."""
    return [District("meadow_arcade", 2, "Meadow Arcade", activity=120,
                     weights={"greeting": 80, "gathering": 40, "lost_property": 30, "help": 70,
                              "pedestrian_yield": 50, "pedestrian_pause": 25, "shelter": 30,
                              "theft": 1, "robbery": 1, "residential_burglary": 1, "breaking_and_entering": 1},
                     locations=("residential", "public"), regional_weights={"resident": 90, "helpful": 80, "social": 70, "visitor": 20, "opportunist": 1},
                     time_percent={"morning": 130, "night": 40}),
            District("lantern_quay", 2, "Lantern Quay", activity=100,
                     weights={"greeting": 30, "breakdown": 45, "traffic_yield": 70,
                              "traffic_courtesy": 60, "help": 50, "shelter": 35,
                              "theft": 1, "commercial_burglary": 1, "robbery": 1},
                     locations=("commercial", "public"), regional_weights={"commuter": 70, "worker": 50, "helpful": 40, "visitor": 30, "opportunist": 1},
                     weather_percent={"rain": 120, "storm": 80}),
            District("cinder_yard", 2, "Cinder Yard", gang_area=True, activity=240,
                     weights={"greeting": 100, "argument": 35, "gathering": 70, "help": 90,
                              "pedestrian_pause": 50, "traffic_courtesy": 60, "fictional_deal": 18,
                              "theft": 12, "mugging": 9, "robbery": 8, "breakdown": 50,
                              "residential_burglary": 6, "commercial_burglary": 6, "breaking_and_entering": 5},
                     regional_weights={"worker": 90, "resident": 80, "social": 60, "helpful": 50, "opportunist": 20, "dealer": 10, "buyer": 10},
                     time_percent={"night": 130}),
            District("rivet_market", 2, "Rivet Market", gang_area=True, activity=180,
                     weights={"greeting": 90, "gathering": 40, "lost_property": 25, "help": 60,
                              "traffic_courtesy": 40, "theft": 12, "robbery": 6, "mugging": 4,
                              "fictional_deal": 10, "commercial_burglary": 5, "breaking_and_entering": 3},
                     locations=("commercial", "public", "industrial"), regional_weights={"worker": 100, "visitor": 80, "helpful": 50, "social": 50, "opportunist": 10},
                     time_percent={"morning": 150, "night": 50},
                     weather_percent={"rain": 80, "storm": 30})]
