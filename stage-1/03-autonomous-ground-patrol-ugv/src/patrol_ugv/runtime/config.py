"""Runtime configuration and reproducibility metadata."""

from __future__ import annotations

import hashlib
import json
import math
import uuid
from collections.abc import Mapping
from dataclasses import dataclass, field
from enum import Enum
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from .supervisor import SupervisorConfig  # pragma: no cover


_CONFIG_KEYS = frozenset(
    {"run_id", "scenario_id", "evidence_level", "stale_after_s", "code_revision"}
)


class EvidenceLevel(str, Enum):
    """Evidence level attached to a run or event."""

    UNIT = "unit"
    REPLAY = "replay"
    SIM = "sim"
    SITL = "sitl"
    BENCH = "bench"
    FIELD = "field"


@dataclass(frozen=True)
class RuntimeConfig:
    """Small, validated runtime configuration with a stable fingerprint.

    The fingerprint covers the scenario, evidence level, freshness limit, and code revision,
    but not the unique run ID or wall-clock time. Non-unit evidence requires an explicit
    code revision so a result cannot claim reproducibility without it.
    """

    run_id: str = field(default_factory=lambda: uuid.uuid4().hex)
    scenario_id: str = "unspecified"
    evidence_level: EvidenceLevel = EvidenceLevel.UNIT
    stale_after_s: float = 0.5
    code_revision: str = "unknown"

    def __post_init__(self) -> None:
        if not self.run_id.strip():
            raise ValueError("run_id must not be empty")
        if not self.scenario_id.strip():
            raise ValueError("scenario_id must not be empty")
        if not self.code_revision.strip():
            raise ValueError("code_revision must not be empty")
        if not isinstance(self.evidence_level, EvidenceLevel):
            raise TypeError("evidence_level must be an EvidenceLevel")
        if self.evidence_level is not EvidenceLevel.UNIT and self.code_revision == "unknown":
            raise ValueError(
                "code_revision is required for replay, sim, SITL, bench, and field evidence"
            )
        if not math.isfinite(self.stale_after_s) or self.stale_after_s <= 0.0:
            raise ValueError("stale_after_s must be finite and positive")

    def as_dict(self) -> dict[str, object]:
        """Return all runtime metadata, including the unique run ID."""

        return {
            "run_id": self.run_id,
            **self.config_fields(),
        }

    def config_fields(self) -> dict[str, object]:
        """Return the fields that define a reproducible configuration."""

        return {
            "scenario_id": self.scenario_id,
            "evidence_level": self.evidence_level.value,
            "stale_after_s": self.stale_after_s,
            "code_revision": self.code_revision,
        }

    def fingerprint(self) -> str:
        """Return a stable SHA-256 fingerprint of the reproducible configuration.

        ``run_id`` is deliberately excluded: two runs with the same scenario and safety
        limits must share a config hash even though their run IDs differ.
        """

        payload = json.dumps(self.config_fields(), sort_keys=True, separators=(",", ":"))
        return hashlib.sha256(payload.encode("utf-8")).hexdigest()

    def supervisor_config(self) -> SupervisorConfig:
        """Build the matching supervisor configuration from the same safety limit."""

        from .supervisor import SupervisorConfig

        return SupervisorConfig(stale_after_s=self.stale_after_s)

    @classmethod
    def from_mapping(cls, values: Mapping[str, object]) -> RuntimeConfig:
        """Build a configuration from decoded JSON/TOML-like values.

        Unknown keys and wrong types are rejected instead of being silently ignored, so a
        typo in a safety limit cannot produce a different-but-valid configuration.
        """

        unknown = set(values) - _CONFIG_KEYS
        if unknown:
            raise ValueError(f"unknown configuration keys: {sorted(unknown)}")

        def text_field(name: str, default: str) -> str:
            raw = values.get(name, default)
            if not isinstance(raw, str) or not raw.strip():
                raise ValueError(f"{name} must be a non-empty string")
            return raw

        run_id = text_field("run_id", uuid.uuid4().hex)
        scenario_id = text_field("scenario_id", "unspecified")
        code_revision = text_field("code_revision", "unknown")

        raw_evidence = values.get("evidence_level", "unit")
        if not isinstance(raw_evidence, str):
            raise ValueError("evidence_level must be a string")

        raw_stale = values.get("stale_after_s", 0.5)
        if isinstance(raw_stale, bool) or not isinstance(raw_stale, (int, float, str)):
            raise ValueError("stale_after_s must be numeric")
        try:
            stale_after_s = float(raw_stale)
        except ValueError as exc:
            raise ValueError("stale_after_s must be numeric") from exc

        return cls(
            run_id=run_id,
            scenario_id=scenario_id,
            evidence_level=EvidenceLevel(raw_evidence),
            stale_after_s=stale_after_s,
            code_revision=code_revision,
        )
