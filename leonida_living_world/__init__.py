"""Original, standalone Living World simulation. No native adapter is included."""

from .config import Config, Features, Limits, Timing
from .engine import Engine
from .model import Actor, Event, Scene

__version__ = "0.1.0"
__all__ = ["Actor", "Config", "Engine", "Event", "Features", "Limits", "Scene", "Timing"]
