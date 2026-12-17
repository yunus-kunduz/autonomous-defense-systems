"""MAVLink v2 and ROS 2 status transport adapters for the P5 baseline.

MAVLink frames use the generated ``hybrid_vtol`` dialect and real MAVLink v2
wire format (STX 0xFD, CRC-16/MCRF4XX + CRC_EXTRA). ROS 2 message payloads are
represented as JSON dictionaries mirroring the ``hybrid_vtol_msgs/*.msg``
definitions; the rclpy bridge skeleton is provided under
``02-architecture/standards/ros2`` and is not executed without a ROS 2 runtime.

Safety boundary: every message here is read-only telemetry/status. There is no
cargo-release command message and no weapon/effector path.
"""

from __future__ import annotations

import io
import json
from collections.abc import Sequence
from typing import Any

from sensor_health import DropZoneCueResult, HealthReport, PayloadStatus

from . import mavlink_dialect
from .filters import EstimatorMode
from .models import positive_definite
from .scenario import ScenarioResult

MODE_TO_CODE: dict[str, int] = {
    EstimatorMode.NOMINAL.value: 0,
    EstimatorMode.DEGRADED_GNSS.value: 1,
    EstimatorMode.DEAD_RECKONING.value: 2,
    EstimatorMode.INVALID.value: 3,
}
HEALTH_TO_CODE: dict[str, int] = {
    "NOMINAL": 0,
    "DEGRADED": 1,
    "CRITICAL": 2,
    "INVALID": 3,
}
SAFE_ARM_TO_CODE: dict[str, int] = {
    "SAFE_LOCKED": 0,
    "ARMED": 1,
    "INHIBITED": 2,
    "FAULT": 3,
}
LOCK_TO_CODE: dict[str, int] = {
    "LOCKED": 0,
    "UNLOCKED": 1,
    "UNKNOWN": 2,
    "FAULT": 3,
}
INHIBIT_FLAG_BITS: dict[str, int] = {
    "payload_data_invalid": 0,
    "cargo_lock_invalid": 1,
    "cargo_actuator_fault": 2,
    "safe_arm_fault": 3,
    "cargo_mass_out_of_limits": 4,
    "cargo_cg_out_of_limits": 5,
    "payload_quality_low": 6,
    "safe_arm_not_armed": 7,
}
ROS2_TOPICS: dict[str, str] = {
    "nav_state": "/hybrid_vtol/nav_state",
    "health": "/hybrid_vtol/health",
    "dropzone_status": "/hybrid_vtol/dropzone_status",
    "cargo_status": "/hybrid_vtol/cargo_status",
}


def _new_mavlink() -> Any:
    """Create a MAVLink v2 dialect instance with deterministic sys/comp IDs."""
    return mavlink_dialect.MAVLink(io.BytesIO(), srcSystem=1, srcComponent=1)


def nav_flags(result: ScenarioResult) -> int:
    """Bit 0 valid, bit 1 GNSS recently accepted, bit 2 covariance PSD."""
    mode = EstimatorMode(result.summary.final_mode)
    valid = mode is not EstimatorMode.INVALID
    last_gnss = result.metrics.last_gnss_timestamp_s
    gnss_recent = last_gnss is not None and (float(result.time_s[-1]) - last_gnss) <= 1.0
    cov_psd = positive_definite(result.covariance_final)
    return (1 if valid else 0) | (2 if gnss_recent else 0) | (4 if cov_psd else 0)


def encode_nav_state_frame(result: ScenarioResult, timestamp_us: int) -> bytes:
    """Encode the final P5 state as a MAVLink v2 HYBRID_VTOL_NAV_STATE frame."""
    state = result.estimates[-1]
    mode_code = MODE_TO_CODE[result.summary.final_mode]
    mav = _new_mavlink()
    message = mav.hybrid_vtol_nav_state_encode(
        int(timestamp_us),
        float(state[0]),
        float(state[1]),
        float(state[2]),
        float(state[3]),
        float(state[4]),
        float(state[5]),
        float(state[6]),
        float(state[7]),
        float(result.position_uncertainty_m[-1]),
        float(result.confidence_index[-1]),
        int(mode_code),
        int(nav_flags(result)),
        int(result.metrics.rejected_updates),
        int(result.metrics.accepted_updates),
    )
    return bytes(message.pack(mav))


