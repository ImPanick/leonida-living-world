"""Original, standalone Living World simulation. No native adapter is included."""

from .config import Config, Features, Limits, Timing, WorldLimits
from .engine import Engine
from .model import Actor, Event, Scene

__version__ = "0.2.0"
__all__ = ["Actor", "Config", "Engine", "Event", "Features", "Limits", "Scene", "Timing", "WorldLimits"]
