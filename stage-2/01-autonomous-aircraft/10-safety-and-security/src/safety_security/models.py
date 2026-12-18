"""Shared models and validation rules for the P10 safety/security baseline."""

from __future__ import annotations

from dataclasses import dataclass

FMEA_BANDS: tuple[str, ...] = ("LOW", "MEDIUM", "HIGH", "CRITICAL")
FMEA_VERIFICATION_STATUSES: tuple[str, ...] = (
    "REFERENCE_EVIDENCE",
    "EXTERNAL_VALIDATION_REQUIRED",
)
SAFETY_EVIDENCE_STATUSES: tuple[str, ...] = ("REFERENCE_EVIDENCE", "PROCEDURE_ONLY")
THREAT_BANDS: tuple[str, ...] = ("LOW", "MEDIUM", "HIGH", "CRITICAL")
STRIDE_CATEGORIES: tuple[str, ...] = (
    "Spoofing",
    "Tampering",
    "Repudiation",
    "Information Disclosure",
    "Denial of Service",
    "Elevation of Privilege",
)
REGULATORY_STATUSES: tuple[str, ...] = ("PROJECT_READY", "EXTERNAL_ACTION_REQUIRED")
RELEASE_CHECK_STATUSES: tuple[str, ...] = (
    "PASS",
    "PASS_WITH_LIMITATION",
    "EXTERNAL_ACTION_REQUIRED",
)
GATE_TYPES: tuple[str, ...] = ("AND", "OR")


def _validate_nonempty(value: str, field: str, owner: str) -> None:
    if not value.strip():
        raise ValueError(f"{owner}: {field} must be non-empty")


def _validate_unique_nonempty(values: tuple[str, ...], field: str, owner: str) -> None:
    if not values:
        raise ValueError(f"{owner}: {field} must contain at least one item")
    for value in values:
        _validate_nonempty(value, field, owner)
    if len(set(values)) != len(values):
        raise ValueError(f"{owner}: {field} must not contain duplicates")


def rpn_band(rpn: int) -> str:
    """Return the FMEA RPN band: LOW <= 60, MEDIUM <= 120, HIGH <= 200, else CRITICAL."""

    if rpn < 1:
        raise ValueError("RPN must be positive")
    if rpn <= 60:
        return "LOW"
    if rpn <= 120:
        return "MEDIUM"
    if rpn <= 200:
        return "HIGH"
    return "CRITICAL"


def risk_band(score: int) -> str:
    """Return the 5x5 security risk band: LOW <= 4, MEDIUM <= 9, HIGH <= 14, else CRITICAL."""

    if score < 1 or score > 25:
        raise ValueError("Risk score must be between 1 and 25")
    if score <= 4:
        return "LOW"
    if score <= 9:
        return "MEDIUM"
    if score <= 14:
        return "HIGH"
    return "CRITICAL"


