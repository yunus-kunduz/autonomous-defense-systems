from __future__ import annotations

import json
import sys
import types
from typing import Any

import pytest
from patrol_ugv import hardware_io
from patrol_ugv.core import WheelSpeeds
from patrol_ugv.hardware_io import HardwareIOError, SerialRover


class FakeTransport:
    def __init__(self, lines: list[bytes] | None = None) -> None:
        self.lines = list(lines or [])
        self.writes: list[bytes] = []
        self.closed = 0
        self.read_error: Exception | None = None
        self.write_error: Exception | None = None

    def readline(self) -> bytes:
        if self.read_error is not None:
            raise self.read_error
        return self.lines.pop(0) if self.lines else b""

    def write(self, data: bytes) -> int:
        if self.write_error is not None:
            raise self.write_error
        self.writes.append(data)
        return len(data)

    def close(self) -> None:
        self.closed += 1


def _frame(**overrides: Any) -> bytes:
    payload: dict[str, Any] = {
        "north_m": 1.5,
        "east_m": -2.0,
        "yaw_rad": 0.25,
        "battery_v": 12.2,
        "tilt_rad": 0.1,
        "range_m": 3.5,
    }
    payload.update(overrides)
    return (json.dumps(payload) + "\n").encode("utf-8")


def test_read_telemetry_and_range_from_one_frame() -> None:
    transport = FakeTransport([_frame(timestamp_s=0.4)])
    rover = SerialRover(transport)

    telemetry = rover.read_telemetry(1.0)
    assert telemetry is not None
    assert telemetry.timestamp_s == 0.4
    assert telemetry.north_m == 1.5
    assert telemetry.east_m == -2.0
    assert telemetry.yaw_rad == 0.25
    assert telemetry.battery_v == 12.2
    assert telemetry.tilt_rad == 0.1
    sample = rover.read_range(1.0)
    assert sample is not None
    assert sample.distance_m == 3.5
    assert sample.timestamp_s == 1.0


def test_missing_timestamp_uses_host_time_and_null_range_is_none() -> None:
    rover = SerialRover(FakeTransport([_frame(range_m=None)]))
    telemetry = rover.read_telemetry(2.0)
    assert telemetry is not None
    assert telemetry.timestamp_s == 2.0
    assert rover.read_range(2.0) is None


@pytest.mark.parametrize(
    "raw",
    [
        b"",
        b"not-json\n",
        b"[]\n",
        b"\xff\n",
        _frame(north_m=True),
        _frame(north_m="1.0"),
        _frame(battery_v=None),
        _frame(battery_v=-1.0),
        _frame(tilt_rad=-0.1),
    ],
)
def test_bad_or_incomplete_frame_fails_safe_and_clears_range(raw: bytes) -> None:
    transport = FakeTransport([_frame(), raw])
    rover = SerialRover(transport)
    assert rover.read_telemetry(0.0) is not None
    assert rover.read_range(0.0) is not None

    assert rover.read_telemetry(0.1) is None
    assert rover.read_range(0.1) is None


def test_invalid_range_value_is_ignored_not_fatal() -> None:
    rover = SerialRover(FakeTransport([_frame(range_m=-2.0)]))
    assert rover.read_telemetry(0.0) is not None
    assert rover.read_range(0.0) is None

    non_numeric = SerialRover(FakeTransport([_frame(range_m="5.0")]))
    assert non_numeric.read_telemetry(0.0) is not None
    assert non_numeric.read_range(0.0) is None


def test_read_error_raises_hardware_error_and_closed_read_returns_none() -> None:
    transport = FakeTransport()
    transport.read_error = OSError("unplugged")
    rover = SerialRover(transport)

    with pytest.raises(HardwareIOError, match="serial read failed"):
        rover.read_telemetry(0.0)

    transport.read_error = None
    rover.close()
    rover.close()
    assert transport.closed == 1
    assert rover.read_telemetry(0.0) is None
    assert rover.read_range(0.0) is None


def test_apply_wheels_stop_and_context_manager_write_protocol() -> None:
    transport = FakeTransport()
    rover = SerialRover(transport)
    rover.apply_wheels(WheelSpeeds(0.1234, -0.2))
    rover.stop()
    rover.step(0.1)

    assert transport.writes == [b"M,123,-200\n", b"S\n"]
    with pytest.raises(ValueError):
        rover.step(0.0)

    with rover as context:
        assert context is rover
    assert transport.writes[-1] == b"S\n"
    assert transport.closed == 1


def test_write_errors_raise_hardware_error() -> None:
    transport = FakeTransport()
    transport.write_error = OSError("broken pipe")
    rover = SerialRover(transport)

    with pytest.raises(HardwareIOError, match="serial write failed"):
        rover.apply_wheels(WheelSpeeds(0.1, 0.1))
    with pytest.raises(HardwareIOError, match="serial write failed"):
        rover.stop()

    rover.close()
    with pytest.raises(HardwareIOError, match="closed"):
        rover.stop()


def test_context_manager_still_closes_when_stop_write_fails() -> None:
    transport = FakeTransport()
    transport.write_error = OSError("broken pipe")
    rover = SerialRover(transport)

    rover.__exit__(None, None, None)
    assert transport.closed == 1


def test_open_requires_pyserial(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setitem(sys.modules, "serial", None)

    with pytest.raises(HardwareIOError, match="pyserial"):
        SerialRover.open("/dev/ttyUSB0")


def test_open_wraps_serial_errors_and_returns_rover(monkeypatch: pytest.MonkeyPatch) -> None:
    transport = FakeTransport()

    class FakeSerial:
        def __init__(self, port: str, *, baudrate: int, timeout: float) -> None:
            if port == "bad":
                raise OSError("no such device")
            assert port == "/dev/ttyUSB0"
            assert baudrate == 57600
            assert timeout == 0.1
            self.transport = transport

        def readline(self) -> bytes:
            return self.transport.readline()

        def write(self, data: bytes) -> int:
            return self.transport.write(data)

        def close(self) -> None:
            self.transport.close()

    monkeypatch.setitem(sys.modules, "serial", types.SimpleNamespace(Serial=FakeSerial))

    with pytest.raises(HardwareIOError, match="failed to open serial port"):
        SerialRover.open("bad")

    rover = SerialRover.open("/dev/ttyUSB0", baudrate=57600, timeout_s=0.1)
    assert isinstance(rover, SerialRover)
    rover.close()
    assert hardware_io.HardwareIOError is HardwareIOError
