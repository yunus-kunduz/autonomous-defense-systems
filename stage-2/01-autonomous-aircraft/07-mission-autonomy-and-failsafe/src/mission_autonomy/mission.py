"""Mission phase, civil task priority, sensor allocation, and fleet-sharing manager."""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import replace

from .models import (
    CIVIL_TASK_KINDS,
    FLEET_STATUSES,
    PHASES,
    FleetReport,
    MissionStatus,
    SensorResource,
    TaskItem,
    TimelineEvent,
)


class MissionManager:
    """Track mission phase, civil task priority, sensor allocation, and fleet sharing."""

    def __init__(
        self,
        tasks: Sequence[TaskItem] = (),
        resources: Sequence[SensorResource] = (),
        *,
        default_sensor_kind: str = "CAMERA",
    ) -> None:
        self.tasks: list[TaskItem] = list(tasks)
        self.resources: list[SensorResource] = list(resources)
        self.default_sensor_kind = default_sensor_kind
        self._phase = "PREFLIGHT"
        self._active_task_id = ""
        self._priority_ids: tuple[str, ...] = ()
        self._allocation: tuple[tuple[str, str], ...] = ()
        self._fleet_sharing_status = "UNAVAILABLE"
        self._standalone = True
        self._events: list[TimelineEvent] = []
        for task in self.tasks:
            if not task.task_id:
                raise ValueError("Task ID must be non-empty")
        ids = [task.task_id for task in self.tasks]
        if len(ids) != len(set(ids)):
            raise ValueError("Task IDs must be unique")
        resource_ids = [resource.resource_id for resource in self.resources]
        if len(resource_ids) != len(set(resource_ids)):
            raise ValueError("Resource IDs must be unique")

    @property
    def phase(self) -> str:
        return self._phase

    @property
    def active_task_id(self) -> str:
        return self._active_task_id

    def drain_events(self) -> tuple[TimelineEvent, ...]:
        events = tuple(self._events)
        self._events.clear()
        return events

    def _record(self, time_s: float, kind: str, detail: str) -> None:
        self._events.append(TimelineEvent(time_s=time_s, kind=kind, detail=detail))

    def _phase_for_failsafe(self, current: str, action: str) -> tuple[str, bool]:
        """Map safety action to mission phase; return (phase, task_suspended)."""

        mapping = {
            "HOLD": "HOLD",
            "RTB": "RTB",
            "DIVERT": "DIVERT",
            "GO_AROUND": "GO_AROUND",
            "LAND_PREAPPROVED": "LANDING",
            "EMERGENCY_LAND": "EMERGENCY_LAND",
            "TERMINATE": "TERMINATED",
        }
        if action in mapping:
            return mapping[action], True
        if action in {"CONTAINMENT", "DAA_AVOID"}:
            return current, True
        return current, False

    def _select_tasks(self, phase: str, task_suspended: bool) -> list[TaskItem]:
        if task_suspended:
            return []
        candidates = [
            task
            for task in self.tasks
            if task.enabled and task.phase == phase and task.kind in CIVIL_TASK_KINDS
        ]
        return sorted(candidates, key=lambda task: (task.priority, task.task_id))

    def _allocate(self, active_task: TaskItem | None) -> tuple[tuple[tuple[str, str], ...], bool]:
        if active_task is None:
            allocation = tuple((resource.resource_id, "UNALLOCATED") for resource in self.resources)
            return allocation, True
        needs = set(active_task.required_sensors or (self.default_sensor_kind,))
        allocation_map: dict[str, str] = {}
        allocated_kinds: set[str] = set()
        for resource in self.resources:
            if (
                resource.health == "OK"
                and resource.kind in needs
                and resource.kind not in allocated_kinds
            ):
                allocation_map[resource.resource_id] = active_task.task_id
                allocated_kinds.add(resource.kind)
            else:
                allocation_map[resource.resource_id] = "UNALLOCATED"
        valid = needs.issubset(allocated_kinds)
        if not valid:
            # ICD fallback: default allocation on invalid resource state, with warning.
            for resource in self.resources:
                if (
                    resource.health == "OK"
                    and resource.kind == self.default_sensor_kind
                    and allocation_map.get(resource.resource_id) == "UNALLOCATED"
                ):
                    allocation_map[resource.resource_id] = active_task.task_id
                    break
        allocation = tuple(
            (resource.resource_id, allocation_map[resource.resource_id])
            for resource in self.resources
        )
        return allocation, valid

    def _evaluate_fleet(
        self, report: FleetReport | None, time_s: float
    ) -> tuple[str, bool, tuple[str, ...], tuple[str, ...]]:
        flags: list[str] = []
        if report is None or not report.source_valid:
            flags.append("FLEET_STANDALONE")
            return "UNAVAILABLE", True, (), tuple(flags)
        valid_peers = []
        degraded = False
        for peer in report.peers:
            if peer.mission_kind not in CIVIL_TASK_KINDS:
                flags.append(f"SHARING_KIND_REJECTED:{peer.peer_id}")
                degraded = True
                continue
            if peer.link_valid and peer.task_status in {"NOMINAL", "DEGRADED"}:
                valid_peers.append(peer)
                if peer.task_status == "DEGRADED":
                    degraded = True
            else:
                degraded = True
        if not valid_peers:
            flags.append("FLEET_STANDALONE")
            return "UNAVAILABLE", True, (), tuple(dict.fromkeys(flags))
        status = "DEGRADED" if degraded else "NOMINAL"
        if status == "DEGRADED":
            flags.append("FLEET_SHARING_DEGRADED")
        return (
            status,
            False,
            tuple(peer.peer_id for peer in valid_peers),
            tuple(dict.fromkeys(flags)),
        )

    def update(
        self,
        time_s: float,
        *,
        requested_phase: str,
        failsafe_active: bool,
        failsafe_action: str,
        health_ok: bool = True,
        fleet_report: FleetReport | None = None,
    ) -> MissionStatus:
        """Update mission phase, active civil task, allocation, and civil fleet status."""

        flags: list[str] = []
        requested = requested_phase.strip().upper()
        if requested not in PHASES:
            flags.append("PHASE_INVALID")
            requested = "HOLD"
        phase = requested
        task_suspended = False
        if failsafe_active:
            phase, task_suspended = self._phase_for_failsafe(requested, failsafe_action)
            flags.append("SAFETY_OVERRIDE")
            if failsafe_action in {"CONTAINMENT", "DAA_AVOID"}:
                flags.append("MISSION_SUSPENDED_FOR_SAFETY")
        if not health_ok:
            flags.append("HEALTH_DEGRADED")
        ordered = self._select_tasks(phase, task_suspended)
        active_task = ordered[0] if ordered else None
        active_id = "" if active_task is None else active_task.task_id
        priority_ids = tuple(task.task_id for task in ordered)
        if not task_suspended and active_task is None:
            flags.append("NO_TASK_FOR_PHASE")
        allocation, allocation_valid = self._allocate(active_task)
        if active_task is not None and not allocation_valid:
            flags.append("RESOURCE_ALLOCATION_DEGRADED")
        fleet_status, standalone, peer_ids, fleet_flags = self._evaluate_fleet(fleet_report, time_s)
        if fleet_status not in FLEET_STATUSES:
            fleet_status = "UNAVAILABLE"
            standalone = True
        flags.extend(fleet_flags)

        if phase != self._phase:
            self._record(time_s, "PHASE_CHANGE", f"{self._phase}->{phase}")
            self._phase = phase
        if active_id != self._active_task_id:
            self._record(
                time_s,
                "ACTIVE_TASK_CHANGE",
                f"{self._active_task_id or 'NONE'}->{active_id or 'NONE'}",
            )
            self._active_task_id = active_id
        if priority_ids != self._priority_ids:
            self._record(
                time_s,
                "PRIORITY_LIST",
                ",".join(priority_ids) if priority_ids else "EMPTY",
            )
            self._priority_ids = priority_ids
        if allocation != self._allocation:
            self._record(
                time_s,
                "SENSOR_ALLOCATION",
                ";".join(f"{resource}:{task}" for resource, task in allocation),
            )
            self._allocation = allocation
        if fleet_status != self._fleet_sharing_status:
            self._record(time_s, "FLEET_STATUS", fleet_status)
            self._fleet_sharing_status = fleet_status
        if standalone != self._standalone:
            self._record(
                time_s,
                "FLEET_STANDALONE",
                "true" if standalone else "false",
            )
            self._standalone = standalone
        for flag in flags:
            if flag.startswith("SHARING_KIND_REJECTED:"):
                self._record(time_s, "TASK_KIND_REJECTED", flag)

        return MissionStatus(
            phase=phase,
            active_task_id=active_id,
            task_priority_list=priority_ids,
            sensor_allocation=allocation,
            allocation_valid=allocation_valid,
            fleet_sharing_status=fleet_status,
            standalone=standalone,
            fleet_peer_ids=peer_ids,
            flags=tuple(dict.fromkeys(flags)),
            valid=phase in PHASES,
        )

    def rotate_tasks(self, time_s: float, phase: str | None = None) -> None:
        """Rotate active-phase tasks after an approved task change and re-rank priorities."""

        target_phase = phase if phase is not None else self._phase
        phase_tasks = [
            task
            for task in self.tasks
            if task.enabled and task.phase == target_phase and task.kind in CIVIL_TASK_KINDS
        ]
        ordered = sorted(phase_tasks, key=lambda task: (task.priority, task.task_id))
        if len(ordered) < 2:
            self._record(time_s, "TASK_CHANGE_NOOP", target_phase)
            return
        rotated = ordered[1:] + ordered[:1]
        new_priorities = {task.task_id: index + 1 for index, task in enumerate(rotated)}
        self.tasks = [
            replace(task, priority=new_priorities[task.task_id])
            if task.task_id in new_priorities
            else task
            for task in self.tasks
        ]
        self._record(time_s, "TASK_CHANGE_EXECUTED", f"rotated:{ordered[0].task_id}")
        self._priority_ids = ()
