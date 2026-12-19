"""ArduPilot SITL entry point for the IBVS terminal-guidance demo.

The pure decision logic lives in :mod:`ibvs_uav.core`; this file owns MAVLink, the synthetic
camera, and the runtime/event wiring. It is a SITL demonstration, not flight evidence.
"""

from __future__ import annotations

import math
import time

import cv2
import numpy as np
from ibvs_uav.core.geometry import body_frame_offsets, project_target
from ibvs_uav.core.guidance import (
    GuidanceConfig,
    VelocityCommand,
    is_terminal,
    scan_command,
    tracking_command,
)
from ibvs_uav.core.state import MissionState, MissionStateMachine
from ibvs_uav.hardware_io import MavlinkVehicle
from ibvs_uav.runtime import (
    EventLevel,
    EvidenceLevel,
    RuntimeSession,
    SupervisorError,
)

GUIDANCE = GuidanceConfig()
CONNECTION_STR = "udp:127.0.0.1:14555"
TARGET_NORTH_M = 70.0
TARGET_EAST_M = 25.0


def _command_data(command: VelocityCommand) -> dict[str, object]:
    return {
        "vx_mps": command.vx_mps,
        "vy_mps": command.vy_mps,
        "vz_mps": command.vz_mps,
        "yaw_rate_deg_s": command.yaw_rate_deg_s,
    }


def _safe_reason(runtime: RuntimeSession) -> tuple[str, str | None]:
    state = runtime.supervisor.state
    return state.value, runtime.supervisor.reason


def _supervisor_ok(runtime: RuntimeSession, phase: str) -> bool:
    if runtime.supervisor.is_ok():
        return True
    reason, detail = _safe_reason(runtime)
    runtime.events.emit(
        "mission.safe",
        component="sim_ibvs_strike",
        level=EventLevel.WARNING,
        data={"phase": phase, "reason": reason, "detail": detail},
    )
    return False


def _wait_for_altitude(vehicle: MavlinkVehicle, runtime: RuntimeSession, minimum_m: float) -> None:
    runtime.supervisor.heartbeat()
    while True:
        sample = vehicle.drain_state()
        if sample is not None and sample.altitude_m >= minimum_m:
            return
        if not runtime.supervisor.is_ok():
            reason, detail = _safe_reason(runtime)
            runtime.events.emit(
                "mission.safe",
                component="sim_ibvs_strike",
                level=EventLevel.WARNING,
                data={"phase": "takeoff", "reason": reason, "detail": detail},
            )
            raise SupervisorError(f"supervisor is {reason}: {detail or 'unknown'}")
        runtime.supervisor.heartbeat()
        time.sleep(0.2)


