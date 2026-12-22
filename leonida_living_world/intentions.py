"""Bounded actor-specific preferences. No real-world profiling or tactics."""

from dataclasses import dataclass

from .districts import CATEGORIES
from .model import choice, identifier, integer, reference


ARCHETYPES = ("social", "private", "helpful", "hurried", "commuter", "opportunist", "dealer", "buyer")


@dataclass(frozen=True, slots=True)
class Intention:
    actor: str
    district: str
    archetype: str = "social"
    willingness: int = 80
    pocket: str | None = None
    stock: str | None = None
    stash: str | None = None
    property_bag: str | None = None
    mobility: str = "pedestrian"

    def __post_init__(self):
        reference(self.actor)
        identifier(self.district, "intention district")
        choice(self.archetype, ARCHETYPES, "archetype")
        choice(self.mobility, {"pedestrian", "driver"}, "supplied mobility role")
        integer(self.willingness, "willingness", maximum=100)
        for name in ("pocket", "stock", "stash", "property_bag"):
            if getattr(self, name) is not None:
                identifier(getattr(self, name), name)

    def bindings(self):
        return (self.pocket, self.stock, self.stash, self.property_bag)


def preferences(archetype):
    weights = {kind: 1 for kind in CATEGORIES}
    for kind in ("fictional_deal", "theft", "mugging", "robbery"):
        weights[kind] = 0
    extra = {
        "social": {"greeting": 5, "gathering": 5, "argument": 2},
        "private": {"gathering": 0, "argument": 0, "pedestrian_pause": 5, "shelter": 4},
        "helpful": {"help": 6, "lost_property": 5, "breakdown": 3, "traffic_courtesy": 4},
        "hurried": {"gathering": 0, "greeting": 1, "pedestrian_yield": 5, "traffic_yield": 4},
        "commuter": {"breakdown": 6, "traffic_yield": 5, "traffic_courtesy": 4},
        "opportunist": {"theft": 5, "mugging": 3, "robbery": 4, "argument": 2},
        "dealer": {"fictional_deal": 6, "greeting": 2, "pedestrian_pause": 3},
        "buyer": {"greeting": 3, "gathering": 2},
    }
    return {**weights, **extra[archetype]}


@dataclass(slots=True)
class Motive:
    goal: str = "greeting"
    need: int = 100
    mood: str = "neutral"
    last_refresh_ms: int = -10**12
