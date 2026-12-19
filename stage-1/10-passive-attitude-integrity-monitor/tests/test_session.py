from __future__ import annotations

import json
import subprocess
from pathlib import Path
from typing import cast

import pytest
from attitude_integrity.runtime import (
    EvidenceLevel,
    FakeClock,
    RuntimeSession,
    SystemClock,
    resolve_code_revision,
)
from attitude_integrity.runtime import session as session_module


def test_resolve_code_revision_prefers_explicit_then_environment(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setenv("ATTITUDE_CODE_REVISION", "env-revision")

    assert resolve_code_revision("ATTITUDE") == "env-revision"
    assert resolve_code_revision("ATTITUDE", " explicit-revision ") == "explicit-revision"

    monkeypatch.setenv("ATTITUDE_CODE_REVISION", " ")

    def fail(*args: object, **kwargs: object) -> subprocess.CompletedProcess[str]:
        del args, kwargs
        raise FileNotFoundError("git")

    monkeypatch.setattr(subprocess, "run", fail)
    with pytest.raises(RuntimeError):
        resolve_code_revision("ATTITUDE")


def test_resolve_code_revision_rejects_missing_source(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.delenv("ATTITUDE_CODE_REVISION", raising=False)

    def fail(*args: object, **kwargs: object) -> subprocess.CompletedProcess[str]:
        del args, kwargs
        raise FileNotFoundError("git")

    monkeypatch.setattr(subprocess, "run", fail)

    with pytest.raises(RuntimeError, match="ATTITUDE_CODE_REVISION"):
        resolve_code_revision("ATTITUDE")
    with pytest.raises(ValueError, match="prefix must not be empty"):
        resolve_code_revision("")


def test_resolve_code_revision_reads_a_clean_git_head(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.delenv("ATTITUDE_CODE_REVISION", raising=False)

    def found(*args: object, **kwargs: object) -> subprocess.CompletedProcess[str]:
        del args, kwargs
        return subprocess.CompletedProcess(["git"], 0, "abc1234\n", "")

    monkeypatch.setattr(subprocess, "run", found)
    assert resolve_code_revision("ATTITUDE") == "abc1234"

    def empty(*args: object, **kwargs: object) -> subprocess.CompletedProcess[str]:
        del args, kwargs
        return subprocess.CompletedProcess(["git"], 0, "\n", "")

    monkeypatch.setattr(subprocess, "run", empty)
    with pytest.raises(RuntimeError, match="ATTITUDE_CODE_REVISION"):
        resolve_code_revision("ATTITUDE")


def test_resolve_code_revision_invokes_git_with_expected_contract(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.delenv("ATTITUDE_CODE_REVISION", raising=False)
    calls: list[tuple[list[str], dict[str, object]]] = []

    def successful(args: list[str], **kwargs: object) -> subprocess.CompletedProcess[str]:
        calls.append((args, kwargs))
        return subprocess.CompletedProcess(args, 0, "abc1234\n", "")

    monkeypatch.setattr("attitude_integrity.runtime.session.subprocess.run", successful)
    assert resolve_code_revision("ATTITUDE") == "abc1234"
    assert calls == [
        (
            ["git", "rev-parse", "HEAD"],
            {
                "cwd": Path.cwd(),
                "check": False,
                "capture_output": True,
                "text": True,
            },
        )
    ]

    def failed(args: list[str], **kwargs: object) -> subprocess.CompletedProcess[str]:
        del kwargs
        return subprocess.CompletedProcess(args, 128, "", "fatal: not a work tree")

    monkeypatch.setattr("attitude_integrity.runtime.session.subprocess.run", failed)
    with pytest.raises(RuntimeError, match="ATTITUDE_CODE_REVISION"):
        resolve_code_revision("ATTITUDE")


def test_runtime_session_writes_jsonl_and_closes(tmp_path: Path) -> None:
    clock = FakeClock(7.0)
    path = tmp_path / "logs" / "events.jsonl"
    session = RuntimeSession.create(
        "ATTITUDE",
        scenario_id="unit-session",
        evidence_level=EvidenceLevel.REPLAY,
        code_revision="abc1234",
        event_path=path,
        clock=clock,
    )

    assert session.config.code_revision == "abc1234"
    assert session.config.evidence_level is EvidenceLevel.REPLAY
    assert session.config.stale_after_s == 0.5
    assert session.clock is clock
    assert session.event_path == path
    session.supervisor.heartbeat()
    clock.advance(0.5)
    assert session.supervisor.check().value == "OK"
    clock.advance(0.01)
    assert session.supervisor.check().value == "STALE"
    session.events.emit("session-started", component="test", data={"value": 1})
    session.close()
    session.close()

    payload = json.loads(path.read_text(encoding="utf-8").strip())
    assert payload["schema_version"] == "1.0"
    assert payload["scenario_id"] == "unit-session"
    assert payload["code_revision"] == "abc1234"
    assert payload["data"] == {"value": 1}


def test_runtime_session_reads_event_path_from_environment(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    path = tmp_path / "events.jsonl"
    monkeypatch.setenv("ATTITUDE_EVENT_LOG", str(path))
    session = RuntimeSession.create(
        "ATTITUDE",
        scenario_id="env-session",
        evidence_level=EvidenceLevel.UNIT,
        code_revision="deadbee",
        clock=FakeClock(),
    )
    session.events.emit("event", component="test")
    session.close()

    assert path.exists()
    assert json.loads(path.read_text(encoding="utf-8"))["scenario_id"] == "env-session"


def test_runtime_session_context_manager_flushes(tmp_path: Path) -> None:
    path = tmp_path / "context.jsonl"
    with RuntimeSession.create(
        "ATTITUDE",
        scenario_id="context-session",
        evidence_level=EvidenceLevel.UNIT,
        code_revision="cafebabe",
        event_path=path,
        clock=FakeClock(),
    ) as session:
        session.events.emit("inside", component="test")

    payload = json.loads(path.read_text(encoding="utf-8"))
    assert payload["event"] == "inside"


def test_runtime_session_requires_a_code_revision(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv("ATTITUDE_CODE_REVISION", raising=False)

    def fail(*args: object, **kwargs: object) -> subprocess.CompletedProcess[str]:
        del args, kwargs
        raise FileNotFoundError("git")

    monkeypatch.setattr(subprocess, "run", fail)

    with pytest.raises(RuntimeError):
        RuntimeSession.create(
            "ATTITUDE",
            scenario_id="no-revision",
            evidence_level=EvidenceLevel.BENCH,
            clock=FakeClock(),
        )


def test_runtime_session_without_sink_keeps_events_in_memory(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.delenv("ATTITUDE_EVENT_LOG", raising=False)
    session = RuntimeSession.create(
        "ATTITUDE",
        scenario_id="memory-only",
        evidence_level=EvidenceLevel.UNIT,
        code_revision="abc1234",
        clock=FakeClock(),
    )

    assert session.event_path is None
    event = session.events.emit("memory-event", component="test")
    assert event.sequence == 0
    session.close()


def test_runtime_session_closes_the_sink_if_event_log_setup_fails(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    path = tmp_path / "events.jsonl"

    class FakeHandle:
        closed = False

        def close(self) -> None:
            self.closed = True

    handle = FakeHandle()
    monkeypatch.setattr(type(path), "open", lambda *args, **kwargs: handle)

    def fail_event_log(*args: object, **kwargs: object) -> None:
        del args, kwargs
        raise RuntimeError("event-log-init")

    monkeypatch.setattr(session_module, "EventLog", fail_event_log)

    with pytest.raises(RuntimeError, match="event-log-init"):
        RuntimeSession.create(
            "ATTITUDE",
            scenario_id="sink-failure",
            evidence_level=EvidenceLevel.UNIT,
            code_revision="abc1234",
            event_path=path,
            clock=FakeClock(),
        )

    assert handle.closed is True


def test_runtime_session_propagates_event_log_setup_failure_without_a_sink(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.delenv("ATTITUDE_EVENT_LOG", raising=False)

    def fail_event_log(*args: object, **kwargs: object) -> None:
        del args, kwargs
        raise RuntimeError("event-log-init")

    monkeypatch.setattr(session_module, "EventLog", fail_event_log)

    with pytest.raises(RuntimeError, match="event-log-init"):
        RuntimeSession.create(
            "ATTITUDE",
            scenario_id="no-sink-failure",
            evidence_level=EvidenceLevel.UNIT,
            code_revision="abc1234",
            clock=FakeClock(),
        )


def test_runtime_session_writes_one_json_object_per_line(tmp_path: Path) -> None:
    path = tmp_path / "events.jsonl"
    with RuntimeSession.create(
        "ATTITUDE",
        scenario_id="jsonl-lines",
        evidence_level=EvidenceLevel.UNIT,
        code_revision="abc1234",
        event_path=path,
        clock=FakeClock(),
    ) as session:
        session.events.emit("first", component="test")
        session.events.emit("second", component="test")

    lines = path.read_text(encoding="utf-8").splitlines()
    assert [json.loads(line)["event"] for line in lines] == ["first", "second"]
    assert [json.loads(line)["sequence"] for line in lines] == [0, 1]


def test_runtime_session_uses_custom_stale_limit_and_shared_clock() -> None:
    clock = FakeClock(3.0)
    session = RuntimeSession.create(
        "ATTITUDE",
        scenario_id="custom-stale",
        evidence_level=EvidenceLevel.UNIT,
        code_revision="abc1234",
        clock=clock,
        stale_after_s=0.25,
    )
    try:
        assert session.config.stale_after_s == 0.25
        assert session.clock is clock
        assert session.supervisor.heartbeat() is session.supervisor.state
        clock.advance(0.25)
        assert session.supervisor.check().value == "OK"
        clock.advance(0.01)
        assert session.supervisor.check().value == "STALE"
    finally:
        session.close()


def test_runtime_session_without_clock_uses_system_clock() -> None:
    session = RuntimeSession.create(
        "ATTITUDE",
        scenario_id="system-clock-default",
        evidence_level=EvidenceLevel.UNIT,
        code_revision="abc1234",
    )
    try:
        assert isinstance(session.clock, SystemClock)
        assert session.supervisor.heartbeat().value == "OK"
    finally:
        session.close()


def test_runtime_session_creates_nested_parents_and_controls_event_handle(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    path = tmp_path / "deep" / "nested" / "events.jsonl"
    handles: list[object] = []
    open_calls: list[tuple[Path, tuple[object, ...], dict[str, object]]] = []

    class FakeHandle:
        def __init__(self) -> None:
            self.writes: list[str] = []
            self.flush_count = 0
            self.close_count = 0

        def write(self, text: str) -> int:
            self.writes.append(text)
            return len(text)

        def flush(self) -> None:
            self.flush_count += 1

        def close(self) -> None:
            self.close_count += 1

    def fake_open(self: Path, *args: object, **kwargs: object) -> FakeHandle:
        handle = FakeHandle()
        handles.append(handle)
        open_calls.append((self, args, kwargs))
        return handle

    monkeypatch.setattr(Path, "open", fake_open)
    session = RuntimeSession.create(
        "ATTITUDE",
        scenario_id="nested-event-sink",
        evidence_level=EvidenceLevel.UNIT,
        code_revision="abc1234",
        event_path=path,
        clock=FakeClock(1.0),
    )
    first_handle = handles[0]
    assert isinstance(first_handle, FakeHandle)
    assert path.parent.is_dir()
    assert open_calls == [(path, ("a",), {"encoding": "utf-8", "buffering": 1})]
    assert cast(object, session._event_handle) is first_handle
    session.events.emit("nested", component="test")
    assert len(first_handle.writes) == 1
    assert json.loads(first_handle.writes[0])["event"] == "nested"
    session.close()
    assert first_handle.flush_count == 1
    assert first_handle.close_count == 1
    assert session._event_handle is None
    session.close()
    assert first_handle.flush_count == 1
    assert first_handle.close_count == 1

    # Creating another sink at the same path must tolerate an existing parent directory.
    second = RuntimeSession.create(
        "ATTITUDE",
        scenario_id="existing-parent",
        evidence_level=EvidenceLevel.UNIT,
        code_revision="abc1234",
        event_path=path,
        clock=FakeClock(1.0),
    )
    second.close()