def encode_health_frame(
    timestamp_us: int,
    report: HealthReport,
    dropzone: DropZoneCueResult | None = None,
    sensor_fault_bitmask: int = 0,
    payload_inhibit_bitmask: int = 0,
) -> bytes:
    """Encode P4 HealthReport (and optional friendly-zone status) as MAVLink."""
    mav = _new_mavlink()
    friendly = 0 if dropzone is None else int(dropzone.friendly)
    dz_confidence = 0.0 if dropzone is None else float(dropzone.friendly_confidence)
    reason_count = 0 if dropzone is None else len(dropzone.reasons)
    message = mav.hybrid_vtol_health_encode(
        int(timestamp_us),
        int(sensor_fault_bitmask),
        int(payload_inhibit_bitmask),
        dz_confidence,
        int(HEALTH_TO_CODE.get(report.overall, 3)),
        int(report.health_ok_for_release),
        friendly,
        int(reason_count),
        len(report.degraded_modes),
    )
    return bytes(message.pack(mav))


def encode_dropzone_frame(
    timestamp_us: int,
    dropzone: DropZoneCueResult,
    rtk_status: int = 0,
    operator_confirmed: int | None = None,
    reason_bits: int = 0,
) -> bytes:
    """Encode P4 DropZoneCueResult as read-only friendly-zone telemetry."""
    mav = _new_mavlink()
    confirmed = (
        int(dropzone.operator_confirmed) if operator_confirmed is None else int(operator_confirmed)
    )
    message = mav.hybrid_vtol_dropzone_encode(
        int(timestamp_us),
        int(reason_bits),
        float(dropzone.friendly_confidence),
        float(dropzone.marker_quality if dropzone.marker_quality is not None else 0.0),
        float(dropzone.occupancy_quality if dropzone.occupancy_quality is not None else 0.0),
        int(dropzone.friendly),
        int(rtk_status),
        confirmed,
    )
    return bytes(message.pack(mav))


def inhibit_bitmask(flags: Sequence[str]) -> int:
    """Map P4 civil cargo inhibit flags to a stable 32-bit telemetry bitmask."""
    mask = 0
    for flag in flags:
        bit = INHIBIT_FLAG_BITS.get(flag, 31)
        mask |= 1 << bit
    return mask


def encode_cargo_status_frame(
    timestamp_us: int,
    payload: PayloadStatus,
    payload_quality_override: float | None = None,
) -> bytes:
    """Encode P4 PayloadStatus as MAVLink; ``monitor_only`` is hard-coded to 1."""
    mav = _new_mavlink()
    quality = (
        float(payload.payload_quality)
        if payload.payload_quality is not None
        else (0.0 if payload_quality_override is None else float(payload_quality_override))
    )
    message = mav.hybrid_vtol_cargo_status_encode(
        int(timestamp_us),
        int(inhibit_bitmask(payload.release_inhibit_flags)),
        quality,
        float(payload.cargo_mass_kg if payload.cargo_mass_kg is not None else 0.0),
        float(payload.cargo_cg_offset_m if payload.cargo_cg_offset_m is not None else 0.0),
        int(HEALTH_TO_CODE.get(payload.health, 3)),
        int(SAFE_ARM_TO_CODE.get(payload.safe_arm_state, 3)),
        int(LOCK_TO_CODE.get(payload.lock_state, 2)),
        1,
    )
    return bytes(message.pack(mav))


def decode_frame(frame: bytes) -> list[Any]:
    """Decode one or more MAVLink v2 frames using a fresh parser instance."""
    mav = _new_mavlink()
    messages = mav.parse_buffer(frame)
    if messages is None:
        return []
    return list(messages)


def _nav_state_fields(result: ScenarioResult, timestamp_us: int) -> dict[str, object]:
    state = result.estimates[-1]
    return {
        "timestamp_us": int(timestamp_us),
        "pn_m": float(state[0]),
        "pe_m": float(state[1]),
        "pd_m": float(state[2]),
        "vn_mps": float(state[3]),
        "ve_mps": float(state[4]),
        "vd_mps": float(state[5]),
        "psi_rad": float(state[6]),
        "yaw_rate_rps": float(state[7]),
        "position_uncertainty_m": float(result.position_uncertainty_m[-1]),
        "confidence_index": float(result.confidence_index[-1]),
        "mode": MODE_TO_CODE[result.summary.final_mode],
        "flags": nav_flags(result),
        "rejected_updates": int(result.metrics.rejected_updates),
        "accepted_updates": int(result.metrics.accepted_updates),
    }


