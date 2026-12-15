from __future__ import annotations

import math
import sys
from types import SimpleNamespace
from typing import Any

import pytest
from ibvs_uav import hardware_io
from ibvs_uav.hardware_io import HardwareIOError, MavlinkVehicle, OpenCVCamera


class FakeMav:
    def __init__(self) -> None:
        self.calls: list[tuple[str, tuple[Any, ...]]] = []

    def request_data_stream_send(self, *args: Any) -> None:
        self.calls.append(("request_data_stream_send", args))

    def command_long_send(self, *args: Any) -> None:
        self.calls.append(("command_long_send", args))

    def set_position_target_local_ned_send(self, *args: Any) -> None:
        self.calls.append(("set_position_target_local_ned_send", args))


class FakeMaster:
    target_system = 1
    target_component = 2

    def __init__(self) -> None:
        self.mav = FakeMav()
        self.messages: list[Any] = []
        self.heartbeat_timeout: float | None = None
        self.mode: str | None = None
        self.armed_timeout: float | None = None
        self.recv_types: list[str | None] = []

    def wait_heartbeat(self, timeout: float | None = None) -> None:
        self.heartbeat_timeout = timeout

    def set_mode(self, mode: str) -> None:
        self.mode = mode

    def motors_armed_wait(self, timeout: float | None = None) -> None:
        self.armed_timeout = timeout

    def recv_match(
        self,
        type: str | None = None,
        blocking: bool = True,
    ) -> Any | None:
        del blocking
        self.recv_types.append(type)
        if self.messages:
            return self.messages.pop(0)
        return None


class FakeMavlink:
    MAV_DATA_STREAM_ALL = 10
    MAV_CMD_COMPONENT_ARM_DISARM = 400
    MAV_CMD_NAV_TAKEOFF = 22
    MAV_CMD_DO_SET_SERVO = 183
    MAV_FRAME_BODY_NED = 8


class FakeMavutil:
    def __init__(self, master: FakeMaster) -> None:
        self.master = master
        self.mavlink = FakeMavlink()
        self.connection: tuple[str, int | None] | None = None

    def mavlink_connection(self, connection_str: str, baud: int | None = None) -> FakeMaster:
        self.connection = (connection_str, baud)
        return self.master


class FakeMessage:
    def __init__(self, kind: str, **values: Any) -> None:
        self._kind = kind
        for key, value in values.items():
            setattr(self, key, value)

    def get_type(self) -> str:
        return self._kind


def _vehicle() -> tuple[MavlinkVehicle, FakeMaster, FakeMavutil]:
    master = FakeMaster()
    mavutil = FakeMavutil(master)
    return MavlinkVehicle(master), master, mavutil


def test_mavlink_connect_and_basic_commands(monkeypatch: pytest.MonkeyPatch) -> None:
    master = FakeMaster()
    mavutil = FakeMavutil(master)
    monkeypatch.setattr(hardware_io, "_mavutil", lambda: mavutil)

    vehicle = MavlinkVehicle.connect("udp:127.0.0.1:14555", baud=921600)
    vehicle.wait_heartbeat(timeout_s=3.0)
    vehicle.request_data_streams(rate_hz=15)
    vehicle.set_mode("GUIDED")
    vehicle.arm(timeout_s=4.0)
    vehicle.takeoff(25.0)
    vehicle.set_servo(9, 1900)
    vehicle.send_velocity(1.0, 2.0, 3.0, 90.0)

    assert mavutil.connection == ("udp:127.0.0.1:14555", 921600)
    assert master.heartbeat_timeout == 3.0
    assert master.mode == "GUIDED"
    assert master.armed_timeout == 4.0
    names = [name for name, _ in master.mav.calls]
    assert names == [
        "request_data_stream_send",
        "command_long_send",
        "command_long_send",
        "command_long_send",
        "set_position_target_local_ned_send",
    ]
    servo_args = master.mav.calls[3][1]
    assert servo_args[2] == FakeMavlink.MAV_CMD_DO_SET_SERVO
    assert servo_args[4:6] == (9, 1900)
    velocity_args = master.mav.calls[4][1]
    assert velocity_args[8:11] == (1.0, 2.0, 3.0)
    assert velocity_args[-1] == pytest.approx(math.radians(90.0))


