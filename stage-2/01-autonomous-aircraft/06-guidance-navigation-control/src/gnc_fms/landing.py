"""Precision landing supervision: alignment, pad/wind checks, go-around/divert, telemetry."""

from __future__ import annotations

import math
from dataclasses import dataclass

import numpy as np

from .models import (
    LandingSiteStatus,
    NavSolution,
    bearing_ned,
    clamp,
    horizontal_distance,
    horizontal_norm,
    wrap_angle,
)


@dataclass(frozen=True)
class LandingConfig:
    """Reference landing thresholds for the P6 baseline."""

    pad_ned_m: tuple[float, float] = (60.0, 30.0)
    pad_altitude_m: float = 0.0
    approach_course_rad: float = 0.0
    glide_slope_deg: float = 6.0
    approach_speed_mps: float = 6.0
    max_lateral_deviation_m: float = 5.0
    max_glide_slope_deviation_m: float = 3.0
    max_position_uncertainty_m: float = 1.5
    pad_radius_m: float = 5.0
    min_confidence: float = 0.75
    max_wind_mps: float = 8.0
    max_gust_mps: float = 4.0
    commit_altitude_m: float = 8.0
    go_around_altitude_m: float = 15.0
    touchdown_altitude_m: float = 0.8
    max_touchdown_vertical_mps: float = 1.5
    max_touchdown_horizontal_mps: float = 1.0
    divert_available: bool = False
    alternate_ned_m: tuple[float, float] | None = None

    def __post_init__(self) -> None:
        if self.max_wind_mps < 0.0 or self.max_gust_mps < 0.0:
            raise ValueError("Wind/gust limits must be non-negative")
        if self.pad_radius_m < 0.0:
            raise ValueError("Pad radius must be non-negative")
        if self.commit_altitude_m < self.touchdown_altitude_m:
            raise ValueError("Commit altitude must be above touchdown altitude")


@dataclass(frozen=True)
class LandingTelemetry:
    """Touchdown telemetry; None values mean no touchdown occurred."""

    touchdown: bool
    status: str
    time_s: float | None
    vertical_speed_mps: float | None
    horizontal_speed_mps: float | None
    position_error_m: float | None
    lateral_deviation_m: float | None
    confidence: float | None

    def as_dict(self) -> dict[str, object]:
        def rounded(value: float | None) -> float | None:
            return None if value is None else round(float(value), 6)

        return {
            "touchdown": bool(self.touchdown),
            "status": self.status,
            "time_s": rounded(self.time_s),
            "vertical_speed_mps": rounded(self.vertical_speed_mps),
            "horizontal_speed_mps": rounded(self.horizontal_speed_mps),
            "position_error_m": rounded(self.position_error_m),
            "lateral_deviation_m": rounded(self.lateral_deviation_m),
            "confidence": rounded(self.confidence),
        }


@dataclass(frozen=True)
class LandingCommand:
    """Landing guidance and configuration commands; no cargo-release output."""

    valid: bool
    decision: str
    go_around: bool
    divert: bool
    precision_lock: bool
    pad_scan_clear: bool
    wind_ok: bool
    gust_ok: bool
    confidence: float
    desired_altitude_m: float
    desired_speed_mps: float
    desired_heading_rad: float
    lateral_deviation_m: float
    glide_slope_deviation_m: float
    horizontal_distance_m: float
    gear_command: str
    flaps_command: str
    brake_command: str
    telemetry: LandingTelemetry
    flags: tuple[str, ...] = ()

    def as_dict(self) -> dict[str, object]:
        return {
            "valid": bool(self.valid),
            "decision": self.decision,
            "go_around": bool(self.go_around),
            "divert": bool(self.divert),
            "precision_lock": bool(self.precision_lock),
            "pad_scan_clear": bool(self.pad_scan_clear),
            "wind_ok": bool(self.wind_ok),
            "gust_ok": bool(self.gust_ok),
            "confidence": round(float(self.confidence), 6),
            "desired_altitude_m": round(float(self.desired_altitude_m), 6),
            "desired_speed_mps": round(float(self.desired_speed_mps), 6),
            "desired_heading_rad": round(float(self.desired_heading_rad), 9),
            "lateral_deviation_m": round(float(self.lateral_deviation_m), 6),
            "glide_slope_deviation_m": round(float(self.glide_slope_deviation_m), 6),
            "horizontal_distance_m": round(float(self.horizontal_distance_m), 6),
            "gear_command": self.gear_command,
            "flaps_command": self.flaps_command,
            "brake_command": self.brake_command,
            "telemetry": self.telemetry.as_dict(),
            "flags": list(self.flags),
        }


