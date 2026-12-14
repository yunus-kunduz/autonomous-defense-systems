import time
import cv2
import numpy as np

try:
    import board  # type: ignore
    import busio  # type: ignore
    import adafruit_vl53l1x  # type: ignore
    import RPi.GPIO as GPIO  # type: ignore
    HARDWARE_MODE = True
except ImportError:
    HARDWARE_MODE = False
    print("[UYARI] RPi donanım kütüphaneleri bulunamadı. Masaüstü TEST/SIMÜLASYON modunda çalışılıyor.")

# --- SİSTEM PARAMETRELERİ ---
CAMERA_ID = 0
FRAME_W, FRAME_H = 320, 240
TARGET_FPS = 120
WARMUP_SECONDS = 1.5                 # Kamera auto-exposure oturma süresi (erken tetiklemeyi önler)

SERVO_PIN = 18
# 50 Hz PWM: 2.5% = 0.5 ms, 7.5% = 1.5 ms. Verify both endpoints on the
# actual MG90S/valve linkage before connecting the CO2 cartridge.
SERVO_SAFE_DUTY = 2.5
SERVO_FIRE_DUTY = 7.5

MIN_TRIGGER_DIST_M = 0.40
MAX_TRIGGER_DIST_M = 3.80
MIN_CONTOUR_AREA = 350
MAX_DRONE_AREA = int(FRAME_W * FRAME_H * 0.28)  # Kadrajın %28'inden büyük nesneler (insan vb.) elenir
LOOMING_RATIO_THRESH = 1.32
MIN_CLOSING_SPEED_MPS = 6.0          # Yürüyen insan (~1.5 m/s) elenir; yalnızca yüksek hızlı hedef tetikler
MAX_TTC_SECONDS = 0.35               # Çarpışmaya kalan süre üst sınırı (docx ile uyumlu)
TOF_STALE_SECONDS = 0.30             # ToF verisi bu süreden eskiyse tetikleme kilidi devreye girer
CENTER_ROI_RATIO = 0.65

class HelmetCUASController:
    def __init__(self):
        self.fired = False
        self.area_history = []
        self.dist_history = []       # (zaman_damgası, mesafe_m) çiftleri
        self.pwm = None
        self.tof = None

        if HARDWARE_MODE:
            GPIO.setmode(GPIO.BCM)
            GPIO.setup(SERVO_PIN, GPIO.OUT)
            self.pwm = GPIO.PWM(SERVO_PIN, 50)
            self.pwm.start(SERVO_SAFE_DUTY)
            time.sleep(0.3)
            self.pwm.ChangeDutyCycle(0)

            i2c = busio.I2C(board.SCL, board.SDA)
            self.tof = adafruit_vl53l1x.VL53L1X(i2c)
            self.tof.distance_mode = 2
            self.tof.timing_budget = 33
            self.tof.start_ranging()
            print("[DONANIM] VL53L1X ToF ve MG90S Servo (SAFE) başlatıldı.")

    def get_distance_m(self):
        if HARDWARE_MODE and self.tof is not None:
            if self.tof.data_ready:
                dist_cm = self.tof.distance
                self.tof.clear_interrupt()
                if dist_cm is not None and dist_cm > 0:
                    return dist_cm / 100.0
            return None
        # Masaüstü simülasyonda yaklaşma hızı testi için yapay 12 m/s yaklaşma üretir
        return max(0.8, 3.8 - ((time.time() * 12.0) % 3.2))

    def estimate_closing_speed(self, current_dist):
        now = time.time()
        self.dist_history.append((now, current_dist))
        if len(self.dist_history) > 5:
            self.dist_history.pop(0)
        if len(self.dist_history) < 2:
            return 0.0
        dt = self.dist_history[-1][0] - self.dist_history[0][0]
        if dt <= 0.01:
            return 0.0
        # Mesafe azalıyorsa hız pozitiftir (m/s)
        return (self.dist_history[0][1] - self.dist_history[-1][1]) / dt

    def trigger_net_launcher(self):
        if self.fired:
            return
        self.fired = True
        print("\n[!!! TETİKLENDİ !!!] YÜKSEK HIZLI DRONE TEHDİDİ DOĞRULANDI -> CO2 AĞ FIRLATILIYOR!")

        if HARDWARE_MODE and self.pwm is not None:
            self.pwm.ChangeDutyCycle(SERVO_FIRE_DUTY)
            time.sleep(0.25)
            self.pwm.ChangeDutyCycle(SERVO_SAFE_DUTY)
            time.sleep(0.25)
            self.pwm.ChangeDutyCycle(0)

    def cleanup(self):
        if HARDWARE_MODE:
            if self.tof is not None:
                self.tof.stop_ranging()
            if self.pwm is not None:
                self.pwm.ChangeDutyCycle(SERVO_SAFE_DUTY)
                time.sleep(0.2)
                self.pwm.stop()
            GPIO.cleanup()

