from __future__ import annotations

import importlib
import sys
import types
from typing import Any

import pytest


class _FakePwm:
    def __init__(self) -> None:
        self.duties: list[float] = []
        self.stopped = False

    def start(self, duty: float) -> None:
        self.duties.append(duty)

    def ChangeDutyCycle(self, duty: float) -> None:  # noqa: N802 - mirrors RPi.GPIO
        self.duties.append(duty)

    def stop(self) -> None:
        self.stopped = True


class _FakeGPIO:
    BCM = "BCM"
    OUT = "OUT"

    def __init__(self, pwm: _FakePwm) -> None:
        self._pwm = pwm
        self.cleaned_up = False

    def setmode(self, mode: object) -> None:
        del mode

    def setup(self, pin: int, mode: object) -> None:
        del pin, mode

    def PWM(self, pin: int, frequency: int) -> _FakePwm:  # noqa: N802 - mirrors RPi.GPIO
        del pin, frequency
        return self._pwm

    def cleanup(self) -> None:
        self.cleaned_up = True


def _import_detector(monkeypatch: pytest.MonkeyPatch) -> Any:
    # cv2 is an optional hardware dependency; stub it so the entry point imports on a
    # desktop test host.
    monkeypatch.setitem(sys.modules, "cv2", types.ModuleType("cv2"))
    sys.modules.pop("helmet_cuas_detector", None)
    return importlib.import_module("helmet_cuas_detector")


def test_controller_init_cleans_up_partial_hardware(monkeypatch: pytest.MonkeyPatch) -> None:
    detector = _import_detector(monkeypatch)
    pwm = _FakePwm()
    gpio = _FakeGPIO(pwm)

    class _FailingTof:
        def __init__(self, i2c: object) -> None:
            del i2c
            raise RuntimeError("tof not present")

    monkeypatch.setattr(detector, "HARDWARE_MODE", True)
    monkeypatch.setattr(detector, "GPIO", gpio, raising=False)
    monkeypatch.setattr(
        detector,
        "busio",
        types.SimpleNamespace(I2C=lambda scl, sda: object()),
        raising=False,
    )
    monkeypatch.setattr(
        detector,
        "board",
        types.SimpleNamespace(SCL="SCL", SDA="SDA"),
        raising=False,
    )
    monkeypatch.setattr(
        detector,
        "adafruit_vl53l1x",
        types.SimpleNamespace(VL53L1X=_FailingTof),
        raising=False,
    )
    monkeypatch.setattr(detector.time, "sleep", lambda _seconds: None)

    with pytest.raises(RuntimeError, match="tof not present"):
        detector.HelmetCUASController()

    assert gpio.cleaned_up is True
    assert pwm.stopped is True
    assert pwm.duties[-1] == 0.0
