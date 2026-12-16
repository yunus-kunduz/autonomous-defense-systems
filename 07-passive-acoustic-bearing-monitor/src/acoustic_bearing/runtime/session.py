"""Bootstrap a runtime session for live entry points.

The session keeps the code-revision/evidence gate and optional JSONL sink in one place.
Entry points should create it before opening hardware so a missing revision fails before any
alert can be raised.
"""

from __future__ import annotations

import os
import subprocess
from collections.abc import Callable
from dataclasses import dataclass, field
from pathlib import Path
from types import TracebackType
from typing import TextIO

from .clock import Clock, SystemClock
from .config import EvidenceLevel, RuntimeConfig
from .events import EventLog
from .supervisor import Supervisor


def resolve_code_revision(prefix: str, explicit: str | None = None) -> str:
    """Return an explicit revision, an environment revision, or the current git HEAD."""

    if not prefix.strip():
        raise ValueError("prefix must not be empty")
    candidate = explicit if explicit is not None else os.environ.get(f"{prefix}_CODE_REVISION")
    if candidate is not None and candidate.strip():
        return candidate.strip()

    try:
        result = subprocess.run(
            ["git", "rev-parse", "HEAD"],
            cwd=Path.cwd(),
            check=False,
            capture_output=True,
            text=True,
        )
    except OSError:
        result = None
    if result is not None and result.returncode == 0:
        revision = result.stdout.strip()
        if revision:
            return revision

    raise RuntimeError(
        f"code revision is required: set {prefix}_CODE_REVISION or run from a git checkout"
    )


@dataclass
class RuntimeSession:
    """Runtime services shared by an entry-point loop."""

    config: RuntimeConfig
    clock: Clock
    supervisor: Supervisor
    events: EventLog
    event_path: Path | None = None
    _event_handle: TextIO | None = field(default=None, repr=False)

    @classmethod
    def create(
        cls,
        prefix: str,
        *,
        scenario_id: str,
        evidence_level: EvidenceLevel,
        code_revision: str | None = None,
        event_path: str | Path | None = None,
        clock: Clock | None = None,
        stale_after_s: float = 0.5,
    ) -> RuntimeSession:
        """Create a session, optionally opening a JSONL event sink.

        ``<PREFIX>_CODE_REVISION`` and ``<PREFIX>_EVENT_LOG`` are read when the corresponding
        argument is not supplied. The event sink is opened before hardware initialization and
        is flushed on ``close``.
        """

        revision = resolve_code_revision(prefix, code_revision)
        config = RuntimeConfig(
            scenario_id=scenario_id,
            evidence_level=evidence_level,
            stale_after_s=stale_after_s,
            code_revision=revision,
        )
        actual_clock = clock if clock is not None else SystemClock()

        raw_path = event_path if event_path is not None else os.environ.get(f"{prefix}_EVENT_LOG")
        path = Path(raw_path).expanduser() if raw_path else None
        handle: TextIO | None = None
        sink: Callable[[str], None] | None = None
        if path is not None:
            path.parent.mkdir(parents=True, exist_ok=True)
            event_handle = path.open("a", encoding="utf-8", buffering=1)
            handle = event_handle

            def write_line(line: str) -> None:
                event_handle.write(line + "\n")

            sink = write_line

        try:
            events = EventLog(config, actual_clock, sink)
        except Exception:
            if handle is not None:
                handle.close()
            raise

        return cls(
            config=config,
            clock=actual_clock,
            supervisor=Supervisor(config.supervisor_config(), actual_clock),
            events=events,
            event_path=path,
            _event_handle=handle,
        )

    def close(self) -> None:
        """Flush and close the optional event sink. Safe to call more than once."""

        if self._event_handle is not None:
            self._event_handle.flush()
            self._event_handle.close()
            self._event_handle = None

    def __enter__(self) -> RuntimeSession:
        return self

    def __exit__(
        self,
        exc_type: type[BaseException] | None,
        exc: BaseException | None,
        traceback: TracebackType | None,
    ) -> None:
        del exc_type, exc, traceback
        self.close()
