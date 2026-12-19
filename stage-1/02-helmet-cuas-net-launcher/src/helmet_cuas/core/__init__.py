"""Pure core exports for the helmet C-UAS package."""

from __future__ import annotations

from .distance import DistanceConfig, DistanceSnapshot, DistanceTracker
from .looming import LoomingConfig, LoomingTracker
from .state import InvalidLauncherTransition, LauncherState, LauncherStateMachine
from .trigger import TriggerConfig, TriggerDecision, TriggerInputs, evaluate_trigger

__all__ = [
    "DistanceConfig",
    "DistanceSnapshot",
    "DistanceTracker",
    "InvalidLauncherTransition",
    "LauncherState",
    "LauncherStateMachine",
    "LoomingConfig",
    "LoomingTracker",
    "TriggerConfig",
    "TriggerDecision",
    "TriggerInputs",
    "evaluate_trigger",
]
