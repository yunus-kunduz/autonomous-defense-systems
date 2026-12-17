"""Deterministic discrete-time runner for P7 autonomy/failsafe scenarios."""

from __future__ import annotations

from dataclasses import dataclass, field, replace
from typing import TYPE_CHECKING

from .models import AutonomyOutput, TimelineEvent
from .system import MissionAutonomySystem

if TYPE_CHECKING:
    from .scenarios import ScenarioDefinition


@dataclass(frozen=True)
class ScenarioResult:
    """Time-ordered P7 outputs, event trace, and evaluated scenario metrics."""

    definition: ScenarioDefinition
    times: tuple[float, ...]
    outputs: tuple[AutonomyOutput, ...]
    events: tuple[TimelineEvent, ...]
    metrics: dict[str, object] = field(default_factory=dict)

    @property
    def final(self) -> AutonomyOutput:
        if not self.outputs:
            raise ValueError("Scenario produced no outputs")
        return self.outputs[-1]

    def as_summary_dict(self) -> dict[str, object]:
        return {
            "scenario": self.definition.name,
            "description": self.definition.description,
            "kind": self.definition.kind,
            "seed": self.definition.seed,
            "duration_s": self.definition.duration_s,
            "dt_s": self.definition.dt_s,
            "steps": len(self.times),
            "metrics": self.metrics,
        }


def _default_metrics(result: ScenarioResult) -> dict[str, object]:
    final = result.final
    return {
        "steps": len(result.times),
        "all_checks_pass": True,
        "final_phase": final.mission.phase,
        "final_authority_state": final.authority.state,
        "final_failsafe_action": final.failsafe.action,
        "event_count": len(result.events),
    }


def run_scenario(definition: ScenarioDefinition) -> ScenarioResult:
    """Run a deterministic scenario script and evaluate its checks."""

    if definition.duration_s <= 0.0 or definition.dt_s <= 0.0:
        raise ValueError("Scenario duration and dt must be positive")
    system = MissionAutonomySystem(definition.config)
    steps = round(definition.duration_s / definition.dt_s)
    if abs(steps * definition.dt_s - definition.duration_s) > 1e-9:
        raise ValueError("Scenario duration must be an integer multiple of dt")
    times: list[float] = []
    outputs: list[AutonomyOutput] = []
    events: list[TimelineEvent] = []
    for index in range(steps + 1):
        time_s = round(index * definition.dt_s, 9)
        output = system.update(definition.input_at(time_s))
        times.append(time_s)
        outputs.append(output)
        events.extend(output.events)
    base = ScenarioResult(
        definition=definition,
        times=tuple(times),
        outputs=tuple(outputs),
        events=tuple(events),
    )
    metrics = (
        definition.evaluate(base) if definition.evaluate is not None else _default_metrics(base)
    )
    return replace(base, metrics=metrics)
