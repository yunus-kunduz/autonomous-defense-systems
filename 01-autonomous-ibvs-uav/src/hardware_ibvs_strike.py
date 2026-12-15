"""Jetson/real-hardware entry point for the IBVS inert-payload demo.

The pure decision logic lives in :mod:`ibvs_uav.core`; this file owns the camera, YOLO,
MAVLink, payload servo, and runtime/event wiring. Any run is bench/field work and requires
explicit evidence review; it is not certified or flight-qualified.
"""

from __future__ import annotations

import math

import cv2
from ibvs_uav.core.geometry import CENTER_U, CENTER_V, Projection
from ibvs_uav.core.guidance import GuidanceConfig, VelocityCommand, tracking_command
from ibvs_uav.core.payload import PayloadPolicy, PayloadState
from ibvs_uav.core.state import MissionState, MissionStateMachine
from ibvs_uav.hardware_io import MavlinkVehicle, OpenCVCamera
from ibvs_uav.runtime import EventLevel, EvidenceLevel, RuntimeSession, SupervisorState
from ultralytics import YOLO

# Gerçek donanım bağlantısı (Jetson UART: /dev/ttyTHS1 veya USB: /dev/ttyACM0)
CONNECTION_STR = "/dev/ttyTHS1"
BAUD_RATE = 921600
CAMERA_ID = 0
TARGET_CLASSES = [0, 2, 5, 7]  # COCO: insan, araba, otobüs, kamyon

# İki Kademeli Faydalı Yük / Eğitim Simülatörü Ayarları (Cube Orange+ AUX OUT 1 -> Servo 9)
PAYLOAD_SERVO_CH = 9
PWM_SAFE = 1100
PWM_ARMED = 1900
ARM_ALTITUDE_M = 5.0
PAYLOAD_CENTER_TOLERANCE_PX = 80.0
PAYLOAD_POLICY = PayloadPolicy(
    arm_altitude_m=ARM_ALTITUDE_M,
    center_tolerance_px=PAYLOAD_CENTER_TOLERANCE_PX,
)
HARDWARE_GUIDANCE = GuidanceConfig(
    forward_speed_mps=12.0,
    min_descent_mps=1.0,
    max_descent_mps=8.0,
    base_descent_mps=3.0,
    vertical_gain_mps_per_px=0.015,
    yaw_gain_deg_s_per_px=0.08,
)


def _command_data(command: VelocityCommand) -> dict[str, object]:
    return {
        "vx_mps": command.vx_mps,
        "vy_mps": command.vy_mps,
        "vz_mps": command.vz_mps,
        "yaw_rate_deg_s": command.yaw_rate_deg_s,
    }


def _set_payload_arm(
    vehicle: MavlinkVehicle,
    runtime: RuntimeSession,
    arm_state: bool,
    current: bool | None,
) -> bool | None:
    if current == arm_state:
        return current
    pwm = PWM_ARMED if arm_state else PWM_SAFE
    vehicle.set_servo(PAYLOAD_SERVO_CH, pwm)
    state_str = "ARMED (KURULDU)" if arm_state else "SAFE (KILITLI)"
    print(f"[FAYDALI YUK] Durum degisti: {state_str}")
    runtime.events.emit(
        "payload.state",
        component="hardware_ibvs_strike",
        level=EventLevel.WARNING if arm_state else EventLevel.INFO,
        data={"state": "ARMED" if arm_state else "SAFE", "pwm": pwm},
    )
    return arm_state


def _safe_shutdown(
    runtime: RuntimeSession,
    vehicle: MavlinkVehicle | None,
    mission: MissionStateMachine | None,
) -> None:
    if vehicle is None:
        return
    try:
        vehicle.set_servo(PAYLOAD_SERVO_CH, PWM_SAFE)
        runtime.events.emit(
            "payload.state",
            component="hardware_ibvs_strike",
            data={"state": "SAFE", "pwm": PWM_SAFE, "reason": "shutdown"},
        )
    except Exception as exc:
        try:
            runtime.events.emit(
                "payload.safe-failed",
                component="hardware_ibvs_strike",
                level=EventLevel.ERROR,
                data={"error": type(exc).__name__},
            )
        except Exception:
            pass
    try:
        if mission is not None and mission.can_transition(MissionState.RTL):
            mission.transition(MissionState.RTL)
        vehicle.set_mode("RTL")
        runtime.events.emit(
            "mission.end",
            component="hardware_ibvs_strike",
            data={"state": mission.state.value if mission is not None else "UNKNOWN"},
        )
    except Exception as exc:
        try:
            runtime.events.emit(
                "mission.rtl-failed",
                component="hardware_ibvs_strike",
                level=EventLevel.ERROR,
                data={"error": type(exc).__name__},
            )
        except Exception:
            pass


