import math

import cv2
from ibvs_uav.core.geometry import CENTER_U, CENTER_V, Projection
from ibvs_uav.core.guidance import GuidanceConfig, tracking_command
from ibvs_uav.core.payload import PayloadPolicy, PayloadState
from ibvs_uav.core.state import MissionState, MissionStateMachine
from pymavlink import mavutil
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
# None forces the initial SAFE PWM command to be sent after the link is up.
payload_armed = None

master = mavutil.mavlink_connection(CONNECTION_STR, baud=BAUD_RATE)
master.wait_heartbeat()
print("[DONANIM] Uçuş kontrol kartına bağlanıldı!")
mission = MissionStateMachine(MissionState.SEARCH)

model = YOLO("yolov8n.pt")
cap = cv2.VideoCapture(CAMERA_ID)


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


def set_payload_arm(arm_state):
    global payload_armed
    if payload_armed == arm_state:
        return
    pwm_val = PWM_ARMED if arm_state else PWM_SAFE
    master.mav.command_long_send(
        master.target_system,
        master.target_component,
        mavutil.mavlink.MAV_CMD_DO_SET_SERVO,
        0,
        PAYLOAD_SERVO_CH,
        pwm_val,
        0,
        0,
        0,
        0,
        0,
    )
    payload_armed = arm_state
    state_str = "ARMED (KURULDU)" if arm_state else "SAFE (KILITLI)"
    print(f"[FAYDALI YUK] Durum degisti: {state_str}")


def get_alt():
    msg = master.recv_match(type="GLOBAL_POSITION_INT", blocking=False)
    return (msg.relative_alt / 1000.0) if msg else None


# Başlangıçta faydalı yükü güvenli konuma al
set_payload_arm(False)

try:
    while cap.isOpened():
        ret, frame = cap.read()
        if not ret:
            break
        h, w, _ = frame.shape
        raw_alt = get_alt()
        altitude_valid = raw_alt is not None
        # Do not treat 0 m as a missing sample; keep the payload SAFE until
        # a valid altitude estimate arrives.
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
            send_vel(
                command.vx_mps,
                command.vy_mps,
                command.vz_mps,
                command.yaw_rate_deg_s,
            )
            err_x = center_x - (w / 2.0)
            if mission.state is MissionState.SEARCH:
                mission.transition(MissionState.TRACK)

            # Terminal dalış irtifasına girildiğinde ve hedef merkeze yakınken devreyi kur.
            desired = PAYLOAD_POLICY.desired_state(
                alt,
                err_x,
                has_target=True,
                altitude_valid=altitude_valid,
            )
            set_payload_arm(desired is PayloadState.ARMED)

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

            if alt <= 1.5:
                if mission.can_transition(MissionState.TERMINAL):
                    mission.transition(MissionState.TERMINAL)
                print("[HEDEF] Terminal vurus irtifasina ulasildi.")
                break
        else:
            # Hedef kaybolursa faydalı yükü anında SAFE moda kilitle ve taramaya dön
            if mission.state is MissionState.TRACK:
                mission.transition(MissionState.SEARCH)
            set_payload_arm(False)
            send_vel(0.0, 0.0, 0.0, 10.0)

        cv2.imshow("Gercek Kamera - YOLOv8 IBVS", frame)
        if cv2.waitKey(1) & 0xFF == ord("q"):
            break
finally:
    # Program kapansa veya hata verse bile çıkarken mutlaka SAFE moda al
    if mission.can_transition(MissionState.RTL):
        mission.transition(MissionState.RTL)
    set_payload_arm(False)
    cap.release()
    cv2.destroyAllWindows()
    master.set_mode("RTL")
