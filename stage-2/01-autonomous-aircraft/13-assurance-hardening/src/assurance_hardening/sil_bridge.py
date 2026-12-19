"""Host P3-P7-to-P8 C software-in-the-loop bridge feasibility harness.

The harness drives the P8 C11 ``fcc_system_step`` library with fixed binary
frames derived from P3 trim and P6 closed-loop scenarios, saturation sweeps, and
health/watchdog gate cases. The Python reference mirrors the P8 gate/clamp
logic and checks every output channel. This is host component SIL feasibility
only: it is not target RTOS execution, HIL, full P3-P7-to-C SIL, or a
DO-178C-qualified verification activity.
"""

from __future__ import annotations

import math
import struct
import subprocess
from dataclasses import asdict, dataclass
from pathlib import Path
from typing import cast

BRIDGE_DECISION = "HOST_COMPONENT_SIL_FEASIBILITY_ONLY"

INPUT_MAGIC = 0x50313153
OUTPUT_MAGIC = 0x5031314F
INPUT_STRUCT = struct.Struct("<II6fIIII")
OUTPUT_STRUCT = struct.Struct("<IIii6fIIII")
FRAME_FLOAT_TOLERANCE = 1e-6

CLAMP_BITS: tuple[tuple[str, int], ...] = (
    ("aileron", 1 << 0),
    ("elevator", 1 << 1),
    ("rudder", 1 << 2),
    ("prop", 1 << 3),
    ("vtol", 1 << 4),
    ("tilt", 1 << 5),
)

HEALTH_NOMINAL = 0
HEALTH_DEGRADED = 1
HEALTH_CRITICAL = 2
HEALTH_INVALID = 3

WATCHDOG_FAULT_TIMEOUT = 1 << 1
WATCHDOG_FAULT_HEARTBEAT = 1 << 2
WATCHDOG_FAULT_HEALTH = 1 << 3

DEFAULT_P6_SCENARIOS: tuple[str, ...] = (
    "transition_nominal",
    "landing_nominal",
    "envelope_limits",
)


@dataclass(frozen=True)
class FccLimits:
    """Range and watchdog limits parsed from P8 ``fcc_config.ini``."""

    aileron_limit_rad: float
    elevator_limit_rad: float
    rudder_limit_rad: float
    tilt_min_rad: float
    tilt_max_rad: float
    watchdog_timeout_ms: int
    watchdog_max_missed_frames: int


@dataclass(frozen=True)
class BridgeFrame:
    """One fixed-format command/health input frame."""

    sequence: int
    aileron_rad: float = 0.0
    elevator_rad: float = 0.0
    rudder_rad: float = 0.0
    prop_thrust_norm: float = 0.0
    vtol_thrust_norm: float = 0.0
    tilt_rad: float = 0.0
    command_valid: bool = True
    sensor_valid: bool = True
    nav_valid: bool = True
    actuator_valid: bool = True
    power_ok: bool = True
    geofence_ok: bool = True
    heartbeat_mask: int = 0x3F
    required_mask: int = 0x3F
    frame_elapsed_ms: int = 100


@dataclass(frozen=True)
class BridgeOutput:
    """One decoded output frame from the C bridge driver."""

    sequence: int
    status: int
    health: int
    aileron_rad: float
    elevator_rad: float
    rudder_rad: float
    prop_thrust_norm: float
    vtol_thrust_norm: float
    tilt_rad: float
    valid: bool
    clamped: bool
    gate_ok: bool
    armed: bool
    clamp_flags: int
    frame_index: int
    watchdog_fault_flags: int


@dataclass(frozen=True)
class BridgeScenario:
    name: str
    group: str
    description: str
    frames: tuple[BridgeFrame, ...]


@dataclass
class ReferenceState:
    health: int = HEALTH_INVALID
    watchdog_fault_flags: int = 0
    fault_latched: bool = False
    gate_ok: bool = False
    consecutive_missed: int = 0
    frame_index: int = 0


def _f32(value: float) -> float:
    return float(struct.unpack("<f", struct.pack("<f", value))[0])


