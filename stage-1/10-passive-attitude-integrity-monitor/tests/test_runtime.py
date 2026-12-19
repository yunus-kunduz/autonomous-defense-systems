from __future__ import annotations

import json
import math
import time

import pytest
from attitude_integrity.runtime import (
    EventLevel,
    EventLog,
    EvidenceLevel,
    FakeClock,
    RuntimeConfig,
    Supervisor,
    SupervisorConfig,
    SupervisorError,
    SupervisorState,
    SystemClock,
)


def test_fake_clock_is_deterministic_and_validates_input() -> None:
    clock = FakeClock(10.0)

    assert clock.monotonic() == 10.0
    assert clock.advance(0.5) == 10.5
    assert clock.monotonic() == 10.5
    assert clock.rewind(0.5) == 10.0
    assert clock.set(20.0) == 20.0
    assert clock.monotonic() == 20.0

    with pytest.raises(ValueError):
        clock.advance(-1.0)
    with pytest.raises(ValueError):
        clock.advance(math.nan)
    with pytest.raises(ValueError):
        clock.rewind(-1.0)
    with pytest.raises(ValueError):
        clock.rewind(math.inf)
    with pytest.raises(ValueError):
        clock.set(math.nan)
    with pytest.raises(ValueError):
        FakeClock(math.inf)


