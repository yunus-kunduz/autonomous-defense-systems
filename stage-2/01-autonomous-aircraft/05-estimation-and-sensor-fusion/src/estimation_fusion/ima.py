"""ARINC 653 IMA schedule profile loader, validator, and timing prototype.

This module implements a project-profile of ARINC 653 time-partitioning
concepts (major time frame, partition windows, budgets, sampling/queuing ports)
for the P5 reference baseline. It is not an ARINC 653 RTOS configuration and
makes no certification or conformity claim.
"""

from __future__ import annotations

import xml.etree.ElementTree as ET
from collections.abc import Mapping
from dataclasses import dataclass
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[3]
DEFAULT_SCHEDULE_PATH = (
    PROJECT_ROOT / "02-architecture" / "standards" / "arinc653" / "partition_schedule.xml"
)
EPS = 1e-9


@dataclass(frozen=True)
class PartitionSpec:
    name: str
    criticality: str
    entry_point: str
    budget_ms: float
    period_ms: float


@dataclass(frozen=True)
class PartitionWindow:
    partition: str
    offset_ms: float
    duration_ms: float


@dataclass(frozen=True)
class SamplingPort:
    name: str
    source: str
    destinations: tuple[str, ...]
    refresh_period_ms: float
    max_age_ms: float


@dataclass(frozen=True)
class QueuingPort:
    name: str
    source: str
    destination: str
    max_messages: int
    max_message_size_bytes: int


@dataclass(frozen=True)
class Arinc653Schedule:
    profile_name: str
    module_name: str
    major_frame_ms: float
    partitions: tuple[PartitionSpec, ...]
    windows: tuple[PartitionWindow, ...]
    sampling_ports: tuple[SamplingPort, ...]
    queuing_ports: tuple[QueuingPort, ...]


@dataclass(frozen=True)
class PartitionDispatch:
    major_frame_index: int
    partition: str
    window_index: int
    start_ms: float
    duration_ms: float
    execution_ms: float
    deadline_miss: bool


@dataclass(frozen=True)
class ImaSimulationResult:
    duration_ms: float
    major_frames: int
    window_dispatches: int
    deadline_misses: int
    budget_violations: int
    max_overrun_ms: float
    events: tuple[str, ...]
    dispatches: tuple[PartitionDispatch, ...]


def _float_attr(element: ET.Element, name: str) -> float:
    raw = element.attrib.get(name)
    if raw is None:
        raise ValueError(f"Missing attribute {name} on {element.tag}")
    return float(raw)


def _int_attr(element: ET.Element, name: str) -> int:
    raw = element.attrib.get(name)
    if raw is None:
        raise ValueError(f"Missing attribute {name} on {element.tag}")
    return int(raw)


def load_schedule(path: Path | None = None) -> Arinc653Schedule:
    """Load and validate the project ARINC 653 schedule profile XML."""
    source = DEFAULT_SCHEDULE_PATH if path is None else path
    tree = ET.parse(source)
    root = tree.getroot()
    if root.tag != "ARINC653ScheduleProfile":
        raise ValueError(f"Unexpected root element: {root.tag}")
    partitions_el = root.find("Partitions")
    windows_el = root.find("Windows")
    if partitions_el is None or windows_el is None:
        raise ValueError("Schedule XML requires Partitions and Windows elements")
    partitions = tuple(
        PartitionSpec(
            name=item.attrib["name"],
            criticality=item.attrib["criticality"],
            entry_point=item.attrib["entry_point"],
            budget_ms=_float_attr(item, "budget_ms"),
            period_ms=_float_attr(item, "period_ms"),
        )
        for item in partitions_el.findall("Partition")
    )
    windows = tuple(
        PartitionWindow(
            partition=item.attrib["partition"],
            offset_ms=_float_attr(item, "offset_ms"),
            duration_ms=_float_attr(item, "duration_ms"),
        )
        for item in windows_el.findall("Window")
    )
    sampling_el = root.find("SamplingPorts")
    sampling_ports: tuple[SamplingPort, ...] = ()
    if sampling_el is not None:
        sampling_ports = tuple(
            SamplingPort(
                name=item.attrib["name"],
                source=item.attrib["source"],
                destinations=tuple(
                    destination.strip()
                    for destination in item.attrib.get("destinations", "").split(",")
                    if destination.strip()
                ),
                refresh_period_ms=_float_attr(item, "refresh_period_ms"),
                max_age_ms=_float_attr(item, "max_age_ms"),
            )
            for item in sampling_el.findall("SamplingPort")
        )
    queuing_el = root.find("QueuingPorts")
    queuing_ports: tuple[QueuingPort, ...] = ()
    if queuing_el is not None:
        queuing_ports = tuple(
            QueuingPort(
                name=item.attrib["name"],
                source=item.attrib["source"],
                destination=item.attrib["destination"],
                max_messages=_int_attr(item, "max_messages"),
                max_message_size_bytes=_int_attr(item, "max_message_size_bytes"),
            )
            for item in queuing_el.findall("QueuingPort")
        )
    schedule = Arinc653Schedule(
        profile_name=root.attrib["name"],
        module_name=root.attrib["module"],
        major_frame_ms=_float_attr(root, "major_frame_ms"),
        partitions=partitions,
        windows=windows,
        sampling_ports=sampling_ports,
        queuing_ports=queuing_ports,
    )
    validate_schedule(schedule)
    return schedule


