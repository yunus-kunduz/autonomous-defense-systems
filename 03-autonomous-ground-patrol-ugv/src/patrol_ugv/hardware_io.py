"""Serial hardware adapter for the patrol UGV.

The adapter is deliberately small: pyserial is imported lazily and the transport is injected
for tests. It assumes the microcontroller provides a fused local-frame pose and a forward range
measurement over a newline-delimited JSON protocol. The firmware side of that protocol is not
implemented or validated in this repository.
"""

from __future__ import annotations

import json
import math
from typing import Any, Protocol

from .core.kinematics import WheelSpeeds
from .core.obstacle import RangeSample
from .core.safety import SafetyTelemetry


class HardwareIOError(RuntimeError):
    """Raised when a hardware library or transport operation is unavailable."""


class SerialTransport(Protocol):
    """Minimal pyserial-like transport used by :class:`SerialRover`."""

    def readline(self) -> bytes: ...

    def write(self, data: bytes) -> Any: ...

    def close(self) -> None: ...


def _finite_number(data: dict[str, Any], key: str) -> float | None:
    value = data.get(key)
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        return None
    number = float(value)
    return number if math.isfinite(number) else None


class SerialRover:
    """Line-oriented serial rover implementing the scenario plant interface."""

    def __init__(self, transport: SerialTransport) -> None:
        self._transport = transport
        self._last_range: RangeSample | None = None
        self._closed = False

    @classmethod
    def open(cls, port: str, *, baudrate: int = 115200, timeout_s: float = 0.2) -> SerialRover:
        """Open a pyserial port with a bounded read timeout."""

        try:
            import serial  # type: ignore[import-untyped]
        except ImportError as exc:
            raise HardwareIOError("pyserial is required for the serial rover adapter") from exc
        try:
            transport = serial.Serial(port, baudrate=baudrate, timeout=timeout_s)
        except Exception as exc:
            raise HardwareIOError(f"failed to open serial port {port!r}: {exc}") from exc
        return cls(transport)

    def read_telemetry(self, now_s: float) -> SafetyTelemetry | None:
        """Read one JSON frame and return telemetry, or ``None`` on timeout/bad frame.

        A missing or malformed frame clears the cached range sample so the safety gate also
        sees a missing range rather than reusing the previous frame.
        """

        if self._closed:
            return None
        try:
            raw = self._transport.readline()
        except Exception as exc:
            raise HardwareIOError(f"serial read failed: {exc}") from exc
        self._last_range = None
        if not raw:
            return None
        try:
            decoded = raw.decode("utf-8") if isinstance(raw, (bytes, bytearray)) else str(raw)
            data = json.loads(decoded)
        except (UnicodeDecodeError, json.JSONDecodeError, TypeError):
            return None
        if not isinstance(data, dict):
            return None

        timestamp_s = _finite_number(data, "timestamp_s")
        north_m = _finite_number(data, "north_m")
        east_m = _finite_number(data, "east_m")
        yaw_rad = _finite_number(data, "yaw_rad")
        battery_v = _finite_number(data, "battery_v")
        tilt_rad = _finite_number(data, "tilt_rad")
        if (
            north_m is None
            or east_m is None
            or yaw_rad is None
            or battery_v is None
            or tilt_rad is None
        ):
            return None
        try:
            telemetry = SafetyTelemetry(
                timestamp_s=now_s if timestamp_s is None else timestamp_s,
                north_m=north_m,
                east_m=east_m,
                yaw_rad=yaw_rad,
                battery_v=battery_v,
                tilt_rad=tilt_rad,
            )
        except ValueError:
            return None

        raw_range = data.get("range_m")
        if raw_range is not None:
            range_number = _finite_number(data, "range_m")
            if range_number is not None:
                try:
                    self._last_range = RangeSample(distance_m=range_number, timestamp_s=now_s)
                except ValueError:
                    self._last_range = None
        return telemetry

    def read_range(self, now_s: float) -> RangeSample | None:
        """Return the range from the most recent telemetry frame."""

        del now_s
        return self._last_range

    def apply_wheels(self, wheels: WheelSpeeds) -> None:
        """Send a wheel-speed command in millimetres per second."""

        left_mm_s = round(wheels.left_mps * 1000.0)
        right_mm_s = round(wheels.right_mps * 1000.0)
        self._send(f"M,{left_mm_s},{right_mm_s}\n")

    def stop(self) -> None:
        """Send the explicit stop command."""

        self._send("S\n")

    def step(self, dt_s: float) -> None:
        """Serial telemetry advances on the device; no host-side step is required."""

        if dt_s <= 0.0:
            raise ValueError("dt_s must be positive")

    def close(self) -> None:
        """Close the serial transport once."""

        if not self._closed:
            self._transport.close()
            self._closed = True

    def __enter__(self) -> SerialRover:
        return self

    def __exit__(
        self,
        exc_type: type[BaseException] | None,
        exc: BaseException | None,
        traceback: object | None,
    ) -> None:
        del exc_type, exc, traceback
        try:
            self.stop()
        except HardwareIOError:
            pass
        self.close()

    def _send(self, line: str) -> None:
        if self._closed:
            raise HardwareIOError("serial rover is closed")
        try:
            self._transport.write(line.encode("ascii"))
        except Exception as exc:
            raise HardwareIOError(f"serial write failed: {exc}") from exc