def test_system_clock_reads_monotonic_time(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(time, "monotonic", lambda: 42.5)

    assert SystemClock().monotonic() == 42.5


def test_runtime_config_fingerprint_is_stable() -> None:
    config = RuntimeConfig(
        run_id="run-1",
        scenario_id="approach",
        evidence_level=EvidenceLevel.SITL,
        stale_after_s=0.4,
        code_revision="abc1234",
    )

    assert config.as_dict()["evidence_level"] == "sitl"
    assert config.fingerprint() == config.fingerprint()
    assert len(config.fingerprint()) == 64
    assert config.supervisor_config().stale_after_s == 0.4

    with pytest.raises(ValueError):
        RuntimeConfig(run_id="", scenario_id="approach")
    with pytest.raises(ValueError):
        RuntimeConfig(run_id="run", scenario_id=" ")
    with pytest.raises(ValueError):
        RuntimeConfig(run_id="run", scenario_id="approach", code_revision="")
    with pytest.raises(ValueError):
        RuntimeConfig(run_id="run", scenario_id="approach", stale_after_s=0.0)
    with pytest.raises(TypeError):
        RuntimeConfig(
            run_id="run",
            scenario_id="approach",
            evidence_level="sitl",  # type: ignore[arg-type]
        )
    with pytest.raises(ValueError):
        RuntimeConfig(
            run_id="run",
            scenario_id="approach",
            evidence_level=EvidenceLevel.SITL,
        )


def test_config_fingerprint_ignores_run_id_but_tracks_scenario() -> None:
    first = RuntimeConfig(
        run_id="run-a",
        scenario_id="approach",
        evidence_level=EvidenceLevel.SITL,
        stale_after_s=0.4,
        code_revision="abc1234",
    )
    second = RuntimeConfig(
        run_id="run-b",
        scenario_id="approach",
        evidence_level=EvidenceLevel.SITL,
        stale_after_s=0.4,
        code_revision="abc1234",
    )
    other = RuntimeConfig(
        run_id="run-c",
        scenario_id="telemetry-loss",
        evidence_level=EvidenceLevel.SITL,
        stale_after_s=0.4,
        code_revision="abc1234",
    )

    assert first.fingerprint() == second.fingerprint()
    assert first.fingerprint() != other.fingerprint()
    assert first.as_dict()["run_id"] == "run-a"
    assert "run_id" not in first.config_fields()


def test_runtime_config_from_mapping() -> None:
    config = RuntimeConfig.from_mapping(
        {
            "run_id": "run-2",
            "scenario_id": "telemetry-loss",
            "evidence_level": "bench",
            "stale_after_s": "0.25",
            "code_revision": "deadbee",
        }
    )

    assert config.run_id == "run-2"
    assert config.evidence_level is EvidenceLevel.BENCH
    assert config.stale_after_s == 0.25
    assert config.code_revision == "deadbee"

    with pytest.raises(ValueError):
        RuntimeConfig.from_mapping({"evidence_level": "made-up"})
    with pytest.raises(ValueError):
        RuntimeConfig.from_mapping({"evidence_level": "bench", "code_revision": "unknown"})
    with pytest.raises(ValueError):
        RuntimeConfig.from_mapping({"run_id": None})
    with pytest.raises(ValueError):
        RuntimeConfig.from_mapping({"scenario_id": "  "})
    with pytest.raises(ValueError):
        RuntimeConfig.from_mapping({"stale_after_s": True})
    with pytest.raises(ValueError):
        RuntimeConfig.from_mapping({"stale_after_s": "not-a-number"})
    with pytest.raises(ValueError):
        RuntimeConfig.from_mapping({"evidence_level": 7})
    with pytest.raises(ValueError):
        RuntimeConfig.from_mapping({"stale_after": 99.0})


def test_event_log_emits_versioned_jsonl() -> None:
    clock = FakeClock(5.0)
    config = RuntimeConfig(
        run_id="run-3",
        scenario_id="unit",
        evidence_level=EvidenceLevel.UNIT,
        stale_after_s=0.5,
        code_revision="abc1234",
    )
    lines: list[str] = []
    log = EventLog(config, clock, sink=lines.append)

    first = log.emit("heartbeat", component="test", data={"source": "unit"})
    clock.advance(1.0)
    second = log.emit(
        "payload-safe",
        component="payload",
        level=EventLevel.WARNING,
        data={"reason": "target-lost"},
    )

    assert first.sequence == 0
    assert second.sequence == 1
    assert second.timestamp_s == 6.0
    assert len(log.events) == 2
    assert len(lines) == 2

    payload = json.loads(lines[0])
    assert payload["schema_version"] == "1.0"
    assert payload["run_id"] == "run-3"
    assert payload["config_hash"] == config.fingerprint()
    assert payload["code_revision"] == "abc1234"
    assert payload["level"] == "info"
    assert payload["data"] == {"source": "unit"}

    with pytest.raises(ValueError):
        log.emit("", component="test")
    with pytest.raises(ValueError):
        log.emit("event", component="")


def test_event_sink_failure_is_not_swallowed() -> None:
    config = RuntimeConfig(run_id="run-4", scenario_id="sink-failure")
    clock = FakeClock(0.0)

    def fail_sink(_: str) -> None:
        raise RuntimeError("disk-full")

    log = EventLog(config, clock, sink=fail_sink)

    with pytest.raises(RuntimeError, match="disk-full"):
        log.emit("heartbeat", component="test")

    assert log.events == ()


def test_event_log_rejects_non_finite_values() -> None:
    class NanClock:
        def monotonic(self) -> float:
            return math.nan

    config = RuntimeConfig(run_id="run-5", scenario_id="bad-event")
    nan_clock_log = EventLog(config, NanClock())

    with pytest.raises(ValueError, match="timestamp_s must be finite"):
        nan_clock_log.emit("heartbeat", component="test")

    log = EventLog(config, FakeClock(0.0))
    with pytest.raises(ValueError, match="data.value must be finite"):
        log.emit("heartbeat", component="test", data={"value": math.inf})
    with pytest.raises(ValueError, match="data.items\\[0\\] must be finite"):
        log.emit("heartbeat", component="test", data={"items": [math.nan]})
    with pytest.raises(ValueError, match="keys must be non-empty strings"):
        log.emit("heartbeat", component="test", data={1: "value"})  # type: ignore[dict-item]
    with pytest.raises(ValueError, match="keys must be non-empty strings"):
        log.emit("heartbeat", component="test", data={"": "value"})

    assert log.events == ()

    event = log.emit("heartbeat", component="test", data={"items": []})
    assert event.data == {"items": []}


def test_supervisor_config_rejects_invalid_limits() -> None:
    with pytest.raises(ValueError):
        SupervisorConfig(stale_after_s=0.0)
    with pytest.raises(ValueError):
        SupervisorConfig(stale_after_s=math.inf)


def test_supervisor_fails_safe_until_heartbeat_and_then_goes_stale() -> None:
    clock = FakeClock(0.0)
    supervisor = Supervisor(SupervisorConfig(stale_after_s=0.5), clock)

    assert supervisor.state is SupervisorState.STALE
    assert supervisor.last_heartbeat_s is None
    assert supervisor.reason == "not-started"
    assert supervisor.is_ok() is False
    with pytest.raises(SupervisorError, match="no-heartbeat"):
        supervisor.require_ok()
    assert supervisor.reason == "no-heartbeat"

    assert supervisor.heartbeat() is SupervisorState.OK
    assert supervisor.last_heartbeat_s == 0.0
    assert supervisor.reason is None
    assert supervisor.is_ok() is True
    supervisor.require_ok()

    clock.advance(0.5)
    assert supervisor.check() is SupervisorState.OK
    assert supervisor.reason is None

    clock.advance(0.01)
    assert supervisor.check() is SupervisorState.STALE
    assert supervisor.reason == "heartbeat-stale"
    with pytest.raises(SupervisorError, match="heartbeat-stale"):
        supervisor.require_ok()


def test_supervisor_fault_is_sticky_and_reset_returns_to_stale() -> None:
    clock = FakeClock(1.0)
    supervisor = Supervisor(SupervisorConfig(stale_after_s=0.5), clock)
    supervisor.heartbeat()

    assert supervisor.fault("servo-disconnected") is SupervisorState.FAULT
    assert supervisor.heartbeat() is SupervisorState.FAULT
    assert supervisor.check() is SupervisorState.FAULT
    assert supervisor.is_ok() is False
    assert supervisor.reason == "servo-disconnected"
    with pytest.raises(SupervisorError):
        supervisor.require_ok()

    assert supervisor.fault("") is SupervisorState.FAULT
    assert supervisor.reason == "unspecified-fault"

    assert supervisor.reset() is SupervisorState.STALE
    assert supervisor.reason == "reset"
    assert supervisor.heartbeat() is SupervisorState.OK
    assert supervisor.reason is None


def test_supervisor_detects_clock_rollback_and_invalid_clock() -> None:
    clock = FakeClock(10.0)
    supervisor = Supervisor(SupervisorConfig(stale_after_s=0.5), clock)
    supervisor.heartbeat(10.0)

    clock.rewind(1.0)
    assert supervisor.check() is SupervisorState.FAULT
    assert supervisor.reason == "clock-went-backwards"

    heartbeat_rollback = Supervisor(SupervisorConfig(stale_after_s=0.5), FakeClock(10.0))
    heartbeat_rollback.heartbeat(10.0)
    assert heartbeat_rollback.heartbeat(10.0) is SupervisorState.OK
    assert heartbeat_rollback.heartbeat(9.0) is SupervisorState.FAULT
    assert heartbeat_rollback.reason == "clock-went-backwards"

    broken = Supervisor(SupervisorConfig(stale_after_s=0.5), FakeClock(10.0))
    assert broken.heartbeat(math.nan) is SupervisorState.FAULT
    assert broken.reason == "clock is not finite"

    check_broken = Supervisor(SupervisorConfig(stale_after_s=0.5), FakeClock(10.0))
    check_broken.heartbeat(10.0)
    assert check_broken.check(math.nan) is SupervisorState.FAULT
    assert check_broken.reason == "clock is not finite"


def test_supervisor_explicit_time_overrides_clock_for_is_ok_and_require_ok() -> None:
    clock = FakeClock(10.0)
    supervisor = Supervisor(SupervisorConfig(stale_after_s=0.5), clock)
    supervisor.heartbeat(10.0)

    clock.set(20.0)
    assert supervisor.is_ok(10.0) is True
    assert supervisor.is_ok() is False
    supervisor.require_ok(10.0)
    with pytest.raises(SupervisorError, match="heartbeat-stale"):
        supervisor.require_ok()

    clock.set(10.0)
    assert supervisor.is_ok(20.0) is False
    with pytest.raises(SupervisorError, match="heartbeat-stale"):
        supervisor.require_ok(20.0)