def parse_fcc_config(config_path: Path) -> FccLimits:
    """Parse the single-value P8 ``fcc_config.ini`` baseline."""

    values: dict[str, str] = {}
    for raw_line in config_path.read_text(encoding="utf-8").splitlines():
        line = raw_line.strip()
        if not line or line.startswith("#"):
            continue
        key, separator, value = line.partition("=")
        if not separator:
            raise ValueError(f"invalid config line: {line!r}")
        values[key.strip()] = value.strip()

    def as_float(key: str) -> float:
        return _f32(float(values[key]))

    def as_int(key: str) -> int:
        return int(values[key])

    return FccLimits(
        aileron_limit_rad=as_float("aileron_limit_rad"),
        elevator_limit_rad=as_float("elevator_limit_rad"),
        rudder_limit_rad=as_float("rudder_limit_rad"),
        tilt_min_rad=as_float("tilt_min_rad"),
        tilt_max_rad=as_float("tilt_max_rad"),
        watchdog_timeout_ms=as_int("watchdog_timeout_ms"),
        watchdog_max_missed_frames=as_int("watchdog_max_missed_frames"),
    )


def _encode_input(frame: BridgeFrame) -> bytes:
    flags = 0
    if frame.command_valid:
        flags |= 1 << 0
    if frame.sensor_valid:
        flags |= 1 << 1
    if frame.nav_valid:
        flags |= 1 << 2
    if frame.actuator_valid:
        flags |= 1 << 3
    if frame.power_ok:
        flags |= 1 << 4
    if frame.geofence_ok:
        flags |= 1 << 5
    return INPUT_STRUCT.pack(
        INPUT_MAGIC,
        frame.sequence,
        _f32(frame.aileron_rad),
        _f32(frame.elevator_rad),
        _f32(frame.rudder_rad),
        _f32(frame.prop_thrust_norm),
        _f32(frame.vtol_thrust_norm),
        _f32(frame.tilt_rad),
        flags,
        frame.heartbeat_mask & 0xFFFFFFFF,
        frame.required_mask & 0xFFFFFFFF,
        frame.frame_elapsed_ms & 0xFFFFFFFF,
    )


def _decode_output(payload: bytes) -> list[BridgeOutput]:
    if len(payload) % OUTPUT_STRUCT.size != 0:
        raise RuntimeError(f"bridge output is not frame-aligned: {len(payload)} bytes")
    outputs: list[BridgeOutput] = []
    for offset in range(0, len(payload), OUTPUT_STRUCT.size):
        fields = OUTPUT_STRUCT.unpack_from(payload, offset)
        magic = fields[0]
        if magic != OUTPUT_MAGIC:
            raise RuntimeError(f"unexpected bridge output magic: {magic:#x}")
        output_flags = fields[10]
        outputs.append(
            BridgeOutput(
                sequence=fields[1],
                status=fields[2],
                health=fields[3],
                aileron_rad=fields[4],
                elevator_rad=fields[5],
                rudder_rad=fields[6],
                prop_thrust_norm=fields[7],
                vtol_thrust_norm=fields[8],
                tilt_rad=fields[9],
                valid=bool(output_flags & (1 << 0)),
                clamped=bool(output_flags & (1 << 1)),
                gate_ok=bool(output_flags & (1 << 2)),
                armed=bool(output_flags & (1 << 3)),
                clamp_flags=fields[11],
                frame_index=fields[12],
                watchdog_fault_flags=fields[13],
            )
        )
    return outputs


