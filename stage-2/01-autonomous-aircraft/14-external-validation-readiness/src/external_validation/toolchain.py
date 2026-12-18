"""Target toolchain, qualified-coverage and full-SIL readiness plan."""

from __future__ import annotations

from collections import Counter
from collections.abc import Sequence
from dataclasses import asdict, dataclass

TOOLCHAIN_STATUS = "PLANNED_EXTERNAL_NOT_EXECUTED"


@dataclass(frozen=True)
class ToolchainItem:
    """One target-toolchain or verification-capability external action."""

    item_id: str
    area: str
    current_state: str
    target_requirement: str
    acceptance_evidence: str
    dependencies: str
    linked_objectives: str
    linked_risks: str
    status: str
    execution_claim: bool

    def to_row(self) -> dict[str, object]:
        """Return a deterministic CSV/JSON-friendly row."""

        return asdict(self)


TOOLCHAIN_ITEMS: tuple[ToolchainItem, ...] = (
    ToolchainItem(
        item_id="TC-01",
        area="Target compiler/BSP and tool qualification",
        current_state=(
            "Host GCC 13.3.0 reference build only; no target cross-compiler, BSP, linker "
            "script, target ABI or compiler-qualification package."
        ),
        target_requirement=(
            "Select and qualify the target cross-compiler/BSP/linker for the FCC hardware; "
            "record compiler/linker versions, options, target ABI and tool-qualification "
            "evidence (or a documented waiver) under DO-178C-aligned planning."
        ),
        acceptance_evidence=(
            "Target build reproducibility record, compiler/linker qualification or waiver, "
            "target ABI/endianness/alignment report and signed configuration index."
        ),
        dependencies="FCC hardware/BSP, target toolchain licence, tool-qualification plan.",
        linked_objectives="DO178C-COV-02; DO178C-CFG-04",
        linked_risks="RISK-021; RISK-024",
        status=TOOLCHAIN_STATUS,
        execution_claim=False,
    ),
    ToolchainItem(
        item_id="TC-02",
        area="Target RTOS/IMA and ARINC 653 partition schedule",
        current_state=(
            "ARINC 653 project-profile XML and host C scheduler mirror the 100 ms major frame, "
            "6 partitions and 30 windows; no certified RTOS/IMA target execution."
        ),
        target_requirement=(
            "Map the project-profile schedule to the selected certified ARINC 653 RTOS/IMA, "
            "verify partition windows/budgets, sampling/queuing ports, deadline and budget "
            "monitoring on target, and record configuration/version/hash."
        ),
        acceptance_evidence=(
            "Target schedule trace, partition/window timing report, deadline/budget monitor "
            "results, RTOS/IMA configuration hash and target acceptance record."
        ),
        dependencies="Certified RTOS/IMA, target board, schedule XML, TC-01.",
        linked_objectives="DO178C-VER-12; DO178C-CFG-04",
        linked_risks="RISK-010; RISK-021; RISK-024",
        status=TOOLCHAIN_STATUS,
        execution_claim=False,
    ),
    ToolchainItem(
        item_id="TC-03",
        area="Target structural coverage and MC/DC",
        current_state=(
            "Host gcov reference coverage is 97.60% lines / 91.16% branches taken; it is not "
            "DO-178C-qualified coverage, not MC/DC and not target coverage."
        ),
        target_requirement=(
            "Execute target statement/branch coverage and the DAL-appropriate MC/DC objective "
            "with a qualified coverage tool, document exclusions/deactivated code and retain "
            "source-to-object-to-test traceability."
        ),
        acceptance_evidence=(
            "Qualified coverage tool report, target statement/branch/MC/DC results, exclusion "
            "and deactivation records, traceability matrix and independent review record."
        ),
        dependencies="Target toolchain, qualified coverage tool, DAL/IDAL assignment, TC-01/TC-02.",
        linked_objectives="DO178C-COV-02",
        linked_risks="RISK-021; RISK-024; RISK-026",
        status=TOOLCHAIN_STATUS,
        execution_claim=False,
    ),
    ToolchainItem(
        item_id="TC-04",
        area="Target timing, memory, stack, ABI and hardware watchdog",
        current_state=(
            "Host scheduler/watchdog tests and a simulated HAL exist; no target WCET, memory, "
            "stack, ABI or hardware-watchdog evidence."
        ),
        target_requirement=(
            "Measure worst-case execution time, stack high-water marks, memory footprint, "
            "interrupt latency, target ABI compliance and hardware-watchdog timeout/recovery "
            "under representative load."
        ),
        acceptance_evidence=(
            "WCET/stack/memory/ABI reports, interrupt-latency measurements, hardware-watchdog "
            "timeout/recovery traces and target timing acceptance record."
        ),
        dependencies="Target hardware, BSP, TC-01/TC-02, HIL bench.",
        linked_objectives="DO178C-VER-12; DO178C-CFG-04",
        linked_risks="RISK-010; RISK-024",
        status=TOOLCHAIN_STATUS,
        execution_claim=False,
    ),
    ToolchainItem(
        item_id="TC-05",
        area="Full P3-P7-to-C closed-loop SIL",
        current_state=(
            "P11 provides host component SIL feasibility only (P3 trim and sampled P6 commands "
            "into P8 fcc_system_step; 7 scenarios/137 frames, zero mismatch)."
        ),
        target_requirement=(
            "Integrate the P3 plant, P4 sensors/health, P5 estimation, P6 GNC/FMS, P7 autonomy/"
            "failsafe and P8 FCC C code in a deterministic host/target SIL loop with fault, "
            "wind, GNSS-loss, DAA, transition, landing and release-gate scenarios."
        ),
        acceptance_evidence=(
            "Full-loop SIL scenario catalogue, per-step traceability, C/Python comparison, "
            "fault-injection results, regression report and provenance/source digests."
        ),
        dependencies="P8 target/host C integration, P3-P7 models, TC-01/TC-04, HIL bench.",
        linked_objectives="DO178C-VER-15; DO178C-VER-18",
        linked_risks="RISK-022; RISK-024; RISK-025",
        status=TOOLCHAIN_STATUS,
        execution_claim=False,
    ),
    ToolchainItem(
        item_id="TC-06",
        area="Native MATLAB/Simulink and ROS 2 runtime",
        current_state=(
            "MATLAB-compatible .m scripts run in GNU Octave 8.4.0; ROS 2 .msg/bridge skeletons "
            "are tested without a ROS 2 runtime; native MATLAB/Simulink and ROS 2/colcon are absent."
        ),
        target_requirement=(
            "Execute the model-based and ROS 2 artefacts in their native toolchains, record "
            "tool/licence versions, model/build hashes and results, and resolve or waive "
            "model-based verification gaps."
        ),
        acceptance_evidence=(
            "Native MATLAB/Simulink execution report, ROS 2 build/launch/test logs, versioned "
            "model/message hashes and gap/waiver record."
        ),
        dependencies="MATLAB/Simulink licence, ROS 2/colcon environment, model and message baselines.",
        linked_objectives="DO178C-VER-08; DO178C-VER-11",
        linked_risks="RISK-009; RISK-021; RISK-023",
        status=TOOLCHAIN_STATUS,
        execution_claim=False,
    ),
    ToolchainItem(
        item_id="TC-07",
        area="DO-178C lifecycle, DAL/IDAL and independent review",
        current_state=(
            "The project maintains a DO-178C-aligned evidence mapping and internal safety case; "
            "DAL/IDAL assignment, certification liaison and independent review are external."
        ),
        target_requirement=(
            "Agree the DAL/IDAL with the certification authority/partner, baselining the "
            "lifecycle data, independence, review and configuration-management objectives for "
            "the intended operation."
        ),
        acceptance_evidence=(
            "Approved DAL/IDAL assignment, lifecycle-data map, independence/review plan, "
            "configuration-management plan and authority/partner review record."
        ),
        dependencies="Certification authority engagement, industry partner, safety case, TC-03.",
        linked_objectives="DO178C-PLAN-01; DO178C-SAS-01; DO178C-SAS-03",
        linked_risks="RISK-021; RISK-026",
        status=TOOLCHAIN_STATUS,
        execution_claim=False,
    ),
)


def build_toolchain_plan() -> list[ToolchainItem]:
    """Return the frozen P12 target-toolchain readiness plan."""

    return list(TOOLCHAIN_ITEMS)


def toolchain_summary(items: Sequence[ToolchainItem]) -> dict[str, object]:
    """Summarise target-toolchain readiness without asserting execution."""

    by_status = Counter(item.status for item in items)
    return {
        "total": len(items),
        "by_status": dict(sorted(by_status.items())),
        "execution_claim_count": sum(1 for item in items if item.execution_claim),
        "item_ids": [item.item_id for item in items],
    }
