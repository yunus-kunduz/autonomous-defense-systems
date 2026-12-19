from __future__ import annotations

import json
from pathlib import Path

import gateway_perimeter
import pytest
from rf_perimeter.adapters import SimulatedRfEnvironment, default_emitters, default_sensor_nodes
from rf_perimeter.core import BearingSample
from rf_perimeter.network_io import HardwareIOError, UdpSensorGateway
from rf_perimeter.runtime import RuntimeSession


class FakeGateway(SimulatedRfEnvironment):
    def __init__(self) -> None:
        super().__init__(default_sensor_nodes(), default_emitters(), seed=7)
        self.closed = False
        self._errors = ["bad-datagram"]
        self.drained = False

    def drain_errors(self) -> tuple[str, ...]:
        if self.drained:
            return ()
        self.drained = True
        return tuple(self._errors)

    def close(self) -> None:
        self.closed = True


class FailingGateway(FakeGateway):
    def scan(self, now_s: float) -> list[BearingSample]:
        del now_s
        raise HardwareIOError("receive-failed")


def test_parse_sensor_spec_accepts_valid_and_rejects_bad_specs() -> None:
    node = gateway_perimeter._parse_sensor_spec("S1:10.5:-20")
    assert node.sensor_id == "S1"
    assert node.position.north_m == 10.5
    assert node.position.east_m == -20.0
    for bad in ("S1:10", "S1:a:2", ":1:2", "S1:nan:2", "S1:inf:2"):
        with pytest.raises(ValueError):
            gateway_perimeter._parse_sensor_spec(bad)


def test_gateway_main_runs_with_injected_gateway_and_emits_events(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    gateway = FakeGateway()
    output = tmp_path / "gateway-summary.json"
    events = tmp_path / "gateway-events.jsonl"
    monkeypatch.setenv("RFPERIM_CODE_REVISION", "bench-rev")
    monkeypatch.setenv("RFPERIM_EVENT_LOG", str(events))

    def fake_open(*args: object, **kwargs: object) -> FakeGateway:
        del args, kwargs
        return gateway

    monkeypatch.setattr(UdpSensorGateway, "open", staticmethod(fake_open))
    monkeypatch.setattr(gateway_perimeter, "_sleep", lambda _: None)

    code = gateway_perimeter.main(["--steps", "5", "--output", str(output)])

    assert code == 0
    assert gateway.closed is True
    summary = json.loads(output.read_text(encoding="utf-8"))
    assert summary["kind"] == "rf-perimeter-gateway-summary"
    assert summary["evidence_level"] == "bench"
    assert summary["code_revision"] == "bench-rev"
    assert summary["steps"] == 5
    assert summary["final_state"] == "COMPLETE"
    assert summary["decode_error_count"] == 1
    assert summary["event_log"] == str(events)
    assert "not valid without physically deployed" in summary["note"]
    lines = [json.loads(line) for line in events.read_text(encoding="utf-8").splitlines()]
    assert lines[0]["event"] == "entrypoint.start"
    assert lines[-1]["event"] == "entrypoint.end"
    assert any(line["event"] == "gateway.decode_error" for line in lines)


def test_gateway_main_accepts_custom_sensors_and_field_evidence(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    gateway = FakeGateway()
    output = tmp_path / "summary.json"
    monkeypatch.setenv("RFPERIM_CODE_REVISION", "field-rev")
    monkeypatch.delenv("RFPERIM_EVENT_LOG", raising=False)
    monkeypatch.setattr(
        UdpSensorGateway,
        "open",
        staticmethod(lambda *args, **kwargs: gateway),
    )
    monkeypatch.setattr(gateway_perimeter, "_sleep", lambda _: None)

    code = gateway_perimeter.main(
        [
            "--sensor",
            "A:-30:-20",
            "--sensor",
            "B:-30:20",
            "--sensor",
            "C:30:0",
            "--steps",
            "3",
            "--evidence-level",
            "field",
            "--output",
            str(output),
        ]
    )

    assert code == 0
    summary = json.loads(output.read_text(encoding="utf-8"))
    assert summary["evidence_level"] == "field"
    assert summary["active_track_count"] >= 0


def test_gateway_main_returns_two_for_open_and_argument_errors(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    monkeypatch.setenv("RFPERIM_CODE_REVISION", "bench-rev")
    monkeypatch.delenv("RFPERIM_EVENT_LOG", raising=False)

    def fail_open(*args: object, **kwargs: object) -> FakeGateway:
        del args, kwargs
        raise HardwareIOError("port-in-use")

    monkeypatch.setattr(UdpSensorGateway, "open", staticmethod(fail_open))
    assert gateway_perimeter.main([]) == 2
    assert "port-in-use" in capsys.readouterr().err

    assert gateway_perimeter.main(["--sensor", "only-one:0:0"]) == 2
    assert "at least two" in capsys.readouterr().err

    assert gateway_perimeter.main(["--sensor", "bad"]) == 2
    assert "sensor specification" in capsys.readouterr().err

    assert gateway_perimeter.main(["--steps", "0"]) == 2
    assert "steps" in capsys.readouterr().err
    assert gateway_perimeter.main(["--dt", "nan"]) == 2
    assert "dt" in capsys.readouterr().err
    assert gateway_perimeter.main(["--timeout-s", "-1"]) == 2
    assert "timeout-s" in capsys.readouterr().err

    def fail_runtime(*args: object, **kwargs: object) -> object:
        del args, kwargs
        raise RuntimeError("RFPERIM_CODE_REVISION is required")

    monkeypatch.setattr(RuntimeSession, "create", fail_runtime)
    assert gateway_perimeter.main([]) == 2
    assert "RFPERIM_CODE_REVISION" in capsys.readouterr().err


def test_gateway_main_returns_three_on_runtime_io_error_and_closes(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    gateway = FailingGateway()
    monkeypatch.setenv("RFPERIM_CODE_REVISION", "bench-rev")
    monkeypatch.delenv("RFPERIM_EVENT_LOG", raising=False)
    monkeypatch.setattr(
        UdpSensorGateway,
        "open",
        staticmethod(lambda *args, **kwargs: gateway),
    )
    monkeypatch.setattr(gateway_perimeter, "_sleep", lambda _: None)

    assert gateway_perimeter.main(["--steps", "2"]) == 3
    assert gateway.closed is True
    assert "receive-failed" in capsys.readouterr().err


def test_gateway_main_handles_close_error_during_cleanup(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    gateway = FakeGateway()

    def fail_close() -> None:
        raise HardwareIOError("close-failed")

    gateway.close = fail_close  # type: ignore[method-assign]
    monkeypatch.setenv("RFPERIM_CODE_REVISION", "bench-rev")
    monkeypatch.delenv("RFPERIM_EVENT_LOG", raising=False)
    monkeypatch.setattr(
        UdpSensorGateway,
        "open",
        staticmethod(lambda *args, **kwargs: gateway),
    )
    monkeypatch.setattr(gateway_perimeter, "_sleep", lambda _: None)

    assert gateway_perimeter.main(["--steps", "2"]) == 3
    assert "close-failed" in capsys.readouterr().err


def test_gateway_parser_defaults_and_help(capsys: pytest.CaptureFixture[str]) -> None:
    parser = gateway_perimeter._parser()
    args = parser.parse_args([])
    assert args.bind == "127.0.0.1"
    assert args.port == 5055
    assert args.evidence_level == "bench"
    assert args.sensor == []
    with pytest.raises(SystemExit):
        parser.parse_args(["--help"])
    assert "passive perimeter" in capsys.readouterr().out.lower()
