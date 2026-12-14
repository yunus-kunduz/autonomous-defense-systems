"""Pure core exports for the IBVS UAV package."""

from __future__ import annotations

from .geometry import Projection, body_frame_offsets, project_target
from .guidance import (
    GuidanceConfig,
    VelocityCommand,
    clamp,
    is_terminal,
    scan_command,
    tracking_command,
)
from .payload import PayloadPolicy, PayloadState
from .state import InvalidTransition, MissionState, MissionStateMachine

__all__ = [
    "GuidanceConfig",
    "InvalidTransition",
    "MissionState",
    "MissionStateMachine",
    "PayloadPolicy",
    "PayloadState",
    "Projection",
    "VelocityCommand",
    "body_frame_offsets",
    "clamp",
    "is_terminal",
    "project_target",
    "scan_command",
    "tracking_command",
]
