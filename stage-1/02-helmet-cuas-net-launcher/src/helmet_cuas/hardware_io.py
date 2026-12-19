"""Concrete hardware adapters for the helmet C-UAS entry point.

The module imports camera/GPIO libraries lazily and accepts small underlying objects so the
adapters can be tested with fakes on a laptop.
"""

from __future__ import annotations

import math
import time
from collections.abc import Callable
from typing import Any


class HardwareIOError(RuntimeError):
    """Raised when a hardware library or actuator command is unavailable."""


class OpenCVCamera:
    """Small wrapper around ``cv2.VideoCapture`` with a fake-friendly seam."""

    def __init__(self, capture: Any) -> None:
        self._capture = capture

    @classmethod
    def open(
        cls,
        camera_id: int,
        *,
        width: int | None = None,
        height: int | None = None,
        fps: int | None = None,
    ) -> OpenCVCamera:
        try:
            import cv2  # type: ignore[import-not-found]
        except ImportError as exc:
            raise HardwareIOError("OpenCV is required for the camera adapter") from exc

        capture = cv2.VideoCapture(camera_id)
        if width is not None:
            capture.set(cv2.CAP_PROP_FRAME_WIDTH, width)
        if height is not None:
            capture.set(cv2.CAP_PROP_FRAME_HEIGHT, height)
        if fps is not None:
            capture.set(cv2.CAP_PROP_FPS, fps)
        return cls(capture)

    @property
    def is_opened(self) -> bool:
        return bool(self._capture.isOpened())

    def read(self) -> Any | None:
        ok, frame = self._capture.read()
        return frame if ok else None

    def release(self) -> None:
        self._capture.release()


class VL53L1XRangeSource:
    """Wrap the Adafruit VL53L1X sensor as a polling range source."""

    def __init__(self, sensor: Any) -> None:
        self._sensor = sensor

    def poll(self, now_s: float) -> float | None:
        del now_s
        if not self._sensor.data_ready:
            return None
        try:
            distance_cm = self._sensor.distance
        finally:
            self._sensor.clear_interrupt()
        if distance_cm is None:
            return None
        distance_cm = float(distance_cm)
        if not math.isfinite(distance_cm) or distance_cm <= 0.0:
            return None
        return distance_cm / 100.0

    def close(self) -> None:
        self._sensor.stop_ranging()


class RPiServoLauncher:
    """Pulse an MG90S servo through a GPIO PWM object."""

    def __init__(
        self,
        pwm: Any,
        *,
        safe_duty: float = 2.5,
        fire_duty: float = 7.5,
        dwell_s: float = 0.25,
        sleep: Callable[[float], None] = time.sleep,
    ) -> None:
        self._pwm = pwm
        self.safe_duty = safe_duty
        self.fire_duty = fire_duty
        self.dwell_s = dwell_s
        self._sleep = sleep

    def safe(self) -> None:
        self._pwm.ChangeDutyCycle(self.safe_duty)
        self._sleep(self.dwell_s)
        self._pwm.ChangeDutyCycle(0)

    def pulse(self) -> bool:
        """Pulse to the fire position and return to safe.

        A rejected GPIO/PWM command returns ``False`` after a best-effort safe attempt so
        the caller can latch its launcher fault state.
        """

        try:
            self._pwm.ChangeDutyCycle(self.fire_duty)
            self._sleep(self.dwell_s)
            self._pwm.ChangeDutyCycle(self.safe_duty)
            self._sleep(self.dwell_s)
            self._pwm.ChangeDutyCycle(0)
            return True
        except Exception:
            try:
                self.safe()
            except Exception:
                pass
            return False

    def close(self) -> None:
        try:
            self.safe()
        finally:
            self._pwm.stop()
