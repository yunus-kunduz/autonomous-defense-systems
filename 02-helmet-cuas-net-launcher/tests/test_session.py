from __future__ import annotations

import json
import subprocess

import pytest
from helmet_cuas.runtime import (
    EvidenceLevel,
    FakeClock,
    RuntimeSession,
    resolve_code_revision,
)


def test_resolve_code_revision_prefers_explicit_then_environment(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setenv("TEST_CODE_REVISION", "env-revision")

    assert resolve_code_revision("TEST") == "env-revision"
    assert resolve_code_revision("TEST", " explicit-revision ") == "explicit-revision"

    monkeypatch.setenv("TEST_CODE_REVISION", " ")

    def fail(*args: object, **kwargs: object) -> subprocess.CompletedProcess[str]:
        del args, kwargs
        raise FileNotFoundError("git")

    monkeypatch.setattr(subprocess, "run", fail)
    with pytest.raises(RuntimeError):
        resolve_code_revision("TEST")


def test_resolve_code_revision_rejects_missing_source(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.delenv("TEST_CODE_REVISION", raising=False)

    def fail(*args: object, **kwargs: object) -> subprocess.CompletedProcess[str]:
        del args, kwargs
        raise FileNotFoundError("git")

    monkeypatch.setattr(subprocess, "run", fail)

    with pytest.raises(RuntimeError, match="TEST_CODE_REVISION"):
        resolve_code_revision("TEST")
    with pytest.raises(ValueError):
        resolve_code_revision("")


def test_runtime_session_writes_jsonl_and_closes(tmp_path) -> None:
    clock = FakeClock(7.0)
    path = tmp_path / "logs" / "events.jsonl"
    session = RuntimeSession.create(
        "TEST",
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
    tmp_path, monkeypatch: pytest.MonkeyPatch
) -> None:
    path = tmp_path / "events.jsonl"
    monkeypatch.setenv("TEST_EVENT_LOG", str(path))
    session = RuntimeSession.create(
        "TEST",
        scenario_id="env-session",
        evidence_level=EvidenceLevel.UNIT,
        code_revision="deadbee",
        clock=FakeClock(),
    )
    session.events.emit("event", component="test")
    session.close()

    assert path.exists()
    assert json.loads(path.read_text(encoding="utf-8"))["scenario_id"] == "env-session"


def test_runtime_session_context_manager_flushes(tmp_path) -> None:
    path = tmp_path / "context.jsonl"
    with RuntimeSession.create(
        "TEST",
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
    monkeypatch.delenv("TEST_CODE_REVISION", raising=False)

    def fail(*args: object, **kwargs: object) -> subprocess.CompletedProcess[str]:
        del args, kwargs
        raise FileNotFoundError("git")

    monkeypatch.setattr(subprocess, "run", fail)

    with pytest.raises(RuntimeError):
        RuntimeSession.create(
            "TEST",
            scenario_id="no-revision",
            evidence_level=EvidenceLevel.BENCH,
            clock=FakeClock(),
        )
