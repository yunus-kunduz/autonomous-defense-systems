import math
import time

import cv2
import numpy as np
from ibvs_uav.core.geometry import body_frame_offsets, project_target
from ibvs_uav.core.guidance import GuidanceConfig, is_terminal, scan_command, tracking_command
from ibvs_uav.core.state import MissionState, MissionStateMachine
from pymavlink import mavutil

GUIDANCE = GuidanceConfig()

# ArduPilot SITL Bağlantısı
master = mavutil.mavlink_connection("udp:127.0.0.1:14555")
master.wait_heartbeat()
master.mav.request_data_stream_send(
    master.target_system, master.target_component, mavutil.mavlink.MAV_DATA_STREAM_ALL, 20, 1
)
print("[BAŞARILI] SITL Telemetri ve 3B Perspektif Kamera Aktif!")


def get_state():
    pos, att = None, None
    while True:
        m = master.recv_match(blocking=False)
        if not m:
            break
        if m.get_type() == "LOCAL_POSITION_NED":
            pos = m
        elif m.get_type() == "ATTITUDE":
            att = m
    return pos, att


def send_vel(vx, vy, vz, yaw_rate):
    master.mav.set_position_target_local_ned_send(
        0,
        master.target_system,
        master.target_component,
        mavutil.mavlink.MAV_FRAME_BODY_NED,
        0b0000011111000111,
        0,
        0,
        0,
        vx,
        vy,
        vz,
        0,
        0,
        0,
        0,
        math.radians(yaw_rate),
    )


# Kalkış Prosedürü
master.set_mode("GUIDED")
time.sleep(1)
master.mav.command_long_send(
    master.target_system,
    master.target_component,
    mavutil.mavlink.MAV_CMD_COMPONENT_ARM_DISARM,
    0,
    1,
    0,
    0,
    0,
    0,
    0,
    0,
)
master.motors_armed_wait()
print("[ARMED] 25 metreye kalkış yapılıyor...")
master.mav.command_long_send(
    master.target_system,
    master.target_component,
    mavutil.mavlink.MAV_CMD_NAV_TAKEOFF,
    0,
    0,
    0,
    0,
    0,
    0,
    0,
    25.0,
)

# İrtifa 22m üzerine çıkana kadar bekle
while True:
    p, _ = get_state()
    if p and -p.z >= 22.0:
        break
    time.sleep(0.2)

# Hedef Dünya Koordinatları (Kuzey: +70m, Doğu: +25m)
TX, TY = 70.0, 25.0
nx, ny, alt, yaw = 0.0, 0.0, 25.0, 0.0
mission = MissionStateMachine(MissionState.TAKEOFF)
mission.transition(MissionState.SEARCH)

while True:
    pos, att = get_state()
    if pos:
        nx, ny, alt = pos.x, pos.y, -pos.z
    if att:
        yaw = att.yaw

    dx, dy = TX - nx, TY - ny
    bx, by = body_frame_offsets(dx, dy, yaw)
    projection = project_target(bx, by, alt)
    dist = projection.distance_m if projection else math.hypot(bx, by)

    # Sentetik 3B Perspektif Kamera Görüntüsü
    frame = np.full((480, 640, 3), (45, 75, 45), dtype=np.uint8)
    cv2.rectangle(frame, (0, 0), (640, 200), (180, 130, 80), -1)

    u, v, sz = -1, -1, 20
    if projection:
        u, v, sz = int(projection.u), int(projection.v), projection.size_px
        if 0 <= u < 640 and 0 <= v < 480:
            cv2.rectangle(frame, (u - sz, v - sz // 2), (u + sz, v + sz // 2), (30, 30, 210), -1)

    # Nişangah ve IBVS Güdüm Döngüsü
    cv2.circle(frame, (320, 240), 35, (255, 255, 0), 1)
    if projection and projection.in_frame:
        command = tracking_command(projection, GUIDANCE)
        send_vel(command.vx_mps, command.vy_mps, command.vz_mps, command.yaw_rate_deg_s)
        if mission.state is MissionState.SEARCH:
            mission.transition(MissionState.TRACK)
        cv2.rectangle(
            frame, (u - sz - 5, v - sz - 5), (u + sz + 5, v + sz // 2 + 5), (0, 0, 255), 2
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
        if is_terminal(alt, dist, GUIDANCE):
            mission.transition(MissionState.TERMINAL)
            cv2.putText(
                frame, "VURUS BASARILI!", (160, 240), cv2.FONT_HERSHEY_SIMPLEX, 1.1, (0, 255, 0), 3
            )
            cv2.imshow("Gazebo 3B Kamera", frame)
            cv2.waitKey(3000)
            break
    else:
        if mission.state is MissionState.TRACK:
            mission.transition(MissionState.SEARCH)
        command = scan_command(GUIDANCE)
        send_vel(command.vx_mps, command.vy_mps, command.vz_mps, command.yaw_rate_deg_s)
        cv2.putText(
            frame,
            f"TARAMA | Alt: {alt:.1f}m",
            (15, 30),
            cv2.FONT_HERSHEY_SIMPLEX,
            0.65,
            (0, 255, 255),
            2,
        )

    cv2.imshow("Gazebo 3B Kamera", frame)
    if cv2.waitKey(30) & 0xFF == ord("q"):
        break

if mission.can_transition(MissionState.RTL):
    mission.transition(MissionState.RTL)

cv2.destroyAllWindows()
master.set_mode("RTL")
