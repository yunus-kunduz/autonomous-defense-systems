"""Friendly drop-zone sensor cue and occupancy verification (P4).

Combines validated GNSS/RTK, camera fiducial, LiDAR occupancy, pre-briefed site
ID, and operator confirmation. Missing/stale/invalid/ambiguous/low-quality cues
are fail-closed: the zone is never friendly unless every mandatory cue passes.
This module is limited to civil relief cargo and never commands a release.
"""

from __future__ import annotations

import math
from dataclasses import dataclass

import numpy as np

from .models import latlon_horizontal_distance_m
from .validation import SensorStatus


@dataclass(frozen=True)
class DropZoneSensorConfig:
    """Pre-briefed friendly relief drop-zone thresholds."""

    site_id: str = "RELIEF-ALPHA"
    site_lat_deg: float = 39.9250
    site_lon_deg: float = 32.8369
    zone_radius_m: float = 30.0
    required_marker_id: str = "FIDUCIAL-7"
    min_marker_quality: float = 0.80
    min_occupancy_quality: float = 0.75
    min_friendly_confidence: float = 0.85
    required_rtk_status: tuple[str, ...] = ("FIXED",)


@dataclass(frozen=True)
class DropZoneCueResult:
    """Friendly-zone sensor assessment with explicit mandatory-cue reasons."""

    site_ok: bool
    rtk_ok: bool
    marker_ok: bool
    occupancy_clear: bool
    operator_confirmed: bool
    site_id: str
    rtk_distance_m: float | None
    rtk_status: str
    marker_id: str
    marker_quality: float | None
    occupancy: str
    occupancy_quality: float | None
    friendly_confidence: float
    friendly: bool
    reasons: tuple[str, ...]

    def as_evidence_dict(self) -> dict[str, object]:
        """Compatibility view for the P3 ``DropZoneEvidence`` fields."""

        occupancy = (
            self.occupancy if self.occupancy in {"CLEAR", "OCCUPIED", "UNKNOWN"} else "UNKNOWN"
        )
        return {
            "site_id": self.site_id,
            "rtk_within_zone": self.rtk_ok,
            "rtk_distance_m": self.rtk_distance_m if self.rtk_distance_m is not None else 999.0,
            "marker_id": self.marker_id,
            "marker_quality": self.marker_quality if self.marker_quality is not None else 0.0,
            "occupancy": occupancy,
            "operator_confirmed": self.operator_confirmed,
        }