def validate_schedule(schedule: Arinc653Schedule) -> None:
    """Validate coverage, budget, periodicity, and port references; raise on error."""
    if schedule.major_frame_ms <= 0.0:
        raise ValueError("major_frame_ms must be positive")
    if not schedule.partitions:
        raise ValueError("At least one partition is required")
    specs: dict[str, PartitionSpec] = {}
    for spec in schedule.partitions:
        if spec.name in specs:
            raise ValueError(f"Duplicate partition: {spec.name}")
        if spec.budget_ms <= 0.0 or spec.budget_ms > schedule.major_frame_ms + EPS:
            raise ValueError(f"Invalid budget for {spec.name}")
        if spec.period_ms <= 0.0:
            raise ValueError(f"Invalid period for {spec.name}")
        ratio = schedule.major_frame_ms / spec.period_ms
        if abs(ratio - round(ratio)) > 1e-6:
            raise ValueError(f"Partition period {spec.name} must divide the major frame")
        specs[spec.name] = spec
    if not schedule.windows:
        raise ValueError("At least one partition window is required")
    ordered = sorted(schedule.windows, key=lambda window: window.offset_ms)
    cursor = 0.0
    per_partition_count: dict[str, int] = {name: 0 for name in specs}
    per_partition_duration: dict[str, float] = {name: 0.0 for name in specs}
    for window in ordered:
        if window.partition not in specs:
            raise ValueError(f"Window references unknown partition: {window.partition}")
        if window.offset_ms < -EPS or window.duration_ms <= 0.0:
            raise ValueError("Window offset/duration is invalid")
        if abs(window.offset_ms - cursor) > 1e-6:
            raise ValueError(f"Window gap/overlap at {window.offset_ms} ms (expected {cursor} ms)")
        if window.offset_ms + window.duration_ms > schedule.major_frame_ms + EPS:
            raise ValueError("Window exceeds the major time frame")
        spec = specs[window.partition]
        if window.duration_ms > spec.budget_ms + EPS:
            raise ValueError(f"Window duration exceeds budget for {window.partition}")
        offset_in_period = window.offset_ms % spec.period_ms
        if offset_in_period + window.duration_ms > spec.period_ms + EPS:
            raise ValueError(f"Window crosses period boundary for {window.partition}")
        per_partition_count[window.partition] += 1
        per_partition_duration[window.partition] += window.duration_ms
        cursor = window.offset_ms + window.duration_ms
    if abs(cursor - schedule.major_frame_ms) > 1e-6:
        raise ValueError(f"Windows cover {cursor} ms, major frame is {schedule.major_frame_ms} ms")
    for name, spec in specs.items():
        expected_releases = round(schedule.major_frame_ms / spec.period_ms)
        if per_partition_count[name] != expected_releases:
            raise ValueError(
                f"Partition {name} has {per_partition_count[name]} windows, "
                f"expected {expected_releases}"
            )
        total = per_partition_duration[name]
        if total > spec.budget_ms + EPS or total <= 0.0:
            raise ValueError(
                f"Partition {name} window total {total} ms exceeds budget {spec.budget_ms} ms"
            )
    for port in schedule.sampling_ports:
        if port.source not in specs:
            raise ValueError(f"Sampling port {port.name} has unknown source")
        if not port.destinations:
            raise ValueError(f"Sampling port {port.name} has no destinations")
        for destination in port.destinations:
            if destination not in specs:
                raise ValueError(f"Sampling port {port.name} has unknown destination")
        if port.refresh_period_ms <= 0.0 or port.max_age_ms < port.refresh_period_ms - EPS:
            raise ValueError(f"Sampling port {port.name} timing is invalid")
    for qport in schedule.queuing_ports:
        if qport.source not in specs or qport.destination not in specs:
            raise ValueError(f"Queuing port {qport.name} references unknown partition")
        if qport.max_messages <= 0 or qport.max_message_size_bytes <= 0:
            raise ValueError(f"Queuing port {qport.name} capacity is invalid")