def main() -> int:
    runtime = RuntimeSession.create(
        "IBVS",
        scenario_id="ibvs-sitl",
        evidence_level=EvidenceLevel.SITL,
    )
    vehicle: MavlinkVehicle | None = None
    mission: MissionStateMachine | None = None
    try:
        if runtime.event_path is not None:
            print(f"[RUNTIME] JSONL events: {runtime.event_path}")
        else:
            print("[RUNTIME] JSONL sink disabled; set IBVS_EVENT_LOG for durable evidence.")
        vehicle = MavlinkVehicle.connect(CONNECTION_STR)
        vehicle.wait_heartbeat()
        vehicle.request_data_streams(20)
        runtime.events.emit(
            "entrypoint.start",
            component="sim_ibvs_strike",
            data={"connection": CONNECTION_STR, "mode": "sitl"},
        )
        print("[BAŞARILI] SITL Telemetri ve 3B Perspektif Kamera Aktif!")

        # Kalkış prosedürü.
        vehicle.set_mode("GUIDED")
        time.sleep(1)
        vehicle.arm()
        vehicle.takeoff(25.0)
        print("[ARMED] 25 metreye kalkış yapılıyor...")
        _wait_for_altitude(vehicle, runtime, 22.0)
        runtime.events.emit(
            "takeoff.complete",
            component="sim_ibvs_strike",
            data={"minimum_altitude_m": 22.0},
        )

        mission = MissionStateMachine(MissionState.TAKEOFF)
        mission.transition(MissionState.SEARCH)
        nx, ny, alt, yaw = 0.0, 0.0, 25.0, 0.0
        runtime.supervisor.heartbeat()

        while True:
            sample = vehicle.drain_state()
            if sample is not None:
                nx, ny, alt, yaw = (
                    sample.north_m,
                    sample.east_m,
                    sample.altitude_m,
                    sample.yaw_rad,
                )

            if not _supervisor_ok(runtime, "mission"):
                break
            runtime.supervisor.heartbeat()

            dx, dy = TARGET_NORTH_M - nx, TARGET_EAST_M - ny
            bx, by = body_frame_offsets(dx, dy, yaw)
            projection = project_target(bx, by, alt)
            dist = projection.distance_m if projection else math.hypot(bx, by)

            # Sentetik 3B perspektif kamera görüntüsü.
            frame = np.full((480, 640, 3), (45, 75, 45), dtype=np.uint8)
            cv2.rectangle(frame, (0, 0), (640, 200), (180, 130, 80), -1)

            u, v, sz = -1, -1, 20
            if projection:
                u, v, sz = int(projection.u), int(projection.v), projection.size_px
                if 0 <= u < 640 and 0 <= v < 480:
                    cv2.rectangle(
                        frame,
                        (u - sz, v - sz // 2),
                        (u + sz, v + sz // 2),
                        (30, 30, 210),
                        -1,
                    )

            # Nişangah ve IBVS güdüm döngüsü.
            cv2.circle(frame, (320, 240), 35, (255, 255, 0), 1)
            if projection and projection.in_frame:
                command = tracking_command(projection, GUIDANCE)
                if not _supervisor_ok(runtime, "command"):
                    break
                vehicle.send_velocity(
                    command.vx_mps,
                    command.vy_mps,
                    command.vz_mps,
                    command.yaw_rate_deg_s,
                )
                if mission.state is MissionState.SEARCH:
                    mission.transition(MissionState.TRACK)
                cv2.rectangle(
                    frame,
                    (u - sz - 5, v - sz - 5),
                    (u + sz + 5, v + sz // 2 + 5),
                    (0, 0, 255),
                    2,
                )
                cv2.putText(
                    frame,
                    f"KILITLENDI | Mesafe: {dist:.1f}m",
                    (15, 30),
                    cv2.FONT_HERSHEY_SIMPLEX,
                    0.65,
                    (0, 0, 255),
                    2,
                )
                runtime.events.emit(
                    "mission.command",
                    component="sim_ibvs_strike",
                    data={
                        "visible": True,
                        "north_m": nx,
                        "east_m": ny,
                        "altitude_m": alt,
                        "distance_m": dist,
                        "state": mission.state.value,
                        "command": _command_data(command),
                    },
                )
                if is_terminal(alt, dist, GUIDANCE):
                    mission.transition(MissionState.TERMINAL)
                    runtime.events.emit(
                        "mission.terminal",
                        component="sim_ibvs_strike",
                        level=EventLevel.WARNING,
                        data={"altitude_m": alt, "distance_m": dist},
                    )
                    cv2.putText(
                        frame,
                        "VURUS BASARILI!",
                        (160, 240),
                        cv2.FONT_HERSHEY_SIMPLEX,
                        1.1,
                        (0, 255, 0),
                        3,
                    )
                    cv2.imshow("Gazebo 3B Kamera", frame)
                    cv2.waitKey(3000)
                    break
            else:
                if mission.state is MissionState.TRACK:
                    mission.transition(MissionState.SEARCH)
                command = scan_command(GUIDANCE)
                if not _supervisor_ok(runtime, "command"):
                    break
                vehicle.send_velocity(
                    command.vx_mps,
                    command.vy_mps,
                    command.vz_mps,
                    command.yaw_rate_deg_s,
                )
                cv2.putText(
                    frame,
                    f"TARAMA | Alt: {alt:.1f}m",
                    (15, 30),
                    cv2.FONT_HERSHEY_SIMPLEX,
                    0.65,
                    (0, 255, 255),
                    2,
                )
                runtime.events.emit(
                    "mission.command",
                    component="sim_ibvs_strike",
                    data={
                        "visible": False,
                        "north_m": nx,
                        "east_m": ny,
                        "altitude_m": alt,
                        "state": mission.state.value,
                        "command": _command_data(command),
                    },
                )

            cv2.imshow("Gazebo 3B Kamera", frame)
            if cv2.waitKey(30) & 0xFF == ord("q"):
                break

        return 0
    finally:
        if vehicle is not None:
            try:
                if mission is not None and mission.can_transition(MissionState.RTL):
                    mission.transition(MissionState.RTL)
                vehicle.set_mode("RTL")
                runtime.events.emit(
                    "mission.end",
                    component="sim_ibvs_strike",
                    data={"state": mission.state.value if mission is not None else "UNKNOWN"},
                )
            except Exception as exc:
                try:
                    runtime.events.emit(
                        "mission.rtl-failed",
                        component="sim_ibvs_strike",
                        level=EventLevel.ERROR,
                        data={"error": type(exc).__name__},
                    )
                except Exception:
                    pass
            try:
                cv2.destroyAllWindows()
            except Exception:
                pass
        else:
            try:
                cv2.destroyAllWindows()
            except Exception:
                pass
        runtime.close()


if __name__ == "__main__":
    raise SystemExit(main())