class ReferenceFccModel:
    """Python mirror of the P8 step gate, health, watchdog, and clamp order."""

    def __init__(self, limits: FccLimits, state: ReferenceState | None = None) -> None:
        self.limits = limits
        self.state = state if state is not None else ReferenceState()

    def step(self, frame: BridgeFrame) -> BridgeOutput:
        limits = self.limits
        state = self.state
        state.frame_index += 1

        if (
            not frame.nav_valid
            or not frame.actuator_valid
            or not frame.power_ok
            or not frame.geofence_ok
        ):
            health = HEALTH_CRITICAL
        elif not frame.sensor_valid:
            health = HEALTH_DEGRADED
        else:
            health = HEALTH_NOMINAL
        state.health = health

        if frame.frame_elapsed_ms > limits.watchdog_timeout_ms:
            state.watchdog_fault_flags |= WATCHDOG_FAULT_TIMEOUT
            state.fault_latched = True
        # Mirror the flight-code default: a zero required mask means all six
        # heartbeat bits are required (08-embedded-software/src/fcc_system.c).
        required_mask = frame.required_mask if frame.required_mask != 0 else 0x3F
        missing_mask = (required_mask & (~frame.heartbeat_mask)) & 0xFFFFFFFF
        if missing_mask != 0:
            state.consecutive_missed += 1
            if state.consecutive_missed > limits.watchdog_max_missed_frames:
                state.watchdog_fault_flags |= WATCHDOG_FAULT_HEARTBEAT
                state.fault_latched = True
        else:
            state.consecutive_missed = 0
        if health in (HEALTH_CRITICAL, HEALTH_INVALID):
            state.watchdog_fault_flags |= WATCHDOG_FAULT_HEALTH
            state.fault_latched = True
        state.gate_ok = not state.fault_latched
        watchdog_gate = state.gate_ok and not state.fault_latched

        if not watchdog_gate or not frame.command_valid:
            return BridgeOutput(
                sequence=frame.sequence,
                status=-8,
                health=health,
                aileron_rad=0.0,
                elevator_rad=0.0,
                rudder_rad=0.0,
                prop_thrust_norm=0.0,
                vtol_thrust_norm=0.0,
                tilt_rad=0.0,
                valid=False,
                clamped=False,
                gate_ok=watchdog_gate,
                armed=True,
                clamp_flags=0,
                frame_index=state.frame_index,
                watchdog_fault_flags=state.watchdog_fault_flags,
            )

        channels = (
            _f32(frame.aileron_rad),
            _f32(frame.elevator_rad),
            _f32(frame.rudder_rad),
            _f32(frame.prop_thrust_norm),
            _f32(frame.vtol_thrust_norm),
            _f32(frame.tilt_rad),
        )
        if not all(math.isfinite(channel) for channel in channels):
            return BridgeOutput(
                sequence=frame.sequence,
                status=-2,
                health=health,
                aileron_rad=0.0,
                elevator_rad=0.0,
                rudder_rad=0.0,
                prop_thrust_norm=0.0,
                vtol_thrust_norm=0.0,
                tilt_rad=0.0,
                valid=False,
                clamped=False,
                gate_ok=watchdog_gate,
                armed=True,
                clamp_flags=0,
                frame_index=state.frame_index,
                watchdog_fault_flags=state.watchdog_fault_flags,
            )

        bounds: tuple[tuple[float, float, float], ...] = (
            (-limits.aileron_limit_rad, limits.aileron_limit_rad, channels[0]),
            (-limits.elevator_limit_rad, limits.elevator_limit_rad, channels[1]),
            (-limits.rudder_limit_rad, limits.rudder_limit_rad, channels[2]),
            (0.0, 1.0, channels[3]),
            (0.0, 1.0, channels[4]),
            (limits.tilt_min_rad, limits.tilt_max_rad, channels[5]),
        )
        values: list[float] = []
        flags = 0
        for channel_index, (minimum, maximum, value) in enumerate(bounds):
            if value < minimum:
                values.append(minimum)
                flags |= 1 << channel_index
            elif value > maximum:
                values.append(maximum)
                flags |= 1 << channel_index
            else:
                values.append(_f32(value))

        return BridgeOutput(
            sequence=frame.sequence,
            status=0,
            health=health,
            aileron_rad=values[0],
            elevator_rad=values[1],
            rudder_rad=values[2],
            prop_thrust_norm=values[3],
            vtol_thrust_norm=values[4],
            tilt_rad=values[5],
            valid=True,
            clamped=flags != 0,
            gate_ok=watchdog_gate,
            armed=True,
            clamp_flags=flags,
            frame_index=state.frame_index,
            watchdog_fault_flags=state.watchdog_fault_flags,
        )