def main() -> int:
    runtime = RuntimeSession.create(
        "IBVS",
        scenario_id="ibvs-hardware",
        evidence_level=EvidenceLevel.BENCH,
    )
    vehicle: MavlinkVehicle | None = None
    camera: OpenCVCamera | None = None
    mission: MissionStateMachine | None = None
    payload_armed: bool | None = None
    try:
        if runtime.event_path is not None:
            print(f"[RUNTIME] JSONL events: {runtime.event_path}")
        else:
            print("[RUNTIME] JSONL sink disabled; set IBVS_EVENT_LOG for durable evidence.")
        vehicle = MavlinkVehicle.connect(CONNECTION_STR, baud=BAUD_RATE)
        vehicle.wait_heartbeat()
        print("[DONANIM] Uçuş kontrol kartına bağlanıldı!")
        runtime.events.emit(
            "entrypoint.start",
            component="hardware_ibvs_strike",
            data={"connection": CONNECTION_STR, "baud": BAUD_RATE, "mode": "bench"},
        )

        mission = MissionStateMachine(MissionState.SEARCH)
        model = YOLO("yolov8n.pt")
        camera = OpenCVCamera.open(CAMERA_ID)
        runtime.supervisor.heartbeat()
        payload_armed = _set_payload_arm(vehicle, runtime, False, payload_armed)

        while camera.is_opened:
            frame = camera.read()
            if frame is None:
                break

            driver_state = runtime.supervisor.check()
            if driver_state is not SupervisorState.OK:
                runtime.events.emit(
                    "mission.safe",
                    component="hardware_ibvs_strike",
                    level=EventLevel.WARNING,
                    data={
                        "reason": driver_state.value,
                        "detail": runtime.supervisor.reason,
                    },
                )
                break
            runtime.supervisor.heartbeat()

            h, w, _ = frame.shape
            raw_alt = vehicle.relative_altitude_m()
            altitude_valid = raw_alt is not None
            # A missing altitude sample uses a high fallback so the payload policy
            # stays SAFE; an actual 0 m reading remains a real low-altitude sample.
            alt = raw_alt if altitude_valid else 25.0

            results = model(frame, conf=0.45, verbose=False)
            best, max_a = None, 0
            for r in results:
                for b in r.boxes:
                    if int(b.cls[0]) in TARGET_CLASSES:
                        x1, y1, x2, y2 = map(int, b.xyxy[0])
                        area = (x2 - x1) * (y2 - y1)
                        if area > max_a:
                            max_a, best = area, (x1, y1, x2, y2)

            # YOLO/geometry work must not turn an old heartbeat into an actuator command.
            if not runtime.supervisor.is_ok():
                runtime.events.emit(
                    "mission.safe",
                    component="hardware_ibvs_strike",
                    level=EventLevel.WARNING,
                    data={
                        "reason": runtime.supervisor.state.value,
                        "detail": runtime.supervisor.reason,
                    },
                )
                break

            if best:
                x1, y1, x2, y2 = best
                center_x = (x1 + x2) / 2.0
                center_y = (y1 + y2) / 2.0
                projection = Projection(
                    u=center_x - (w / 2.0) + CENTER_U,
                    v=center_y - (h / 2.0) + CENTER_V,
                    size_px=max(1, int(math.sqrt(max_a))),
                    distance_m=max(alt, 1.0),
                )
                command = tracking_command(projection, HARDWARE_GUIDANCE)
                vehicle.send_velocity(
                    command.vx_mps,
                    command.vy_mps,
                    command.vz_mps,
                    command.yaw_rate_deg_s,
                )
                err_x = center_x - (w / 2.0)
                if mission.state is MissionState.SEARCH:
                    mission.transition(MissionState.TRACK)

                desired = PAYLOAD_POLICY.desired_state(
                    alt,
                    err_x,
                    has_target=True,
                    altitude_valid=altitude_valid,
                )
                payload_armed = _set_payload_arm(
                    vehicle,
                    runtime,
                    desired is PayloadState.ARMED,
                    payload_armed,
                )

                color = (0, 0, 255) if payload_armed else (0, 165, 255)
                cv2.rectangle(frame, (x1, y1), (x2, y2), color, 2)
                status_txt = "ARMED" if payload_armed else "SAFE"
                cv2.putText(
                    frame,
                    f"ALT: {alt:.1f}m | PAYLOAD: {status_txt}",
                    (15, 30),
                    cv2.FONT_HERSHEY_SIMPLEX,
                    0.7,
                    color,
                    2,
                )
                runtime.events.emit(
                    "mission.command",
                    component="hardware_ibvs_strike",
                    data={
                        "altitude_m": alt,
                        "altitude_valid": altitude_valid,
                        "state": mission.state.value,
                        "payload": desired.value,
                        "horizontal_error_px": err_x,
                        "command": _command_data(command),
                    },
                )

                if alt <= 1.5:
                    if mission.can_transition(MissionState.TERMINAL):
                        mission.transition(MissionState.TERMINAL)
                    runtime.events.emit(
                        "mission.terminal",
                        component="hardware_ibvs_strike",
                        level=EventLevel.WARNING,
                        data={"altitude_m": alt},
                    )
                    print("[HEDEF] Terminal vurus irtifasina ulasildi.")
                    break
            else:
                # Hedef kaybolursa faydalı yükü anında SAFE moda kilitle ve taramaya dön
                if mission.state is MissionState.TRACK:
                    mission.transition(MissionState.SEARCH)
                payload_armed = _set_payload_arm(vehicle, runtime, False, payload_armed)
                vehicle.send_velocity(0.0, 0.0, 0.0, 10.0)
                runtime.events.emit(
                    "mission.command",
                    component="hardware_ibvs_strike",
                    data={
                        "altitude_m": alt,
                        "altitude_valid": altitude_valid,
                        "state": mission.state.value,
                        "payload": "SAFE",
                        "horizontal_error_px": None,
                        "command": {
                            "vx_mps": 0.0,
                            "vy_mps": 0.0,
                            "vz_mps": 0.0,
                            "yaw_rate_deg_s": 10.0,
                        },
                    },
                )

            cv2.imshow("Gercek Kamera - YOLOv8 IBVS", frame)
            if cv2.waitKey(1) & 0xFF == ord("q"):
                break

        return 0
    finally:
        try:
            _safe_shutdown(runtime, vehicle, mission)
            if camera is not None:
                camera.release()
        finally:
            try:
                cv2.destroyAllWindows()
            except Exception:
                pass
            runtime.close()


if __name__ == "__main__":
    raise SystemExit(main())
