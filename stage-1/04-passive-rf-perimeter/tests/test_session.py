from __future__ import annotations

import json
import subprocess
from pathlib import Path

import pytest
from rf_perimeter.runtime import (
    EvidenceLevel,
    FakeClock,
    RuntimeSession,
    resolve_code_revision,
)
from rf_perimeter.runtime import session as session_module


def test_resolve_code_revision_prefers_explicit_then_environment(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setenv("RFPERIM_CODE_REVISION", "env-revision")

    assert resolve_code_revision("RFPERIM") == "env-revision"
    assert resolve_code_revision("RFPERIM", " explicit-revision ") == "explicit-revision"

    monkeypatch.setenv("RFPERIM_CODE_REVISION", " ")

    def fail(*args: object, **kwargs: object) -> subprocess.CompletedProcess[str]:
        del args, kwargs
        raise FileNotFoundError("git")

    monkeypatch.setattr(subprocess, "run", fail)
    with pytest.raises(RuntimeError):
        resolve_code_revision("RFPERIM")


def test_resolve_code_revision_rejects_missing_source(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.delenv("RFPERIM_CODE_REVISION", raising=False)

    def fail(*args: object, **kwargs: object) -> subprocess.CompletedProcess[str]:
        del args, kwargs
        raise FileNotFoundError("git")

    monkeypatch.setattr(subprocess, "run", fail)

    with pytest.raises(RuntimeError, match="RFPERIM_CODE_REVISION"):
        resolve_code_revision("RFPERIM")
    with pytest.raises(ValueError):
        resolve_code_revision("")


def test_resolve_code_revision_reads_a_clean_git_head(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.delenv("RFPERIM_CODE_REVISION", raising=False)

    def found(*args: object, **kwargs: object) -> subprocess.CompletedProcess[str]:
        del args, kwargs
        return subprocess.CompletedProcess(["git"], 0, "abc1234\n", "")

    monkeypatch.setattr(subprocess, "run", found)
    assert resolve_code_revision("RFPERIM") == "abc1234"

    def empty(*args: object, **kwargs: object) -> subprocess.CompletedProcess[str]:
        del args, kwargs
        return subprocess.CompletedProcess(["git"], 0, "\n", "")

    monkeypatch.setattr(subprocess, "run", empty)
    with pytest.raises(RuntimeError, match="RFPERIM_CODE_REVISION"):
        resolve_code_revision("RFPERIM")


def test_runtime_session_writes_jsonl_and_closes(tmp_path: Path) -> None:
    clock = FakeClock(7.0)
    path = tmp_path / "logs" / "events.jsonl"
    session = RuntimeSession.create(
        "RFPERIM",
        scenario_id="unit-session",
        evidence_level=EvidenceLevel.REPLAY,
        code_revision="abc1234",
        event_path=path,
        clock=clock,
    )

    assert session.config.code_revision == "abc1234"
    assert session.config.evidence_level is EvidenceLevel.REPLAY
    assert session.event_path == path
    session.supervisor.heartbeat()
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
    monkeypatch.setenv("RFPERIM_EVENT_LOG", str(path))
    session = RuntimeSession.create(
        "RFPERIM",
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
        "RFPERIM",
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
    monkeypatch.delenv("RFPERIM_CODE_REVISION", raising=False)

    def fail(*args: object, **kwargs: object) -> subprocess.CompletedProcess[str]:
        del args, kwargs
        raise FileNotFoundError("git")

    monkeypatch.setattr(subprocess, "run", fail)

    with pytest.raises(RuntimeError):
        RuntimeSession.create(
            "RFPERIM",
            scenario_id="no-revision",
            evidence_level=EvidenceLevel.BENCH,
            clock=FakeClock(),
        )


def test_runtime_session_without_sink_keeps_events_in_memory(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.delenv("RFPERIM_EVENT_LOG", raising=False)
    session = RuntimeSession.create(
        "RFPERIM",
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
            "RFPERIM",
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
    monkeypatch.delenv("RFPERIM_EVENT_LOG", raising=False)

    def fail_event_log(*args: object, **kwargs: object) -> None:
        del args, kwargs
        raise RuntimeError("event-log-init")

    monkeypatch.setattr(session_module, "EventLog", fail_event_log)

    with pytest.raises(RuntimeError, match="event-log-init"):
        RuntimeSession.create(
            "RFPERIM",
            scenario_id="no-sink-failure",
            evidence_level=EvidenceLevel.UNIT,
            code_revision="abc1234",
            clock=FakeClock(),
        )


def test_runtime_session_writes_one_json_object_per_line(tmp_path: Path) -> None:
    path = tmp_path / "events.jsonl"
    with RuntimeSession.create(
        "RFPERIM",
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
