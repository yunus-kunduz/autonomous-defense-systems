"""Concrete hardware adapters for the UAV entry points.

The module imports hardware libraries lazily so the pure adapter/scenario tests can still
run on a laptop. Methods accept small underlying objects (a MAVLink master or a camera
capture) where practical, which also makes them testable with fakes.
"""

from __future__ import annotations

import math
from typing import Any

from .replay import TelemetrySample


class HardwareIOError(RuntimeError):
    """Raised when an optional hardware library is unavailable or a command is invalid."""


def _mavutil() -> Any:
    try:
        from pymavlink import mavutil  # type: ignore[import-not-found]
    except ImportError as exc:
        raise HardwareIOError("pymavlink is required for the UAV hardware adapter") from exc
    return mavutil


class MavlinkVehicle:
    """Thin MAVLink wrapper for telemetry, velocity commands, and payload servos."""

    def __init__(self, master: Any) -> None:
        self.master = master
        self._last_position: Any | None = None
        self._last_attitude: Any | None = None

    @classmethod
    def connect(cls, connection_str: str, baud: int | None = None) -> MavlinkVehicle:
        mavutil = _mavutil()
        if baud is None:
            master = mavutil.mavlink_connection(connection_str)
        else:
            master = mavutil.mavlink_connection(connection_str, baud=baud)
        return cls(master)

    def wait_heartbeat(self, timeout_s: float = 30.0) -> None:
        self.master.wait_heartbeat(timeout=timeout_s)

    def request_data_streams(self, rate_hz: int = 20) -> None:
        mavutil = _mavutil()
        self.master.mav.request_data_stream_send(
            self.master.target_system,
            self.master.target_component,
            mavutil.mavlink.MAV_DATA_STREAM_ALL,
            rate_hz,
            1,
        )

    def set_mode(self, mode: str) -> None:
        self.master.set_mode(mode)

    def arm(self, timeout_s: float = 10.0) -> None:
        mavutil = _mavutil()
        self.master.mav.command_long_send(
            self.master.target_system,
            self.master.target_component,
            mavutil.mavlink.MAV_CMD_COMPONENT_ARM_DISARM,
            0,
            1,
            0,
            0,
            0,
            0,
            0,
            0,
        )
        self.master.motors_armed_wait(timeout=timeout_s)

    def takeoff(self, altitude_m: float) -> None:
        mavutil = _mavutil()
        self.master.mav.command_long_send(
            self.master.target_system,
            self.master.target_component,
            mavutil.mavlink.MAV_CMD_NAV_TAKEOFF,
            0,
            0,
            0,
            0,
            0,
            0,
            0,
            altitude_m,
        )

    def send_velocity(
        self,
        vx_mps: float,
        vy_mps: float,
        vz_mps: float,
        yaw_rate_deg_s: float,
    ) -> None:
        mavutil = _mavutil()
        self.master.mav.set_position_target_local_ned_send(
            0,
            self.master.target_system,
            self.master.target_component,
            mavutil.mavlink.MAV_FRAME_BODY_NED,
            0b0000011111000111,
            0,
            0,
            0,
            vx_mps,
            vy_mps,
            vz_mps,
            0,
            0,
            0,
            0,
            math.radians(yaw_rate_deg_s),
        )

    def set_servo(self, channel: int, pwm: int) -> None:
        mavutil = _mavutil()
        self.master.mav.command_long_send(
            self.master.target_system,
            self.master.target_component,
            mavutil.mavlink.MAV_CMD_DO_SET_SERVO,
            0,
            channel,
            pwm,
            0,
            0,
            0,
            0,
            0,
        )

    def drain_state(self) -> TelemetrySample | None:
        while True:
            message = self.master.recv_match(blocking=False)
            if message is None:
                break
            kind = message.get_type()
            if kind == "LOCAL_POSITION_NED":
                self._last_position = message
            elif kind == "ATTITUDE":
                self._last_attitude = message

        if self._last_position is None or self._last_attitude is None:
            return None

        position = self._last_position
        attitude = self._last_attitude
        values = (
            float(position.x),
            float(position.y),
            float(-position.z),
            float(attitude.yaw),
        )
        if not all(math.isfinite(value) for value in values):
            return None
        return TelemetrySample(
            north_m=values[0],
            east_m=values[1],
            altitude_m=values[2],
            yaw_rad=values[3],
        )

    def relative_altitude_m(self) -> float | None:
        message = self.master.recv_match(type="GLOBAL_POSITION_INT", blocking=False)
        if message is None:
            return None
        altitude = float(message.relative_alt) / 1000.0
        return altitude if math.isfinite(altitude) else None


class OpenCVCamera:
    """Small wrapper around ``cv2.VideoCapture`` with a fake-friendly seam."""

    def __init__(self, capture: Any) -> None:
        self._capture = capture

    @classmethod
    def open(cls, camera_id: int) -> OpenCVCamera:
        try:
            import cv2  # type: ignore[import-not-found]
        except ImportError as exc:
            raise HardwareIOError("OpenCV is required for the UAV camera adapter") from exc

        return cls(cv2.VideoCapture(camera_id))

    @property
    def is_opened(self) -> bool:
        return bool(self._capture.isOpened())

    def read(self) -> Any | None:
        ok, frame = self._capture.read()
        return frame if ok else None

    def release(self) -> None:
        self._capture.release()