def main():
    cuas = HelmetCUASController()
    cap = cv2.VideoCapture(CAMERA_ID)
    cap.set(cv2.CAP_PROP_FRAME_WIDTH, FRAME_W)
    cap.set(cv2.CAP_PROP_FRAME_HEIGHT, FRAME_H)
    cap.set(cv2.CAP_PROP_FPS, TARGET_FPS)

    bg_sub = cv2.createBackgroundSubtractorMOG2(history=40, varThreshold=36, detectShadows=False)
    kernel = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (3, 3))

    roi_x1 = int(FRAME_W * (1 - CENTER_ROI_RATIO) / 2)
    roi_x2 = int(FRAME_W * (1 + CENTER_ROI_RATIO) / 2)
    roi_y1 = int(FRAME_H * (1 - CENTER_ROI_RATIO) / 2)
    roi_y2 = int(FRAME_H * (1 + CENTER_ROI_RATIO) / 2)

    start_time = time.time()
    last_dist = 9.99
    last_dist_time = 0.0
    closing_speed = 0.0
    print("[SİSTEM] Kamera ısınma süreci (1.5 sn)...")

    try:
        while cap.isOpened():
            ret, frame = cap.read()
            if not ret:
                break

            now = time.time()
            elapsed = now - start_time
            dist = cuas.get_distance_m()
            if dist is not None:
                last_dist = dist
                last_dist_time = now
                closing_speed = cuas.estimate_closing_speed(last_dist)

            # Eski ToF okumasıyla tetikleme yapılmasını engelle.
            dist_fresh = (now - last_dist_time) <= TOF_STALE_SECONDS
            if not dist_fresh:
                closing_speed = 0.0
                cuas.dist_history.clear()

            gray = cv2.cvtColor(frame, cv2.COLOR_BGR2GRAY)
            fg_mask = bg_sub.apply(gray)
            fg_mask = cv2.morphologyEx(fg_mask, cv2.MORPH_OPEN, kernel)

            # Isınma süresi dolmadan tetikleme mekanizması kilitlidir
            if elapsed < WARMUP_SECONDS:
                cv2.putText(frame, "WARMING UP...", (8, 18), cv2.FONT_HERSHEY_SIMPLEX, 0.5, (0, 255, 255), 1)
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

            if best_box and not cuas.fired:
                x, y, w, h, area = best_box
                cuas.area_history.append(area)
                if len(cuas.area_history) > 4:
                    cuas.area_history.pop(0)

                is_approaching = False
                if len(cuas.area_history) == 4:
                    growth_ratio = cuas.area_history[-1] / max(1.0, cuas.area_history[0])
                    if growth_ratio >= LOOMING_RATIO_THRESH:
                        is_approaching = True

                # 4 KOŞULLU TETİKLEME: Yatay Drone Silüeti + Looming + ToF Menzil + Yüksek Hız (>= 6 m/s)
                if (is_approaching
                        and dist_fresh
                        and (MIN_TRIGGER_DIST_M <= last_dist <= MAX_TRIGGER_DIST_M)
                        and (closing_speed >= MIN_CLOSING_SPEED_MPS)
                        and (last_dist / closing_speed <= MAX_TTC_SECONDS)):
                    cuas.trigger_net_launcher()

                color = (0, 0, 255) if is_approaching else (0, 255, 255)
                cv2.rectangle(frame, (x, y), (x + w, y + h), color, 2)
            else:
                # Hedef kaybolduğunda eski alan geçmişiyle yanlış looming
                # tetiklemesi yapılmasını engelle.
                cuas.area_history.clear()

            status = "FIRED (LOCKED)" if cuas.fired else "ARMED - SCANNING"
            cv2.rectangle(frame, (roi_x1, roi_y1), (roi_x2, roi_y2), (255, 180, 0), 1)
            cv2.putText(frame, f"D:{last_dist:.2f}m | V:{closing_speed:.1f}m/s | {status}", (6, 18),
                        cv2.FONT_HERSHEY_SIMPLEX, 0.44, (0, 255, 0), 1)

            if not HARDWARE_MODE:
                cv2.imshow("Helmet C-UAS Detector", frame)
                if cv2.waitKey(1) & 0xFF == ord('q'):
                    break

    finally:
        cuas.cleanup()
        cap.release()
        # opencv-python-headless (Raspberry Pi deployment) has no HighGUI.
        if not HARDWARE_MODE:
            cv2.destroyAllWindows()

if __name__ == "__main__":
    main()