def test_mavlink_connect_without_baud(monkeypatch: pytest.MonkeyPatch) -> None:
    master = FakeMaster()
    mavutil = FakeMavutil(master)
    monkeypatch.setattr(hardware_io, "_mavutil", lambda: mavutil)

    MavlinkVehicle.connect("udp:127.0.0.1:14555")

    assert mavutil.connection == ("udp:127.0.0.1:14555", None)


def test_mavlink_missing_dependency_fails_closed(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setitem(sys.modules, "pymavlink", None)

    with pytest.raises(HardwareIOError, match="pymavlink"):
        hardware_io._mavutil()


def test_mavlink_dependency_loader_returns_the_module(monkeypatch: pytest.MonkeyPatch) -> None:
    fake_mavutil = object()
    monkeypatch.setitem(sys.modules, "pymavlink", SimpleNamespace(mavutil=fake_mavutil))

    assert hardware_io._mavutil() is fake_mavutil


def test_mavlink_drain_state_keeps_latest_complete_sample() -> None:
    vehicle, master, _ = _vehicle()
    master.messages = [
        FakeMessage("HEARTBEAT"),
        FakeMessage("LOCAL_POSITION_NED", x=10.0, y=20.0, z=-30.0),
        FakeMessage("ATTITUDE", yaw=0.25),
    ]

    sample = vehicle.drain_state()

    assert sample is not None
    assert (sample.north_m, sample.east_m, sample.altitude_m, sample.yaw_rad) == (
        10.0,
        20.0,
        30.0,
        0.25,
    )
    assert vehicle.drain_state() == sample


def test_mavlink_drain_state_rejects_incomplete_or_non_finite_samples() -> None:
    vehicle, master, _ = _vehicle()
    master.messages = [FakeMessage("LOCAL_POSITION_NED", x=1.0, y=2.0, z=-3.0)]
    assert vehicle.drain_state() is None

    master.messages = [
        FakeMessage("LOCAL_POSITION_NED", x=math.nan, y=2.0, z=-3.0),
        FakeMessage("ATTITUDE", yaw=0.0),
    ]
    assert vehicle.drain_state() is None


def test_mavlink_relative_altitude() -> None:
    vehicle, master, _ = _vehicle()
    master.messages = [FakeMessage("GLOBAL_POSITION_INT", relative_alt=1234)]
    assert vehicle.relative_altitude_m() == pytest.approx(1.234)

    master.messages = [FakeMessage("GLOBAL_POSITION_INT", relative_alt=math.nan)]
    assert vehicle.relative_altitude_m() is None
    assert vehicle.relative_altitude_m() is None


def test_open_cv_camera_fake_seam() -> None:
    class FakeCapture:
        def __init__(self) -> None:
            self.released = False

        def isOpened(self) -> bool:
            return True

        def read(self) -> tuple[bool, object | None]:
            return True, "frame"

        def release(self) -> None:
            self.released = True

    capture = FakeCapture()
    camera = OpenCVCamera(capture)

    assert camera.is_opened is True
    assert camera.read() == "frame"
    camera.release()
    assert capture.released is True


def test_open_cv_camera_open_uses_the_lazy_cv2_module(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    class FakeCapture:
        def isOpened(self) -> bool:
            return True

    capture = FakeCapture()
    calls: list[int] = []

    def video_capture(camera_id: int) -> FakeCapture:
        calls.append(camera_id)
        return capture

    monkeypatch.setitem(sys.modules, "cv2", SimpleNamespace(VideoCapture=video_capture))

    camera = OpenCVCamera.open(2)

    assert calls == [2]
    assert camera.is_opened is True


def test_open_cv_camera_missing_dependency_fails_closed(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setitem(sys.modules, "cv2", None)

    with pytest.raises(HardwareIOError, match="OpenCV"):
        OpenCVCamera.open(0)
