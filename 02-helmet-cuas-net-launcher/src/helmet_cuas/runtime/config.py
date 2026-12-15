"""Runtime configuration and reproducibility metadata."""

from __future__ import annotations

import hashlib
import json
import math
import uuid
from collections.abc import Mapping
from dataclasses import dataclass, field
from enum import Enum


class EvidenceLevel(str, Enum):
    """Evidence level attached to a run or event."""

    UNIT = "unit"
    REPLAY = "replay"
    SITL = "sitl"
    BENCH = "bench"
    FIELD = "field"


@dataclass(frozen=True)
class RuntimeConfig:
    """Small, validated runtime configuration with a stable fingerprint.

    The fingerprint covers only deterministic fields, not wall-clock time. It is included
    in event logs so a run can be reproduced from the same configuration and git revision.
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

    @classmethod
    def from_mapping(cls, values: Mapping[str, object]) -> RuntimeConfig:
        """Build a configuration from decoded JSON/TOML-like values."""

        raw_stale = values.get("stale_after_s", 0.5)
        if not isinstance(raw_stale, (int, float, str)):
            raise ValueError("stale_after_s must be numeric")
        return cls(
            run_id=str(values.get("run_id", uuid.uuid4().hex)),
            scenario_id=str(values.get("scenario_id", "unspecified")),
            evidence_level=EvidenceLevel(str(values.get("evidence_level", "unit"))),
            stale_after_s=float(raw_stale),
            code_revision=str(values.get("code_revision", "unknown")),
        )