class LandingManager:
    """Compute alignment/glide-slope deviations and fail-closed landing decisions."""

    def __init__(self, config: LandingConfig | None = None) -> None:
        self.config = config or LandingConfig()
        self._touchdown_telemetry = LandingTelemetry(
            touchdown=False,
            status="NO_TOUCHDOWN",
            time_s=None,
            vertical_speed_mps=None,
            horizontal_speed_mps=None,
            position_error_m=None,
            lateral_deviation_m=None,
            confidence=None,
        )

    def update(
        self,
        nav: NavSolution,
        site: LandingSiteStatus,
        time_s: float,
        wind_speed_mps: float,
        gust_mps: float,
        divert_available: bool | None = None,
    ) -> LandingCommand:
        cfg = self.config
        pad = np.array([cfg.pad_ned_m[0], cfg.pad_ned_m[1], -cfg.pad_altitude_m], dtype=np.float64)
        rel = nav.position_ned_m - pad
        course_unit = np.array(
            [math.cos(cfg.approach_course_rad), math.sin(cfg.approach_course_rad), 0.0],
            dtype=np.float64,
        )
        right_unit = np.array(
            [-math.sin(cfg.approach_course_rad), math.cos(cfg.approach_course_rad), 0.0],
            dtype=np.float64,
        )
        along = float(rel[0] * course_unit[0] + rel[1] * course_unit[1])
        lateral = float(rel[0] * right_unit[0] + rel[1] * right_unit[1])
        distance = horizontal_distance(nav.position_ned_m, pad)
        before_pad = max(-along, 0.0)
        desired_altitude = cfg.pad_altitude_m + before_pad * math.tan(
            math.radians(cfg.glide_slope_deg)
        )
        glide_deviation = nav.altitude_m - desired_altitude
        wind_ok = wind_speed_mps <= cfg.max_wind_mps
        gust_ok = gust_mps <= cfg.max_gust_mps
        pad_scan_clear = site.occupancy_clear and site.obstacle_clear
        divert = cfg.divert_available if divert_available is None else divert_available
        site_ok = (
            site.friendly
            and site.rtk_ok
            and site.marker_ok
            and site.occupancy_clear
            and site.obstacle_clear
            and site.operator_confirmed
        )
        precision_lock = (
            nav.valid
            and site_ok
            and wind_ok
            and gust_ok
            and nav.position_uncertainty_m <= cfg.max_position_uncertainty_m
        )
        confidence = clamp(
            0.18 * float(site.friendly)
            + 0.18 * float(site.rtk_ok)
            + 0.18 * float(site.marker_ok)
            + 0.14 * float(site.occupancy_clear)
            + 0.12 * float(site.obstacle_clear)
            + 0.10 * float(wind_ok)
            + 0.10 * float(gust_ok),
            0.0,
            1.0,
        )
        confidence = clamp(confidence * clamp(nav.confidence, 0.0, 1.0), 0.0, 1.0)
        alignment_ok = (
            abs(lateral) <= cfg.max_lateral_deviation_m
            and abs(glide_deviation) <= cfg.max_glide_slope_deviation_m
        )
        flags: list[str] = []
        if not nav.valid:
            flags.append("NAV_INVALID")
        if not site.friendly:
            flags.append("SITE_NOT_FRIENDLY")
        if not site.rtk_ok:
            flags.append("RTK_NOT_LOCKED")
        if not site.marker_ok:
            flags.append("MARKER_NOT_LOCKED")
        if not site.occupancy_clear:
            flags.append("PAD_OCCUPIED")
        if not site.obstacle_clear:
            flags.append("OBSTACLE_NOT_CLEAR")
        if not site.operator_confirmed:
            flags.append("OPERATOR_NOT_CONFIRMED")
        if not wind_ok:
            flags.append("WIND_LIMIT_EXCEEDED")
        if not gust_ok:
            flags.append("GUST_LIMIT_EXCEEDED")
        if nav.position_uncertainty_m > cfg.max_position_uncertainty_m:
            flags.append("POSITION_UNCERTAINTY_HIGH")
        if abs(lateral) > cfg.max_lateral_deviation_m:
            flags.append("LATERAL_DEVIATION_HIGH")
        if abs(glide_deviation) > cfg.max_glide_slope_deviation_m:
            flags.append("GLIDE_SLOPE_DEVIATION_HIGH")
        if confidence < cfg.min_confidence:
            flags.append("CONFIDENCE_LOW")

        if not nav.valid:
            decision = "GO_AROUND"
        elif not site.friendly and divert:
            decision = "DIVERT"
        elif not precision_lock:
            if distance < 200.0 or nav.altitude_m < cfg.go_around_altitude_m:
                decision = "GO_AROUND"
            else:
                decision = "CONTINUE"
        elif not alignment_ok:
            decision = "GO_AROUND" if nav.altitude_m < cfg.go_around_altitude_m else "CONTINUE"
        elif (
            nav.altitude_m <= cfg.touchdown_altitude_m or nav.altitude_m <= cfg.commit_altitude_m
        ) and distance <= cfg.pad_radius_m:
            decision = "LAND"
        else:
            decision = "CONTINUE"

        go_around = decision == "GO_AROUND"
        diverting = decision == "DIVERT"
        if go_around:
            desired_altitude_out = max(nav.altitude_m + 20.0, cfg.go_around_altitude_m)
            desired_speed = cfg.approach_speed_mps
            desired_heading = cfg.approach_course_rad
        elif diverting:
            if cfg.alternate_ned_m is not None:
                alternate = np.array(
                    [cfg.alternate_ned_m[0], cfg.alternate_ned_m[1], 0.0], dtype=np.float64
                )
                desired_heading = bearing_ned(nav.position_ned_m, alternate)
            else:
                desired_heading = cfg.approach_course_rad
            desired_altitude_out = max(nav.altitude_m, cfg.go_around_altitude_m)
            desired_speed = cfg.approach_speed_mps
        elif decision == "LAND":
            desired_altitude_out = cfg.pad_altitude_m
            desired_speed = 0.0
            desired_heading = cfg.approach_course_rad
        else:
            desired_altitude_out = desired_altitude
            desired_speed = cfg.approach_speed_mps
            desired_heading = cfg.approach_course_rad

        vertical_speed = abs(float(nav.velocity_ned_mps[2]))
        horizontal_speed = horizontal_norm(nav.velocity_ned_mps)
        touchdown = (
            nav.altitude_m <= cfg.touchdown_altitude_m
            and vertical_speed <= cfg.max_touchdown_vertical_mps
            and horizontal_speed <= cfg.max_touchdown_horizontal_mps
            and alignment_ok
            and precision_lock
        )
        if touchdown:
            self._touchdown_telemetry = LandingTelemetry(
                touchdown=True,
                status="TOUCHDOWN_OK",
                time_s=time_s,
                vertical_speed_mps=vertical_speed,
                horizontal_speed_mps=horizontal_speed,
                position_error_m=distance,
                lateral_deviation_m=lateral,
                confidence=confidence,
            )
        elif nav.altitude_m <= cfg.touchdown_altitude_m:
            self._touchdown_telemetry = LandingTelemetry(
                touchdown=False,
                status="HARD_TOUCHDOWN_OR_ABORT",
                time_s=time_s,
                vertical_speed_mps=vertical_speed,
                horizontal_speed_mps=horizontal_speed,
                position_error_m=distance,
                lateral_deviation_m=lateral,
                confidence=confidence,
            )
        gear = "DOWN" if distance < 300.0 and nav.altitude_m < 80.0 else "UP"
        flaps = "APPROACH" if nav.altitude_m < 60.0 else "UP"
        brake = "ON" if touchdown else "OFF"
        return LandingCommand(
            valid=nav.valid,
            decision=decision,
            go_around=go_around,
            divert=diverting,
            precision_lock=precision_lock,
            pad_scan_clear=pad_scan_clear,
            wind_ok=wind_ok,
            gust_ok=gust_ok,
            confidence=confidence,
            desired_altitude_m=desired_altitude_out,
            desired_speed_mps=desired_speed,
            desired_heading_rad=wrap_angle(desired_heading),
            lateral_deviation_m=lateral,
            glide_slope_deviation_m=glide_deviation,
            horizontal_distance_m=distance,
            gear_command=gear,
            flaps_command=flaps,
            brake_command=brake,
            telemetry=self._touchdown_telemetry,
            flags=tuple(flags),
        )