@dataclass(frozen=True)
class FailureMode:
    """A single FMEA failure mode with initial and post-control RPN inputs."""

    id: str
    subsystem: str
    failure_mode: str
    effect: str
    severity: int
    occurrence: int
    detection: int
    residual_occurrence: int
    residual_detection: int
    mitigation: str
    safety_requirements: tuple[str, ...]
    evidence: tuple[str, ...]
    verification_status: str
    residual_note: str

    def __post_init__(self) -> None:
        owner = f"FailureMode {self.id}"
        for field in ("id", "subsystem", "failure_mode", "effect", "mitigation", "residual_note"):
            _validate_nonempty(getattr(self, field), field, owner)
        for field in (
            "severity",
            "occurrence",
            "detection",
            "residual_occurrence",
            "residual_detection",
        ):
            value = getattr(self, field)
            if not 1 <= value <= 10:
                raise ValueError(f"{owner}: {field} must be between 1 and 10")
        if self.residual_occurrence > self.occurrence:
            raise ValueError(f"{owner}: residual occurrence cannot exceed initial occurrence")
        if self.residual_detection > self.detection:
            raise ValueError(f"{owner}: residual detection cannot exceed initial detection")
        if self.verification_status not in FMEA_VERIFICATION_STATUSES:
            raise ValueError(f"{owner}: invalid verification_status")
        _validate_unique_nonempty(self.safety_requirements, "safety_requirements", owner)
        _validate_unique_nonempty(self.evidence, "evidence", owner)

    @property
    def initial_rpn(self) -> int:
        return self.severity * self.occurrence * self.detection

    @property
    def residual_rpn(self) -> int:
        return self.severity * self.residual_occurrence * self.residual_detection

    @property
    def initial_band(self) -> str:
        return rpn_band(self.initial_rpn)

    @property
    def residual_band(self) -> str:
        return rpn_band(self.residual_rpn)

    @property
    def reduction_pct(self) -> float:
        return 100.0 * (self.initial_rpn - self.residual_rpn) / self.initial_rpn

    def as_dict(self) -> dict[str, object]:
        return {
            "id": self.id,
            "subsystem": self.subsystem,
            "failure_mode": self.failure_mode,
            "effect": self.effect,
            "severity": self.severity,
            "occurrence": self.occurrence,
            "detection": self.detection,
            "initial_rpn": self.initial_rpn,
            "initial_band": self.initial_band,
            "residual_occurrence": self.residual_occurrence,
            "residual_detection": self.residual_detection,
            "residual_rpn": self.residual_rpn,
            "residual_band": self.residual_band,
            "reduction_pct": round(self.reduction_pct, 2),
            "mitigation": self.mitigation,
            "safety_requirements": "; ".join(self.safety_requirements),
            "evidence": "; ".join(self.evidence),
            "verification_status": self.verification_status,
            "residual_note": self.residual_note,
        }


@dataclass(frozen=True)
class SafetyRequirementRecord:
    """P10 validation record for one P1 safety requirement."""

    id: str
    summary: str
    parent_sys: tuple[str, ...]
    software_requirements: tuple[str, ...]
    evidence: tuple[str, ...]
    evidence_status: str
    external_validation_note: str

    def __post_init__(self) -> None:
        owner = f"SafetyRequirementRecord {self.id}"
        if not self.id.startswith("SAF-"):
            raise ValueError(f"{owner}: id must start with SAF-")
        _validate_nonempty(self.summary, "summary", owner)
        _validate_unique_nonempty(self.parent_sys, "parent_sys", owner)
        _validate_unique_nonempty(self.software_requirements, "software_requirements", owner)
        _validate_unique_nonempty(self.evidence, "evidence", owner)
        if self.evidence_status not in SAFETY_EVIDENCE_STATUSES:
            raise ValueError(f"{owner}: invalid evidence_status")
        _validate_nonempty(self.external_validation_note, "external_validation_note", owner)

    def as_dict(self, p9_cards: tuple[str, ...] = ()) -> dict[str, object]:
        return {
            "id": self.id,
            "summary": self.summary,
            "parent_sys": "; ".join(self.parent_sys),
            "software_requirements": "; ".join(self.software_requirements),
            "evidence": "; ".join(self.evidence),
            "evidence_status": self.evidence_status,
            "p9_cards": "; ".join(p9_cards),
            "p9_card_count": len(p9_cards),
            "external_validation_note": self.external_validation_note,
        }


@dataclass(frozen=True)
class SafetyGoal:
    """A GSN-style safety-case goal linked to safety requirements and evidence."""

    id: str
    title: str
    claim: str
    strategy: str
    safety_requirements: tuple[str, ...]
    evidence: tuple[str, ...]
    residual_note: str

    def __post_init__(self) -> None:
        owner = f"SafetyGoal {self.id}"
        for field in ("id", "title", "claim", "strategy", "residual_note"):
            _validate_nonempty(getattr(self, field), field, owner)
        _validate_unique_nonempty(self.safety_requirements, "safety_requirements", owner)
        _validate_unique_nonempty(self.evidence, "evidence", owner)


