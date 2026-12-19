from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import hardware_patrol
import pytest
from patrol_ugv.adapters import SimulatedPlant
from patrol_ugv.core import SafetyTelemetry
from patrol_ugv.hardware_io import HardwareIOError, SerialRover
from patrol_ugv.runtime import RuntimeSession


class FakeRover(SimulatedPlant):
    def __init__(self, **kwargs: Any) -> None:
        super().__init__(**kwargs)
        self.closed = False

    def close(self) -> None:
        self.closed = True


class FailingRover(FakeRover):
    def read_telemetry(self, now_s: float) -> SafetyTelemetry | None:
        del now_s
        raise HardwareIOError("serial read failed")


def test_hardware_main_runs_with_injected_rover(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    rover = FakeRover(range_m=5.0)
    event_path = tmp_path / "hardware-events.jsonl"
    output = tmp_path / "hardware-summary.json"
    monkeypatch.setenv("PATROL_CODE_REVISION", "bench-rev")
    monkeypatch.setenv("PATROL_EVENT_LOG", str(event_path))

    def fake_open(*args: object, **kwargs: object) -> FakeRover:
        del args, kwargs
        return rover

    monkeypatch.setattr(SerialRover, "open", fake_open)
    monkeypatch.setattr(hardware_patrol, "_sleep", lambda _: None)

    code = hardware_patrol.main(["--port", "/dev/fake", "--steps", "800", "--output", str(output)])

    assert code == 0
    assert rover.closed is True
    summary = json.loads(output.read_text(encoding="utf-8"))
    assert summary["kind"] == "ugv-hardware-summary"
    assert summary["evidence_level"] == "bench"
    assert summary["code_revision"] == "bench-rev"
    assert summary["returned_home"] is True
    assert summary["route_complete"] is True
    lines = event_path.read_text(encoding="utf-8").splitlines()
    assert json.loads(lines[0])["event"] == "entrypoint.start"
    assert json.loads(lines[-1])["event"] == "entrypoint.end"


def test_hardware_main_open_failure_returns_io_error(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("PATROL_CODE_REVISION", "bench-rev")

    def fail_open(*args: object, **kwargs: object) -> FakeRover:
        del args, kwargs
        raise HardwareIOError("no port")

    monkeypatch.setattr(SerialRover, "open", fail_open)
    assert hardware_patrol.main(["--port", "/dev/missing"]) == 2


def test_hardware_main_runtime_io_error_returns_three(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    rover = FailingRover()
    monkeypatch.setenv("PATROL_CODE_REVISION", "bench-rev")
    monkeypatch.delenv("PATROL_EVENT_LOG", raising=False)

    def fake_open(*args: object, **kwargs: object) -> FakeRover:
        del args, kwargs
        return rover

    monkeypatch.setattr(SerialRover, "open", fake_open)
    assert hardware_patrol.main(["--port", "/dev/fake", "--steps", "2"]) == 3
    assert rover.closed is True


def test_hardware_main_missing_revision_returns_two(monkeypatch: pytest.MonkeyPatch) -> None:
    def fail_create(*args: object, **kwargs: object) -> object:
        del args, kwargs
        raise RuntimeError("PATROL_CODE_REVISION is required")

    monkeypatch.setattr(RuntimeSession, "create", fail_create)
    assert hardware_patrol.main(["--port", "/dev/fake"]) == 2
