from __future__ import annotations

import math
import sys
from types import SimpleNamespace
from typing import Any

import pytest
from helmet_cuas.hardware_io import (
    HardwareIOError,
    OpenCVCamera,
    RPiServoLauncher,
    VL53L1XRangeSource,
)


class FakeSensor:
    def __init__(self, readings: list[object]) -> None:
        self.readings = readings
        self.clear_count = 0
        self.stopped = False

    @property
    def data_ready(self) -> bool:
        return bool(self.readings)

    @property
    def distance(self) -> object:
        return self.readings.pop(0)

    def clear_interrupt(self) -> None:
        self.clear_count += 1

    def stop_ranging(self) -> None:
        self.stopped = True


class FakePwm:
    def __init__(self, fail_on: float | None = None) -> None:
        self.duties: list[float] = []
        self.fail_on = fail_on
        self.stopped = False

    def ChangeDutyCycle(self, duty: float) -> None:
        if self.fail_on is not None and duty == self.fail_on:
            raise RuntimeError("pwm failure")
        self.duties.append(duty)

    def stop(self) -> None:
        self.stopped = True


def test_vl53l1x_range_source_polls_and_closes() -> None:
    sensor = FakeSensor([234, None, 0, math.nan])
    source = VL53L1XRangeSource(sensor)

    assert source.poll(0.0) == pytest.approx(2.34)
    assert source.poll(0.1) is None
    assert source.poll(0.2) is None
    assert source.poll(0.3) is None
    assert sensor.clear_count == 4
    source.close()
    assert sensor.stopped is True


def test_vl53l1x_does_not_read_without_data_ready() -> None:
    sensor = FakeSensor([])
    source = VL53L1XRangeSource(sensor)

    assert source.poll(0.0) is None
    assert sensor.clear_count == 0


def test_servo_launcher_pulses_and_returns_safe() -> None:
    pwm = FakePwm()
    sleeps: list[float] = []
    launcher = RPiServoLauncher(pwm, sleep=sleeps.append)

    assert launcher.pulse() is True
    assert pwm.duties == [7.5, 2.5, 0]
    assert sleeps == [0.25, 0.25]
    launcher.close()
    assert pwm.stopped is True
    assert pwm.duties[-2:] == [2.5, 0]


def test_servo_launcher_failure_attempts_safe() -> None:
    pwm = FakePwm(fail_on=7.5)
    launcher = RPiServoLauncher(pwm, sleep=lambda _: None)

    assert launcher.pulse() is False
    assert pwm.duties == [2.5, 0]


def test_servo_launcher_failure_while_attempting_safe_still_returns_false() -> None:
    class FailingPwm:
        def ChangeDutyCycle(self, duty: float) -> None:
            raise RuntimeError(f"pwm failure at {duty}")

        def stop(self) -> None:
            pass

    launcher = RPiServoLauncher(FailingPwm(), sleep=lambda _: None)

    assert launcher.pulse() is False


def test_open_cv_camera_open_configures_capture(monkeypatch: pytest.MonkeyPatch) -> None:
    class FakeCapture:
        def __init__(self) -> None:
            self.settings: list[tuple[int, int]] = []

        def isOpened(self) -> bool:
            return True

        def set(self, key: int, value: int) -> None:
            self.settings.append((key, value))

    capture = FakeCapture()
    cv2 = SimpleNamespace(
        VideoCapture=lambda camera_id: capture,
        CAP_PROP_FRAME_WIDTH=3,
        CAP_PROP_FRAME_HEIGHT=4,
        CAP_PROP_FPS=5,
    )
    monkeypatch.setitem(sys.modules, "cv2", cv2)

    camera = OpenCVCamera.open(1, width=640, height=480, fps=30)

    assert camera.is_opened is True
    assert capture.settings == [(3, 640), (4, 480), (5, 30)]

    default_camera = OpenCVCamera.open(0)
    assert default_camera.is_opened is True
    assert capture.settings == [(3, 640), (4, 480), (5, 30)]


def test_open_cv_camera_missing_dependency_fails_closed(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setitem(sys.modules, "cv2", None)

    with pytest.raises(HardwareIOError, match="OpenCV"):
        OpenCVCamera.open(0)


def test_open_cv_camera_fake_seam() -> None:
    class FakeCapture:
        def __init__(self) -> None:
            self.released = False
            self.settings: list[tuple[int, int]] = []

        def isOpened(self) -> bool:
            return True

        def set(self, key: int, value: int) -> None:
            self.settings.append((key, value))

        def read(self) -> tuple[bool, Any | None]:
            return True, "frame"

        def release(self) -> None:
            self.released = True

    capture = FakeCapture()
    camera = OpenCVCamera(capture)

    assert camera.is_opened is True
    assert camera.read() == "frame"
    camera.release()
    assert capture.released is True