class FriendlyZoneSensorVerifier:
    """Fail-closed friendly drop-zone verifier driven by validated sensor cues."""

    def __init__(self, config: DropZoneSensorConfig | None = None) -> None:
        self.config = config or DropZoneSensorConfig()

    def verify(
        self,
        site_id: str,
        gnss_status: SensorStatus,
        camera_status: SensorStatus,
        lidar_status: SensorStatus,
        operator_confirmed: bool,
    ) -> DropZoneCueResult:
        reasons: list[str] = []

        site_ok = site_id.strip() == self.config.site_id
        if not site_ok:
            reasons.append("site_id_unknown_or_mismatch")

        rtk_ok = False
        rtk_distance_m: float | None = None
        rtk_status = "INVALID"
        if not gnss_status.valid or gnss_status.value is None:
            reasons.append("rtk_invalid")
        else:
            lat_raw = gnss_status.value.get("lat_deg")
            lon_raw = gnss_status.value.get("lon_deg")
            rtk_status = str(gnss_status.value.get("rtk_status", "INVALID")).upper()
            if not isinstance(lat_raw, (int, float)) or not isinstance(lon_raw, (int, float)):
                reasons.append("rtk_invalid")
            else:
                rtk_distance_m = latlon_horizontal_distance_m(
                    self.config.site_lat_deg,
                    self.config.site_lon_deg,
                    float(lat_raw),
                    float(lon_raw),
                )
                allowed_status = {item.upper() for item in self.config.required_rtk_status}
                status_ok = rtk_status in allowed_status
                if not status_ok:
                    reasons.append("rtk_not_fixed")
                inside = (
                    math.isfinite(rtk_distance_m)
                    and 0.0 <= rtk_distance_m <= self.config.zone_radius_m
                )
                if not inside:
                    reasons.append("rtk_outside_drop_zone")
                rtk_ok = status_ok and inside

        marker_ok = False
        marker_id = ""
        marker_quality: float | None = None
        marker_present = False
        if not camera_status.valid or camera_status.value is None:
            reasons.append("camera_invalid")
        else:
            marker_present = bool(camera_status.value.get("marker_present", False))
            marker_id = str(camera_status.value.get("marker_id", ""))
            raw_quality = camera_status.value.get("marker_quality")
            if isinstance(raw_quality, (int, float)) and math.isfinite(float(raw_quality)):
                marker_quality = float(raw_quality)
            if not marker_present or not marker_id:
                reasons.append("marker_missing")
            elif marker_id != self.config.required_marker_id:
                reasons.append("marker_mismatch")
            elif marker_quality is None or marker_quality < self.config.min_marker_quality:
                reasons.append("marker_quality_low")
            marker_ok = (
                marker_present
                and marker_id == self.config.required_marker_id
                and marker_quality is not None
                and marker_quality >= self.config.min_marker_quality
            )

        occupancy_clear = False
        occupancy = "UNKNOWN"
        occupancy_quality: float | None = None
        if not lidar_status.valid or lidar_status.value is None:
            reasons.append("lidar_invalid")
        else:
            occupancy = str(lidar_status.value.get("occupancy", "UNKNOWN")).upper()
            raw_occupancy_quality = lidar_status.value.get("quality")
            if isinstance(raw_occupancy_quality, (int, float)) and math.isfinite(
                float(raw_occupancy_quality)
            ):
                occupancy_quality = float(raw_occupancy_quality)
            if occupancy == "CLEAR":
                if (
                    occupancy_quality is None
                    or occupancy_quality < self.config.min_occupancy_quality
                ):
                    reasons.append("occupancy_quality_low")
                else:
                    occupancy_clear = True
            elif occupancy == "OCCUPIED":
                reasons.append("drop_zone_occupancy_not_clear")
            else:
                reasons.append("drop_zone_occupancy_unknown")

        operator_ok = bool(operator_confirmed)
        if not operator_ok:
            reasons.append("operator_zone_not_confirmed")

        marker_score = (
            float(np.clip(marker_quality, 0.0, 1.0))
            if marker_ok and marker_quality is not None
            else 0.0
        )
        occupancy_score = (
            float(np.clip(occupancy_quality, 0.0, 1.0))
            if occupancy_clear and occupancy_quality is not None
            else 0.0
        )
        confidence = float(
            np.clip(
                0.25 * float(site_ok)
                + 0.25 * float(rtk_ok)
                + 0.30 * marker_score
                + 0.10 * occupancy_score
                + 0.10 * float(operator_ok),
                0.0,
                1.0,
            )
        )
        if confidence < self.config.min_friendly_confidence:
            reasons.append("friendly_confidence_below_threshold")

        friendly = (
            site_ok
            and rtk_ok
            and marker_ok
            and occupancy_clear
            and operator_ok
            and confidence >= self.config.min_friendly_confidence
        )
        return DropZoneCueResult(
            site_ok=site_ok,
            rtk_ok=rtk_ok,
            marker_ok=marker_ok,
            occupancy_clear=occupancy_clear,
            operator_confirmed=operator_ok,
            site_id=site_id,
            rtk_distance_m=rtk_distance_m,
            rtk_status=rtk_status,
            marker_id=marker_id,
            marker_quality=marker_quality,
            occupancy=occupancy,
            occupancy_quality=occupancy_quality,
            friendly_confidence=confidence,
            friendly=friendly,
            reasons=tuple(dict.fromkeys(reasons)),
        )
