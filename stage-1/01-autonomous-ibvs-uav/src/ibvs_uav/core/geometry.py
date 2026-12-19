"""Pure geometry helpers for the IBVS controller."""

from __future__ import annotations

import math
from dataclasses import dataclass

FRAME_WIDTH = 640
FRAME_HEIGHT = 480
CENTER_U = FRAME_WIDTH / 2.0
CENTER_V = FRAME_HEIGHT / 2.0
HORIZON_V = 200.0
FOCAL_PX = 450.0
FRAME_MARGIN_PX = 40.0
MIN_FORWARD_M = 2.0


@dataclass(frozen=True)
class Projection:
    """Synthetic pinhole projection of a target in the camera image plane."""

    u: float
    v: float
    size_px: int
    distance_m: float

    @property
    def in_frame(self) -> bool:
        """Return true when the target lies inside the usable image area."""
        return (
            FRAME_MARGIN_PX < self.u < FRAME_WIDTH - FRAME_MARGIN_PX
            and FRAME_MARGIN_PX < self.v < FRAME_HEIGHT - FRAME_MARGIN_PX
        )

    def errors(self, center_u: float = CENTER_U, center_v: float = CENTER_V) -> tuple[float, float]:
        """Return horizontal and vertical pixel errors from the aim point."""
        return self.u - center_u, self.v - center_v


def body_frame_offsets(dx_m: float, dy_m: float, yaw_rad: float) -> tuple[float, float]:
    """Rotate a north/east offset into the vehicle body frame.

    ArduPilot's yaw is clockwise from north. The body x axis points forward and the body
    y axis points right, so the body-frame offsets are:

    ``bx =  dx*cos(yaw) + dy*sin(yaw)``
    ``by = -dx*sin(yaw) + dy*cos(yaw)``
    """

    cos_yaw = math.cos(yaw_rad)
    sin_yaw = math.sin(yaw_rad)
    return dx_m * cos_yaw + dy_m * sin_yaw, -dx_m * sin_yaw + dy_m * cos_yaw


def project_target(
    forward_m: float,
    right_m: float,
    altitude_m: float,
    *,
    focal_px: float = FOCAL_PX,
    center_u: float = CENTER_U,
    horizon_v: float = HORIZON_V,
    min_forward_m: float = MIN_FORWARD_M,
) -> Projection | None:
    """Project a body-frame target into the synthetic 3D camera image.

    Returns ``None`` when the target is behind (or too close to) the camera plane.
    """

    if not all(math.isfinite(value) for value in (forward_m, right_m, altitude_m)):
        return None
    if forward_m <= min_forward_m:
        return None

    distance_m = math.hypot(forward_m, right_m)
    u = center_u + (right_m / forward_m) * focal_px
    v = horizon_v + (altitude_m / forward_m) * focal_px
    size_px = max(12, min(160, int(1800 / max(distance_m, 5.0))))
    return Projection(u=u, v=v, size_px=size_px, distance_m=distance_m)
