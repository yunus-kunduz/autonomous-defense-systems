"""Helmet C-UAS detector entry point.

The pure geometry, looming, distance, trigger, and state logic lives in
:mod:`helmet_cuas.core`; this file owns OpenCV, the ToF sensor, the GPIO servo, and the
runtime/event wiring. Desktop mode is a synthetic software test, not field evidence.
"""

from __future__ import annotations

import time
from typing import Any

import cv2
from helmet_cuas.core.distance import DistanceConfig, DistanceTracker
from helmet_cuas.core.looming import LoomingConfig, LoomingTracker
from helmet_cuas.core.state import LauncherState, LauncherStateMachine
from helmet_cuas.core.trigger import TriggerConfig, TriggerInputs, evaluate_trigger
from helmet_cuas.hardware_io import OpenCVCamera, RPiServoLauncher, VL53L1XRangeSource
from helmet_cuas.runtime import EventLevel, EvidenceLevel, RuntimeSession

try:
    import adafruit_vl53l1x  # type: ignore
    import board  # type: ignore
    import busio  # type: ignore
    import RPi.GPIO as GPIO  # type: ignore

    HARDWARE_MODE = True
except ImportError:
    HARDWARE_MODE = False
    print(
        "[UYARI] RPi donanım kütüphaneleri bulunamadı. Masaüstü TEST/SIMÜLASYON modunda çalışılıyor."
    )

# --- SİSTEM PARAMETRELERİ ---
CAMERA_ID = 0
FRAME_W, FRAME_H = 320, 240
TARGET_FPS = 120
WARMUP_SECONDS = 1.5  # Kamera auto-exposure oturma süresi (erken tetiklemeyi önler)

SERVO_PIN = 18
# 50 Hz PWM: 2.5% = 0.5 ms, 7.5% = 1.5 ms. Verify both endpoints on the
# actual MG90S/valve linkage before connecting the CO2 cartridge.
SERVO_SAFE_DUTY = 2.5
SERVO_FIRE_DUTY = 7.5

MIN_TRIGGER_DIST_M = 0.40
MAX_TRIGGER_DIST_M = 3.80
MIN_CONTOUR_AREA = 350
MAX_DRONE_AREA = int(
    FRAME_W * FRAME_H * 0.28
)  # Kadrajın %28'inden büyük nesneler (insan vb.) elenir
LOOMING_RATIO_THRESH = 1.32
MIN_CLOSING_SPEED_MPS = 6.0  # Yürüyen insan (~1.5 m/s) elenir; yalnızca yüksek hızlı hedef tetikler
MAX_TTC_SECONDS = 0.35  # Çarpışmaya kalan süre üst sınırı (docx ile uyumlu)
TOF_STALE_SECONDS = 0.30  # ToF verisi bu süreden eskiyse tetikleme kilidi devreye girer
CENTER_ROI_RATIO = 0.65

TRIGGER_CONFIG = TriggerConfig(
    min_distance_m=MIN_TRIGGER_DIST_M,
    max_distance_m=MAX_TRIGGER_DIST_M,
    min_closing_speed_mps=MIN_CLOSING_SPEED_MPS,
    max_ttc_s=MAX_TTC_SECONDS,
)
LOOMING_CONFIG = LoomingConfig(
    window_frames=4,
    growth_ratio=LOOMING_RATIO_THRESH,
    min_area_px=MIN_CONTOUR_AREA,
    max_area_px=MAX_DRONE_AREA,
)