def simulate_schedule(
    schedule: Arinc653Schedule,
    duration_ms: float = 1000.0,
    execution_ms_by_partition: Mapping[str, float] | None = None,
) -> ImaSimulationResult:
    """Simulate repeated major frames, deadline/budget monitoring, fail-closed events."""
    validate_schedule(schedule)
    if duration_ms <= 0.0:
        raise ValueError("duration_ms must be positive")
    overrides = dict(execution_ms_by_partition or {})
    for name, value in overrides.items():
        if name not in {spec.name for spec in schedule.partitions}:
            raise ValueError(f"Execution override for unknown partition: {name}")
        if value < 0.0:
            raise ValueError(f"Execution time must be non-negative for {name}")
    budget_by_name = {spec.name: spec.budget_ms for spec in schedule.partitions}
    ordered = sorted(schedule.windows, key=lambda window: window.offset_ms)
    dispatches: list[PartitionDispatch] = []
    events: list[str] = []
    major_frames = 0
    frame_index = 0
    while frame_index * schedule.major_frame_ms < duration_ms - EPS:
        frame_start = frame_index * schedule.major_frame_ms
        used_ms: dict[str, float] = {name: 0.0 for name in budget_by_name}
        major_frames += 1
        for window_index, window in enumerate(ordered):
            start_ms = frame_start + window.offset_ms
            if start_ms >= duration_ms - EPS:
                continue
            execution = overrides.get(window.partition, 0.75 * window.duration_ms)
            miss = execution > window.duration_ms + EPS
            dispatches.append(
                PartitionDispatch(
                    major_frame_index=frame_index,
                    partition=window.partition,
                    window_index=window_index,
                    start_ms=start_ms,
                    duration_ms=window.duration_ms,
                    execution_ms=execution,
                    deadline_miss=miss,
                )
            )
            used_ms[window.partition] += execution
            if miss:
                events.append(
                    f"DEADLINE_MISS frame={frame_index} partition={window.partition} "
                    f"start_ms={start_ms:.6g} exec_ms={execution:.6g} "
                    f"window_ms={window.duration_ms:.6g}"
                )
        for name, used in used_ms.items():
            if used > budget_by_name[name] + EPS:
                events.append(
                    f"BUDGET_VIOLATION frame={frame_index} partition={name} "
                    f"used_ms={used:.6g} budget_ms={budget_by_name[name]:.6g}"
                )
        frame_index += 1
    deadline_misses = sum(1 for item in dispatches if item.deadline_miss)
    budget_violations = sum(1 for event in events if event.startswith("BUDGET_VIOLATION"))
    max_overrun = max(
        (item.execution_ms - item.duration_ms for item in dispatches if item.deadline_miss),
        default=0.0,
    )
    return ImaSimulationResult(
        duration_ms=duration_ms,
        major_frames=major_frames,
        window_dispatches=len(dispatches),
        deadline_misses=deadline_misses,
        budget_violations=budget_violations,
        max_overrun_ms=max_overrun,
        events=tuple(events),
        dispatches=tuple(dispatches),
    )


def schedule_as_dict(schedule: Arinc653Schedule) -> dict[str, object]:
    """Serializable schedule summary for evidence reports."""
    return {
        "profile_name": schedule.profile_name,
        "module_name": schedule.module_name,
        "major_frame_ms": schedule.major_frame_ms,
        "partitions": [
            {
                "name": spec.name,
                "criticality": spec.criticality,
                "entry_point": spec.entry_point,
                "budget_ms": spec.budget_ms,
                "period_ms": spec.period_ms,
            }
            for spec in schedule.partitions
        ],
        "window_count": len(schedule.windows),
        "sampling_ports": [port.name for port in schedule.sampling_ports],
        "queuing_ports": [port.name for port in schedule.queuing_ports],
    }