def _health_fields(
    timestamp_us: int,
    report: HealthReport,
    dropzone: DropZoneCueResult | None,
    sensor_fault_bitmask: int,
    payload_inhibit_bitmask: int,
) -> dict[str, object]:
    return {
        "timestamp_us": int(timestamp_us),
        "sensor_fault_bitmask": int(sensor_fault_bitmask),
        "payload_inhibit_bitmask": int(payload_inhibit_bitmask),
        "dropzone_confidence": 0.0 if dropzone is None else float(dropzone.friendly_confidence),
        "overall": HEALTH_TO_CODE.get(report.overall, 3),
        "health_ok_for_release": int(report.health_ok_for_release),
        "dropzone_friendly": 0 if dropzone is None else int(dropzone.friendly),
        "dropzone_reason_count": 0 if dropzone is None else len(dropzone.reasons),
        "degraded_mode_count": len(report.degraded_modes),
    }


def _dropzone_fields(
    timestamp_us: int,
    dropzone: DropZoneCueResult,
    rtk_status: int,
    operator_confirmed: int | None,
    reason_bits: int,
) -> dict[str, object]:
    return {
        "timestamp_us": int(timestamp_us),
        "reason_bits": int(reason_bits),
        "confidence": float(dropzone.friendly_confidence),
        "marker_quality": float(
            dropzone.marker_quality if dropzone.marker_quality is not None else 0.0
        ),
        "occupancy_quality": float(
            dropzone.occupancy_quality if dropzone.occupancy_quality is not None else 0.0
        ),
        "friendly": int(dropzone.friendly),
        "rtk_status": int(rtk_status),
        "operator_confirmed": int(
            dropzone.operator_confirmed if operator_confirmed is None else operator_confirmed
        ),
    }


def _cargo_fields(timestamp_us: int, payload: PayloadStatus) -> dict[str, object]:
    return {
        "timestamp_us": int(timestamp_us),
        "inhibit_bitmask": inhibit_bitmask(payload.release_inhibit_flags),
        "payload_quality": float(
            payload.payload_quality if payload.payload_quality is not None else 0.0
        ),
        "cargo_mass_kg": float(payload.cargo_mass_kg if payload.cargo_mass_kg is not None else 0.0),
        "cargo_cg_offset_m": float(
            payload.cargo_cg_offset_m if payload.cargo_cg_offset_m is not None else 0.0
        ),
        "health": HEALTH_TO_CODE.get(payload.health, 3),
        "safe_arm_state": SAFE_ARM_TO_CODE.get(payload.safe_arm_state, 3),
        "lock_state": LOCK_TO_CODE.get(payload.lock_state, 2),
        "monitor_only": 1,
    }


def ros2_nav_state_message(result: ScenarioResult, timestamp_us: int) -> dict[str, object]:
    """ROS 2 NavState payload dictionary mirroring NavState.msg."""
    return _nav_state_fields(result, timestamp_us)


def ros2_health_status_message(
    timestamp_us: int,
    report: HealthReport,
    dropzone: DropZoneCueResult | None = None,
    sensor_fault_bitmask: int = 0,
    payload_inhibit_bitmask: int = 0,
) -> dict[str, object]:
    """ROS 2 HealthStatus payload dictionary mirroring HealthStatus.msg."""
    return _health_fields(
        timestamp_us, report, dropzone, sensor_fault_bitmask, payload_inhibit_bitmask
    )


def ros2_dropzone_status_message(
    timestamp_us: int,
    dropzone: DropZoneCueResult,
    rtk_status: int = 0,
    operator_confirmed: int | None = None,
    reason_bits: int = 0,
) -> dict[str, object]:
    """ROS 2 DropZoneStatus payload dictionary mirroring DropZoneStatus.msg."""
    return _dropzone_fields(timestamp_us, dropzone, rtk_status, operator_confirmed, reason_bits)


def ros2_cargo_status_message(timestamp_us: int, payload: PayloadStatus) -> dict[str, object]:
    """ROS 2 CargoStatus payload dictionary mirroring CargoStatus.msg."""
    return _cargo_fields(timestamp_us, payload)


def to_json_line(message: dict[str, object]) -> str:
    """Serialize one ROS 2 message dictionary as a deterministic JSON line."""
    return json.dumps(message, sort_keys=True, separators=(",", ":"))