class HelmetCUASController:
    def __init__(self) -> None:
        self.launcher = LauncherStateMachine(LauncherState.SAFE)
        self.looming = LoomingTracker(LOOMING_CONFIG)
        self.distance = DistanceTracker(
            DistanceConfig(history_size=5, stale_after_s=TOF_STALE_SECONDS)
        )
        self.pwm: Any | None = None
        self.tof: Any | None = None
        self.range_source: VL53L1XRangeSource | None = None
        self.launcher_actuator: RPiServoLauncher | None = None

        if HARDWARE_MODE:
            # Partially initialized GPIO/PWM resources must not leak when a later
            # hardware step (I2C or ToF) fails: main only cleans up a constructed
            # controller, not a failed constructor.
            try:
                GPIO.setmode(GPIO.BCM)
                GPIO.setup(SERVO_PIN, GPIO.OUT)
                self.pwm = GPIO.PWM(SERVO_PIN, 50)
                self.pwm.start(SERVO_SAFE_DUTY)
                time.sleep(0.3)
                self.pwm.ChangeDutyCycle(0)
                self.launcher_actuator = RPiServoLauncher(
                    self.pwm,
                    safe_duty=SERVO_SAFE_DUTY,
                    fire_duty=SERVO_FIRE_DUTY,
                )

                i2c = busio.I2C(board.SCL, board.SDA)
                self.tof = adafruit_vl53l1x.VL53L1X(i2c)
                self.tof.distance_mode = 2
                self.tof.timing_budget = 33
                self.tof.start_ranging()
                self.range_source = VL53L1XRangeSource(self.tof)
                print("[DONANIM] VL53L1X ToF ve MG90S Servo (SAFE) başlatıldı.")
            except BaseException:
                try:
                    self.cleanup()
                except Exception:
                    # Keep the original initialization failure visible.
                    pass
                raise

    @property
    def fired(self) -> bool:
        return self.launcher.fired

    def get_distance_m(self) -> float | None:
        if self.range_source is not None:
            return self.range_source.poll(time.time())
        # Masaüstü simülasyonda yaklaşma hızı testi için yapay 12 m/s yaklaşma üretir
        return max(0.8, 3.8 - ((time.time() * 12.0) % 3.2))

    def trigger_net_launcher(self) -> None:
        if not self.launcher.fire():
            return
        print(
            "\n[!!! TETİKLENDİ !!!] YÜKSEK HIZLI DRONE TEHDİDİ DOĞRULANDI -> CO2 AĞ FIRLATILIYOR!"
        )

        pulse_complete = False
        try:
            if self.launcher_actuator is not None:
                pulse_complete = self.launcher_actuator.pulse()
            else:
                pulse_complete = True
        finally:
            if pulse_complete:
                if self.launcher.state is LauncherState.FIRING:
                    self.launcher.mark_fired()
            else:
                self.launcher.fault()

    def cleanup(self) -> None:
        try:
            if self.launcher_actuator is not None:
                self.launcher_actuator.close()
            elif self.pwm is not None:
                self.pwm.ChangeDutyCycle(SERVO_SAFE_DUTY)
                time.sleep(0.2)
                self.pwm.stop()
        finally:
            try:
                if self.range_source is not None:
                    self.range_source.close()
            finally:
                if HARDWARE_MODE:
                    GPIO.cleanup()


