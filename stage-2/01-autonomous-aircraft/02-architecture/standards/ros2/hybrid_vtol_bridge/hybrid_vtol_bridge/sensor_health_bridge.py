"""ROS 2 rclpy bridge skeleton for P4/P5 status messages.

This file is provided for a ROS 2 runtime (not installed in the local baseline
environment) and has not been executed locally. It publishes status/telemetry
only: there is no release-command publisher, service, or action, and no
weapon/effector interface. Civil cargo release remains the FCC-local ADR-0002
gate with physical safe/arm and HITL approval.
"""

from __future__ import annotations

from dataclasses import dataclass

import rclpy
from hybrid_vtol_msgs.msg import CargoStatus, DropZoneStatus, HealthStatus, NavState
from rclpy.node import Node

NAV_STATE_FIELDS = (
    "timestamp_us",
    "pn_m",
    "pe_m",
    "pd_m",
    "vn_mps",
    "ve_mps",
    "vd_mps",
    "psi_rad",
    "yaw_rate_rps",
    "position_uncertainty_m",
    "confidence_index",
    "mode",
    "flags",
    "rejected_updates",
    "accepted_updates",
)
HEALTH_STATUS_FIELDS = (
    "timestamp_us",
    "sensor_fault_bitmask",
    "payload_inhibit_bitmask",
    "dropzone_confidence",
    "overall",
    "health_ok_for_release",
    "dropzone_friendly",
    "dropzone_reason_count",
    "degraded_mode_count",
)
DROPZONE_STATUS_FIELDS = (
    "timestamp_us",
    "reason_bits",
    "confidence",
    "marker_quality",
    "occupancy_quality",
    "friendly",
    "rtk_status",
    "operator_confirmed",
)
CARGO_STATUS_FIELDS = (
    "timestamp_us",
    "inhibit_bitmask",
    "payload_quality",
    "cargo_mass_kg",
    "cargo_cg_offset_m",
    "health",
    "safe_arm_state",
    "lock_state",
    "monitor_only",
)


@dataclass(frozen=True)
class NavStatePayload:
    timestamp_us: int
    pn_m: float
    pe_m: float
    pd_m: float
    vn_mps: float
    ve_mps: float
    vd_mps: float
    psi_rad: float
    yaw_rate_rps: float
    position_uncertainty_m: float
    confidence_index: float
    mode: int
    flags: int
    rejected_updates: int
    accepted_updates: int


class SensorHealthBridge(Node):
    """Publishes status-only ROS 2 topics; never commands cargo release."""

    def __init__(self) -> None:
        super().__init__("hybrid_vtol_sensor_health_bridge")
        self._nav_pub = self.create_publisher(NavState, "/hybrid_vtol/nav_state", 10)
        self._health_pub = self.create_publisher(HealthStatus, "/hybrid_vtol/health", 10)
        self._dropzone_pub = self.create_publisher(
            DropZoneStatus, "/hybrid_vtol/dropzone_status", 10
        )
        self._cargo_pub = self.create_publisher(CargoStatus, "/hybrid_vtol/cargo_status", 10)

    @staticmethod
    def _validate_fields(fields: dict[str, object], allowed: tuple[str, ...], kind: str) -> None:
        unknown = sorted(set(fields) - set(allowed))
        if unknown:
            raise ValueError(f"Unknown {kind} fields: {unknown}")

    def publish_nav_state(self, payload: NavStatePayload) -> None:
        msg = NavState()
        for field_name in NAV_STATE_FIELDS:
            setattr(msg, field_name, getattr(payload, field_name))
        self._nav_pub.publish(msg)

    def publish_health_status(self, **fields: object) -> None:
        self._validate_fields(fields, HEALTH_STATUS_FIELDS, "HealthStatus")
        msg = HealthStatus()
        for name, value in fields.items():
            setattr(msg, name, value)
        self._health_pub.publish(msg)

    def publish_dropzone_status(self, **fields: object) -> None:
        self._validate_fields(fields, DROPZONE_STATUS_FIELDS, "DropZoneStatus")
        msg = DropZoneStatus()
        for name, value in fields.items():
            setattr(msg, name, value)
        self._dropzone_pub.publish(msg)

    def publish_cargo_status(self, **fields: object) -> None:
        self._validate_fields(fields, CARGO_STATUS_FIELDS, "CargoStatus")
        msg = CargoStatus()
        for name, value in fields.items():
            setattr(msg, name, value)
        # Hard safety invariant: this transport is monitor/status only and has
        # no release command publisher, service or action.
        msg.monitor_only = 1
        self._cargo_pub.publish(msg)


def main(args: list[str] | None = None) -> None:
    rclpy.init(args=args)
    node = SensorHealthBridge()
    try:
        rclpy.spin(node)
    finally:
        node.destroy_node()
        rclpy.shutdown()


if __name__ == "__main__":
    main()