@dataclass(frozen=True)
class Threat:
    """A STRIDE threat with initial and residual 5x5 risk scores."""

    id: str
    stride: str
    asset_interface: str
    description: str
    likelihood_initial: int
    impact_initial: int
    controls: str
    safety_requirements: tuple[str, ...]
    evidence: tuple[str, ...]
    residual_likelihood: int
    residual_impact: int
    external_validation_required: bool
    residual_note: str

    def __post_init__(self) -> None:
        owner = f"Threat {self.id}"
        for field in ("id", "asset_interface", "description", "controls", "residual_note"):
            _validate_nonempty(getattr(self, field), field, owner)
        if self.stride not in STRIDE_CATEGORIES:
            raise ValueError(f"{owner}: invalid STRIDE category")
        for field in (
            "likelihood_initial",
            "impact_initial",
            "residual_likelihood",
            "residual_impact",
        ):
            value = getattr(self, field)
            if not 1 <= value <= 5:
                raise ValueError(f"{owner}: {field} must be between 1 and 5")
        if self.residual_likelihood > self.likelihood_initial:
            raise ValueError(f"{owner}: residual likelihood cannot exceed initial")
        if self.residual_impact > self.impact_initial:
            raise ValueError(f"{owner}: residual impact cannot exceed initial")
        if self.residual_score >= 10 and not self.external_validation_required:
            raise ValueError(
                f"{owner}: high/critical residual risk must require external validation"
            )
        _validate_unique_nonempty(self.safety_requirements, "safety_requirements", owner)
        _validate_unique_nonempty(self.evidence, "evidence", owner)

    @property
    def initial_score(self) -> int:
        return self.likelihood_initial * self.impact_initial

    @property
    def residual_score(self) -> int:
        return self.residual_likelihood * self.residual_impact

    @property
    def initial_band(self) -> str:
        return risk_band(self.initial_score)

    @property
    def residual_band(self) -> str:
        return risk_band(self.residual_score)

    @property
    def status(self) -> str:
        if self.external_validation_required:
            return "EXTERNAL_VALIDATION_REQUIRED"
        return "HOST_REFERENCE_CONTROL"

    @property
    def reduction_pct(self) -> float:
        return 100.0 * (self.initial_score - self.residual_score) / self.initial_score

    def as_dict(self) -> dict[str, object]:
        return {
            "id": self.id,
            "stride": self.stride,
            "asset_interface": self.asset_interface,
            "description": self.description,
            "likelihood_initial": self.likelihood_initial,
            "impact_initial": self.impact_initial,
            "initial_score": self.initial_score,
            "initial_band": self.initial_band,
            "controls": self.controls,
            "safety_requirements": "; ".join(self.safety_requirements),
            "evidence": "; ".join(self.evidence),
            "residual_likelihood": self.residual_likelihood,
            "residual_impact": self.residual_impact,
            "residual_score": self.residual_score,
            "residual_band": self.residual_band,
            "reduction_pct": round(self.reduction_pct, 2),
            "status": self.status,
            "external_validation_required": self.external_validation_required,
            "residual_note": self.residual_note,
        }


@dataclass(frozen=True)
class RegulatoryItem:
    """A regulatory/operational readiness checklist item; never an approval claim."""

    id: str
    area: str
    item: str
    status: str
    owner: str
    evidence_or_action: str
    limitation: str

    def __post_init__(self) -> None:
        owner = f"RegulatoryItem {self.id}"
        for field in ("id", "area", "item", "owner", "evidence_or_action", "limitation"):
            _validate_nonempty(getattr(self, field), field, owner)
        if self.status not in REGULATORY_STATUSES:
            raise ValueError(f"{owner}: invalid status")

    def as_dict(self) -> dict[str, str]:
        return {
            "id": self.id,
            "area": self.area,
            "item": self.item,
            "status": self.status,
            "owner": self.owner,
            "evidence_or_action": self.evidence_or_action,
            "limitation": self.limitation,
        }