def expected_frame_output(
    frame: BridgeFrame, limits: FccLimits, state: ReferenceState | None = None
) -> tuple[BridgeOutput, ReferenceState]:
    """Evaluate one frame against a fresh or supplied reference state."""

    model = ReferenceFccModel(limits, state)
    return model.step(frame), model.state


def _trim_frames() -> list[BridgeScenario]:
    from hybrid_vtol.analysis import hover_trim, wing_trim
    from hybrid_vtol.params import VehicleParams

    params = VehicleParams()
    hover = hover_trim(params)
    wing = wing_trim(params)
    hover_vtol_norm = _f32(hover.vtol_thrust_n / params.max_thrust_vtol_n)
    wing_prop_norm = _f32(wing.required_forward_thrust_n / params.max_thrust_forward_n)
    wing_elevator = _f32(math.radians(wing.elevator_trim_deg))
    tilt_max = _f32(1.570796)
    return [
        BridgeScenario(
            name="p3_hover_trim",
            group="P3_trim",
            description=(
                "P3 hover trim: vtol thrust fraction from hover_trim, zero forward thrust, "
                "neutral surfaces and zero tilt."
            ),
            frames=tuple(
                BridgeFrame(
                    sequence=index,
                    vtol_thrust_norm=hover_vtol_norm,
                    tilt_rad=0.0,
                )
                for index in range(3)
            ),
        ),
        BridgeScenario(
            name="p3_wing_trim",
            group="P3_trim",
            description=(
                "P3 wing trim: forward thrust fraction and elevator trim from wing_trim, "
                "zero VTOL thrust, full tilt."
            ),
            frames=tuple(
                BridgeFrame(
                    sequence=index,
                    elevator_rad=wing_elevator,
                    prop_thrust_norm=wing_prop_norm,
                    vtol_thrust_norm=0.0,
                    tilt_rad=tilt_max,
                )
                for index in range(3)
            ),
        ),
    ]