def main() -> int:
    runtime = RuntimeSession.create(
        "HELMET",
        scenario_id="helmet-detector",
        evidence_level=EvidenceLevel.BENCH if HARDWARE_MODE else EvidenceLevel.REPLAY,
    )
    cuas: HelmetCUASController | None = None
    camera: OpenCVCamera | None = None
    try:
        if runtime.event_path is not None:
            print(f"[RUNTIME] JSONL events: {runtime.event_path}")
        else:
            print("[RUNTIME] JSONL sink disabled; set HELMET_EVENT_LOG for durable evidence.")
        cuas = HelmetCUASController()
        camera = OpenCVCamera.open(
            CAMERA_ID,
            width=FRAME_W,
            height=FRAME_H,
            fps=TARGET_FPS,
        )
        runtime.events.emit(
            "entrypoint.start",
            component="helmet_cuas_detector",
            data={
                "hardware_mode": HARDWARE_MODE,
                "camera_id": CAMERA_ID,
                "frame_width": FRAME_W,
                "frame_height": FRAME_H,
            },
        )

        bg_sub = cv2.createBackgroundSubtractorMOG2(
            history=40, varThreshold=36, detectShadows=False
        )
        kernel = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (3, 3))

        roi_x1 = int(FRAME_W * (1 - CENTER_ROI_RATIO) / 2)
        roi_x2 = int(FRAME_W * (1 + CENTER_ROI_RATIO) / 2)
        roi_y1 = int(FRAME_H * (1 - CENTER_ROI_RATIO) / 2)
        roi_y2 = int(FRAME_H * (1 + CENTER_ROI_RATIO) / 2)

        start_time = time.time()
        last_dist = 9.99
        closing_speed = 0.0
        last_event_s = 0.0
        warmup_announced = False
        had_target = False
        runtime.supervisor.heartbeat()
        print("[SİSTEM] Kamera ısınma süreci (1.5 sn)...")

        while camera.is_opened:
            frame = camera.read()
            if frame is None:
                break

            # The camera/UI can block; check freshness before any CV or actuator work.
            if not runtime.supervisor.is_ok():
                runtime.events.emit(
                    "cuas.safe",
                    component="helmet_cuas_detector",
                    level=EventLevel.WARNING,
                    data={
                        "reason": runtime.supervisor.state.value,
                        "detail": runtime.supervisor.reason,
                    },
                )
                break
            runtime.supervisor.heartbeat()

            now = time.time()
            elapsed = now - start_time
            distance = cuas.get_distance_m()
            cuas.distance.update(distance, now)
            snapshot = cuas.distance.snapshot(now)
            last_dist = snapshot.distance_m if snapshot.distance_m is not None else 9.99
            closing_speed = snapshot.closing_speed_mps

            gray = cv2.cvtColor(frame, cv2.COLOR_BGR2GRAY)
            fg_mask = bg_sub.apply(gray)
            fg_mask = cv2.morphologyEx(fg_mask, cv2.MORPH_OPEN, kernel)

            # Isınma süresi dolmadan tetikleme mekanizması kilitlidir
            if elapsed < WARMUP_SECONDS:
                if not warmup_announced:
                    runtime.events.emit(
                        "cuas.warmup",
                        component="helmet_cuas_detector",
                        data={"warmup_seconds": WARMUP_SECONDS},
                    )
                    warmup_announced = True
                cv2.putText(
                    frame, "WARMING UP...", (8, 18), cv2.FONT_HERSHEY_SIMPLEX, 0.5, (0, 255, 255), 1
                )
                if not HARDWARE_MODE:
                    cv2.imshow("Helmet C-UAS Detector", frame)
                    cv2.waitKey(1)
                continue

            contours, _ = cv2.findContours(fg_mask, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
            best_box = None
            max_area = 0

            for cnt in contours:
                area = cv2.contourArea(cnt)
                # 1. Çok küçük gürültüleri ve insan gibi çok büyük kütleleri ele
                if area < MIN_CONTOUR_AREA or area > MAX_DRONE_AREA:
                    continue

                x, y, w, h = cv2.boundingRect(cnt)
                aspect_ratio = w / float(max(1, h))
                # 2. Dikey insan silüetlerini ele (Drone yatay/kareye yakındır: 0.75 <= w/h <= 3.5)
                if aspect_ratio < 0.75 or aspect_ratio > 3.5:
                    continue

                cx, cy = x + w // 2, y + h // 2
                if roi_x1 <= cx <= roi_x2 and roi_y1 <= cy <= roi_y2:
                    if area > max_area:
                        max_area = area
                        best_box = (x, y, w, h, area)

            if best_box:
                if not had_target:
                    runtime.events.emit(
                        "cuas.target-acquired",
                        component="helmet_cuas_detector",
                        data={"area_px": best_box[4], "distance_m": last_dist},
                    )
                    had_target = True
                x, y, w, h, area = best_box
                is_approaching = False if cuas.fired else cuas.looming.update(area)

                # 4 KOŞULLU TETİKLEME: Yatay Drone Silüeti + Looming + ToF Menzil + Yüksek Hız (>= 6 m/s)
                if not cuas.fired:
                    decision = evaluate_trigger(
                        TriggerInputs(
                            looming=is_approaching,
                            fired=cuas.fired,
                            distance=snapshot,
                        ),
                        TRIGGER_CONFIG,
                    )
                    if decision.fire:
                        # Re-check after CV work and immediately before the actuator.
                        if not runtime.supervisor.is_ok():
                            runtime.events.emit(
                                "cuas.safe",
                                component="helmet_cuas_detector",
                                level=EventLevel.WARNING,
                                data={
                                    "reason": runtime.supervisor.state.value,
                                    "detail": runtime.supervisor.reason,
                                },
                            )
                            break
                        cuas.trigger_net_launcher()
                        runtime.events.emit(
                            "cuas.fire",
                            component="helmet_cuas_detector",
                            level=EventLevel.WARNING,
                            data={
                                "distance_m": last_dist,
                                "closing_speed_mps": closing_speed,
                                "looming": is_approaching,
                                "fired": cuas.fired,
                                "launcher_state": cuas.launcher.state.value,
                            },
                        )
                        if cuas.launcher.state is LauncherState.FAULT:
                            runtime.events.emit(
                                "cuas.launcher-fault",
                                component="helmet_cuas_detector",
                                level=EventLevel.ERROR,
                                data={"reason": "servo pulse did not complete"},
                            )

                color = (0, 0, 255) if is_approaching else (0, 255, 255)
                cv2.rectangle(frame, (x, y), (x + w, y + h), color, 2)
            else:
                # Hedef kaybolduğunda eski alan/mesafe geçmişiyle yanlış tetikleme
                # yapılmasını engelle.
                if had_target:
                    runtime.events.emit(
                        "cuas.target-lost",
                        component="helmet_cuas_detector",
                        data={"distance_m": last_dist},
                    )
                    had_target = False
                cuas.looming.reset()
                cuas.distance.clear()

            status = "FIRED (LOCKED)" if cuas.fired else "ARMED - SCANNING"
            cv2.rectangle(frame, (roi_x1, roi_y1), (roi_x2, roi_y2), (255, 180, 0), 1)
            cv2.putText(
                frame,
                f"D:{last_dist:.2f}m | V:{closing_speed:.1f}m/s | {status}",
                (6, 18),
                cv2.FONT_HERSHEY_SIMPLEX,
                0.44,
                (0, 255, 0),
                1,
            )

            if now - last_event_s >= 0.5:
                runtime.events.emit(
                    "cuas.tick",
                    component="helmet_cuas_detector",
                    data={
                        "distance_m": last_dist,
                        "closing_speed_mps": closing_speed,
                        "fired": cuas.fired,
                        "launcher_state": cuas.launcher.state.value,
                        "has_target": best_box is not None,
                    },
                )
                last_event_s = now

            if not HARDWARE_MODE:
                cv2.imshow("Helmet C-UAS Detector", frame)
                if cv2.waitKey(1) & 0xFF == ord("q"):
                    break

        return 0
    finally:
        try:
            if cuas is not None:
                cuas.cleanup()
        finally:
            try:
                if camera is not None:
                    camera.release()
            finally:
                try:
                    # opencv-python-headless (Raspberry Pi deployment) has no HighGUI.
                    if not HARDWARE_MODE:
                        cv2.destroyAllWindows()
                finally:
                    try:
                        runtime.events.emit(
                            "cuas.end",
                            component="helmet_cuas_detector",
                            data={
                                "launcher_state": (
                                    cuas.launcher.state.value if cuas is not None else "UNKNOWN"
                                ),
                                "fired": cuas.fired if cuas is not None else False,
                            },
                        )
                    finally:
                        runtime.close()


if __name__ == "__main__":
    raise SystemExit(main())