@dataclass(frozen=True)
class ReleaseCheckItem:
    """One release-checklist disposition for the reference baseline."""

    id: str
    area: str
    check: str
    status: str
    evidence: str
    limitation: str

    def __post_init__(self) -> None:
        owner = f"ReleaseCheckItem {self.id}"
        for field in ("id", "area", "check", "evidence", "limitation"):
            _validate_nonempty(getattr(self, field), field, owner)
        if self.status not in RELEASE_CHECK_STATUSES:
            raise ValueError(f"{owner}: invalid status")

    def as_dict(self) -> dict[str, str]:
        return {
            "id": self.id,
            "area": self.area,
            "check": self.check,
            "status": self.status,
            "evidence": self.evidence,
            "limitation": self.limitation,
        }


@dataclass(frozen=True)
class BasicEvent:
    """Basic event of a fault tree with an illustrative hourly probability."""

    id: str
    description: str
    probability_per_hour: float
    controls: tuple[str, ...]
    safety_requirements: tuple[str, ...]
    evidence: tuple[str, ...]

    def __post_init__(self) -> None:
        owner = f"BasicEvent {self.id}"
        _validate_nonempty(self.id, "id", owner)
        _validate_nonempty(self.description, "description", owner)
        if not 0.0 < self.probability_per_hour < 1.0:
            raise ValueError(f"{owner}: probability_per_hour must be in (0, 1)")
        _validate_unique_nonempty(self.controls, "controls", owner)
        _validate_unique_nonempty(self.safety_requirements, "safety_requirements", owner)
        _validate_unique_nonempty(self.evidence, "evidence", owner)


@dataclass(frozen=True)
class FaultTreeGate:
    """Boolean AND/OR gate referencing basic events or other gates."""

    id: str
    gate_type: str
    inputs: tuple[str, ...]

    def __post_init__(self) -> None:
        owner = f"FaultTreeGate {self.id}"
        _validate_nonempty(self.id, "id", owner)
        if self.gate_type not in GATE_TYPES:
            raise ValueError(f"{owner}: gate_type must be AND or OR")
        _validate_unique_nonempty(self.inputs, "inputs", owner)
        if self.id in self.inputs:
            raise ValueError(f"{owner}: gate cannot reference itself")


@dataclass(frozen=True)
class FaultTree:
    """A cyclic-free AND/OR fault tree over unique basic events."""

    top_event_id: str
    title: str
    basic_events: tuple[BasicEvent, ...]
    gates: tuple[FaultTreeGate, ...]

    def __post_init__(self) -> None:
        owner = f"FaultTree {self.top_event_id}"
        _validate_nonempty(self.top_event_id, "top_event_id", owner)
        _validate_nonempty(self.title, "title", owner)
        if not self.basic_events:
            raise ValueError(f"{owner}: at least one basic event is required")
        if not self.gates:
            raise ValueError(f"{owner}: at least one gate is required")
        basic_ids = [event.id for event in self.basic_events]
        gate_ids = [gate.id for gate in self.gates]
        if len(set(basic_ids)) != len(basic_ids):
            raise ValueError(f"{owner}: duplicate basic event ids")
        if len(set(gate_ids)) != len(gate_ids):
            raise ValueError(f"{owner}: duplicate gate ids")
        overlap = set(basic_ids) & set(gate_ids)
        if overlap:
            raise ValueError(f"{owner}: ids used by both basic events and gates: {overlap}")
        node_ids = set(basic_ids) | set(gate_ids)
        if self.top_event_id not in gate_ids:
            raise ValueError(f"{owner}: top_event_id must reference a gate")
        for gate in self.gates:
            unknown = [item for item in gate.inputs if item not in node_ids]
            if unknown:
                raise ValueError(f"{owner}: gate {gate.id} references unknown nodes {unknown}")

    @property
    def basic_event_ids(self) -> tuple[str, ...]:
        return tuple(event.id for event in self.basic_events)

    @property
    def basic_event_map(self) -> dict[str, BasicEvent]:
        return {event.id: event for event in self.basic_events}

    @property
    def gate_map(self) -> dict[str, FaultTreeGate]:
        return {gate.id: gate for gate in self.gates}