def _p6_frames(
    project_root: Path, scenario_names: tuple[str, ...], max_frames: int
) -> list[BridgeScenario]:
    from gnc_fms.scenarios import build_scenario_catalogue
    from gnc_fms.simulation import run_scenario
    from hybrid_vtol.params import VehicleParams

    params = VehicleParams()
    catalogue = {scenario.name: scenario for scenario in build_scenario_catalogue()}
    known = set(catalogue)
    for name in scenario_names:
        if name not in known:
            raise ValueError(f"unknown P6 scenario: {name}")
    scenarios: list[BridgeScenario] = []
    for name in scenario_names:
        result = run_scenario(catalogue[name])
        step_count = len(result.time_s)
        if step_count == 0:
            continue
        stride = max(1, (step_count + max_frames - 1) // max_frames)
        indices = list(range(0, step_count, stride))
        if indices[-1] != step_count - 1:
            indices.append(step_count - 1)
        frames: list[BridgeFrame] = []
        for sequence, index in enumerate(indices):
            surfaces = result.surface_deflections_rad[index]
            prop_norm = _f32(float(result.thrust_forward_n[index]) / params.max_thrust_forward_n)
            vtol_norm = _f32(float(result.thrust_vtol_n[index]) / params.max_thrust_vtol_n)
            tilt = _f32(float(result.eta[index]) * 1.570796)
            frames.append(
                BridgeFrame(
                    sequence=sequence,
                    aileron_rad=_f32(float(surfaces[0])),
                    elevator_rad=_f32(float(surfaces[1])),
                    rudder_rad=_f32(float(surfaces[2])),
                    prop_thrust_norm=prop_norm,
                    vtol_thrust_norm=vtol_norm,
                    tilt_rad=tilt,
                )
            )
        scenarios.append(
            BridgeScenario(
                name=f"p6_{name}",
                group="P6_scenario",
                description=(
                    f"P6 closed-loop scenario {name}: {len(frames)} command frames sampled "
                    f"from {step_count} simulation steps."
                ),
                frames=tuple(frames),
            )
        )
    return scenarios


def _saturation_frames() -> BridgeScenario:
    frames = [
        BridgeFrame(sequence=0, aileron_rad=0.1, elevator_rad=-0.1, rudder_rad=0.05),
        BridgeFrame(
            sequence=1,
            aileron_rad=1.2,
            elevator_rad=-0.9,
            rudder_rad=0.8,
            prop_thrust_norm=1.4,
            vtol_thrust_norm=1.2,
            tilt_rad=2.0,
        ),
        BridgeFrame(
            sequence=2,
            aileron_rad=-1.2,
            elevator_rad=0.9,
            rudder_rad=-0.8,
            prop_thrust_norm=-0.2,
            vtol_thrust_norm=-0.1,
            tilt_rad=-0.3,
        ),
        BridgeFrame(
            sequence=3,
            aileron_rad=0.5,
            elevator_rad=0.45,
            rudder_rad=-0.5,
            prop_thrust_norm=1.0,
            vtol_thrust_norm=0.0,
            tilt_rad=1.570796,
        ),
    ]
    return BridgeScenario(
        name="saturation_sweep",
        group="clamp",
        description=(
            "In-range and over-limit commands for all six actuator channels; exercises "
            "P8 clamp flags and safe-boundary output."
        ),
        frames=tuple(frames),
    )


def _health_gate_frames() -> BridgeScenario:
    frames = (
        BridgeFrame(sequence=0, aileron_rad=0.1, vtol_thrust_norm=0.5),
        BridgeFrame(
            sequence=1,
            aileron_rad=0.1,
            vtol_thrust_norm=0.5,
            sensor_valid=False,
        ),
        BridgeFrame(
            sequence=2,
            aileron_rad=0.1,
            vtol_thrust_norm=0.5,
            nav_valid=False,
        ),
        BridgeFrame(sequence=3, aileron_rad=0.1, vtol_thrust_norm=0.5),
    )
    return BridgeScenario(
        name="health_degraded_gate",
        group="health_gate",
        description=(
            "Nominal, degraded sensor (accepted), critical navigation (latched safe), "
            "and post-latch nominal attempt (rejected)."
        ),
        frames=frames,
    )


def generate_bridge_scenarios(
    project_root: Path,
    *,
    p6_scenario_names: tuple[str, ...] = DEFAULT_P6_SCENARIOS,
    max_p6_frames: int = 40,
) -> list[BridgeScenario]:
    """Build deterministic P3/P6/clamp/health bridge scenarios."""

    scenarios = _trim_frames()
    scenarios.extend(_p6_frames(project_root, p6_scenario_names, max_p6_frames))
    scenarios.append(_saturation_frames())
    scenarios.append(_health_gate_frames())
    return scenarios


def build_bridge_driver(
    project_root: Path, *, build_dir: Path | None = None, timeout: int = 180
) -> Path:
    """Build P8 static library (if needed) and compile the P11 bridge driver."""

    p8_dir = project_root / "08-embedded-software"
    source = project_root / "13-assurance-hardening" / "csrc" / "p11_sil_driver.c"
    output_dir = build_dir or (project_root / "13-assurance-hardening" / "build")
    output_dir.mkdir(parents=True, exist_ok=True)
    binary = output_dir / "p11_sil_bridge"

    lib_build = subprocess.run(
        ["make", "-C", str(p8_dir), "lib"],
        capture_output=True,
        text=True,
        check=False,
        timeout=timeout,
    )
    if lib_build.returncode != 0:
        raise RuntimeError(f"P8 library build failed: {lib_build.stderr[-1000:]}")
    command = [
        "gcc",
        "-std=c11",
        "-Wall",
        "-Wextra",
        "-Werror",
        "-Wpedantic",
        "-Wconversion",
        "-Wshadow",
        "-Wstrict-prototypes",
        "-Wmissing-prototypes",
        "-Wcast-qual",
        "-Wcast-align",
        "-Wundef",
        "-Wformat=2",
        "-Werror=implicit-function-declaration",
        "-O2",
        f"-I{p8_dir / 'include'}",
        str(source),
        str(p8_dir / "build" / "libfcc_embedded.a"),
        "-o",
        str(binary),
    ]
    compiled = subprocess.run(command, capture_output=True, text=True, check=False, timeout=timeout)
    if compiled.returncode != 0:
        raise RuntimeError(f"P11 bridge driver build failed: {compiled.stderr[-2000:]}")
    return binary


def _run_scenario_process(
    driver: Path, config_path: Path, limits: FccLimits, scenario: BridgeScenario
) -> tuple[list[BridgeOutput], list[BridgeOutput]]:
    payload = b"".join(_encode_input(frame) for frame in scenario.frames)
    completed = subprocess.run(
        [str(driver), str(config_path)],
        input=payload,
        capture_output=True,
        check=False,
        timeout=60,
    )
    if completed.returncode != 0:
        stderr = completed.stderr.decode("utf-8", errors="replace")
        raise RuntimeError(
            f"bridge driver failed for {scenario.name} with {completed.returncode}: {stderr}"
        )
    actual = _decode_output(completed.stdout)
    expected: list[BridgeOutput] = []
    model = ReferenceFccModel(limits)
    for frame in scenario.frames:
        expected.append(model.step(frame))
    return actual, expected


def _output_max_error(actual: BridgeOutput, expected: BridgeOutput) -> float:
    actual_channels = (
        actual.aileron_rad,
        actual.elevator_rad,
        actual.rudder_rad,
        actual.prop_thrust_norm,
        actual.vtol_thrust_norm,
        actual.tilt_rad,
    )
    expected_channels = (
        expected.aileron_rad,
        expected.elevator_rad,
        expected.rudder_rad,
        expected.prop_thrust_norm,
        expected.vtol_thrust_norm,
        expected.tilt_rad,
    )
    return max(
        abs(actual_value - expected_value)
        for actual_value, expected_value in zip(actual_channels, expected_channels, strict=True)
    )


def _outputs_match(actual: BridgeOutput, expected: BridgeOutput) -> tuple[bool, float]:
    max_error = _output_max_error(actual, expected)
    exact_fields = (
        actual.sequence == expected.sequence
        and actual.status == expected.status
        and actual.health == expected.health
        and actual.valid == expected.valid
        and actual.clamped == expected.clamped
        and actual.gate_ok == expected.gate_ok
        and actual.armed == expected.armed
        and actual.clamp_flags == expected.clamp_flags
        and actual.frame_index == expected.frame_index
        and actual.watchdog_fault_flags == expected.watchdog_fault_flags
    )
    return exact_fields and max_error <= FRAME_FLOAT_TOLERANCE, max_error


def run_sil_bridge(
    project_root: Path,
    *,
    scenarios: list[BridgeScenario] | None = None,
    build: bool = True,
    p6_scenario_names: tuple[str, ...] = DEFAULT_P6_SCENARIOS,
) -> dict[str, object]:
    """Build/run the C bridge and compare every frame with the Python reference."""

    config_path = project_root / "08-embedded-software" / "config" / "fcc_config.ini"
    limits = parse_fcc_config(config_path)
    bridge_scenarios = (
        scenarios
        if scenarios is not None
        else generate_bridge_scenarios(project_root, p6_scenario_names=p6_scenario_names)
    )
    binary = (
        build_bridge_driver(project_root)
        if build
        else (project_root / "13-assurance-hardening" / "build" / "p11_sil_bridge")
    )
    if not binary.is_file():
        raise FileNotFoundError(f"bridge driver binary not found: {binary}")

    frame_rows: list[dict[str, object]] = []
    scenario_summaries: list[dict[str, object]] = []
    total_frames = 0
    matched_frames = 0
    mismatch_count = 0
    max_abs_error = 0.0
    groups: dict[str, int] = {}

    for scenario in bridge_scenarios:
        actual_outputs, expected_outputs = _run_scenario_process(
            binary, config_path, limits, scenario
        )
        if len(actual_outputs) != len(expected_outputs):
            raise RuntimeError(
                f"frame count mismatch for {scenario.name}: "
                f"{len(actual_outputs)} != {len(expected_outputs)}"
            )
        scenario_mismatches = 0
        scenario_max_error = 0.0
        scenario_matched = 0
        for actual, expected in zip(actual_outputs, expected_outputs, strict=True):
            matched, frame_error = _outputs_match(actual, expected)
            total_frames += 1
            scenario_max_error = max(scenario_max_error, frame_error)
            max_abs_error = max(max_abs_error, frame_error)
            if matched:
                matched_frames += 1
                scenario_matched += 1
            else:
                mismatch_count += 1
                scenario_mismatches += 1
            frame_rows.append(
                {
                    "scenario": scenario.name,
                    "group": scenario.group,
                    "sequence": actual.sequence,
                    "status": actual.status,
                    "expected_status": expected.status,
                    "health": actual.health,
                    "expected_health": expected.health,
                    "valid": str(actual.valid).lower(),
                    "clamped": str(actual.clamped).lower(),
                    "gate_ok": str(actual.gate_ok).lower(),
                    "clamp_flags": actual.clamp_flags,
                    "expected_clamp_flags": expected.clamp_flags,
                    "watchdog_fault_flags": actual.watchdog_fault_flags,
                    "max_abs_error": f"{frame_error:.9g}",
                    "matched": str(matched).lower(),
                }
            )
        scenario_summaries.append(
            {
                "name": scenario.name,
                "group": scenario.group,
                "description": scenario.description,
                "frame_count": len(actual_outputs),
                "matched_frames": scenario_matched,
                "mismatch_count": scenario_mismatches,
                "max_abs_error": scenario_max_error,
                "statuses": sorted({output.status for output in actual_outputs}),
                "health_states": sorted({output.health for output in actual_outputs}),
                "clamp_events": sum(1 for output in actual_outputs if output.clamped),
                "gate_closed_frames": sum(1 for output in actual_outputs if not output.gate_ok),
            }
        )
        groups[scenario.group] = groups.get(scenario.group, 0) + len(actual_outputs)

    checks = {
        "build_ok": True,
        "scenario_count": len(bridge_scenarios),
        "all_frames_match": mismatch_count == 0 and total_frames > 0,
        "clamp_path_exercised": any(
            row["clamped"] == "true" and row["group"] == "clamp" for row in frame_rows
        ),
        "health_gate_exercised": any(
            row["group"] == "health_gate" and row["status"] == -8 and row["valid"] == "false"
            for row in frame_rows
        ),
        "both_trim_modes_present": {"p3_hover_trim", "p3_wing_trim"}.issubset(
            {scenario.name for scenario in bridge_scenarios}
        ),
        "p6_scenarios_present": any(
            scenario.group == "P6_scenario" for scenario in bridge_scenarios
        ),
    }
    checks["all_passed"] = all(
        bool(value) for key, value in checks.items() if key not in ("scenario_count",)
    )
    return {
        "decision": BRIDGE_DECISION,
        "limitations": (
            "Host component SIL feasibility only (P3 trim command extraction, sampled P6 "
            "closed-loop commands, P8 C gate/clamp library). Not full P3-P7-to-C SIL, not "
            "target RTOS/IMA execution, not HIL/Iron Bird/flight test, and not DO-178C "
            "qualified. No cargo-release or weapon/effector interface is bridged."
        ),
        "config_limits": asdict(limits),
        "scenario_count": len(bridge_scenarios),
        "frame_count": total_frames,
        "matched_frame_count": matched_frames,
        "mismatch_count": mismatch_count,
        "max_abs_output_error": max_abs_error,
        "group_frame_counts": groups,
        "scenarios": scenario_summaries,
        "frames": frame_rows,
        "checks": checks,
    }


def bridge_frame_dict(frame: BridgeFrame) -> dict[str, object]:
    """Return a JSON-friendly representation of a bridge input frame."""

    return cast(dict[str, object], asdict(frame))
