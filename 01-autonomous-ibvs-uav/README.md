# Autonomous UAV Image-Based Visual Servoing (IBVS) Terminal Guidance System

An end-to-end autonomous target detection, tracking, and terminal dive guidance pipeline built on **ArduPilot**, **MAVLink**, **YOLOv8**, and **Image-Based Visual Servoing (IBVS)**. The architecture is validated in a Software-in-the-Loop (SITL) environment and designed for direct deployment on **CubePilot Cube Orange+** and **NVIDIA Jetson Orin Nano**, including a two-stage Safe/Arm inert training payload simulator.

---

## System Architecture & Visual Validation

| SITL 3D Perspective IBVS Lock & Strike | Mission Planner Autonomous Trajectory |
| :---: | :---: |
| ![SITL IBVS Strike](assets/sitl_ibvs_strike_hud.png) | ![Mission Planner Trajectory](assets/mission_planner_trajectory.png) |

| Jetson Orin Nano YOLOv8 HUD Test | ArduCopter SITL Autonomous Execution Log |
| :---: | :---: |
| ![Jetson HUD](assets/jetson_yolov8_hud_test.png) | ![SITL Log](assets/ardupilot_sitl_autonomous_log.png) |

---

## Repository Structure

```text
autonomous-ibvs-uav/
├── assets/                                                # Simulation and hardware test screenshots
├── config/
│   ├── .wslconfig                                         # WSL2 memory/CPU allocation config for Windows hosts
│   └── cube_orange_plus_kamikaze.param                    # Pre-configured ArduCopter parameters (MAVLink2, Failsafes, AUX1/2)
├── docs/
│   ├── architecture_and_math.md                           # Coordinate frames, pinhole projection, and IBVS control laws
│   └── preflight_and_safety_checklist.md                  # Mandatory bench and field safety verification checklist
├── hardware/
│   ├── inert_payload_enclosure.scad                       # Parametric 3D printable STL enclosure for inert CG & impact testing
│   └── Otonom_IHA_Baglanti_Semasi_ve_Montaj_Kilavuzu.docx # Avionics power distribution, pinout, and assembly manual
├── scripts/
│   └── start_headless_sim.sh                              # Headless Gazebo Harmonic physics server launcher
├── src/
│   ├── sim_ibvs_strike.py                                 # SITL telemetry + synthetic 3D perspective camera + IBVS controller
│   └── hardware_ibvs_strike.py                            # Edge-AI flight script with two-stage Safe/Arm payload trigger
├── .gitignore
├── README.md
└── requirements.txt
```

---

## Quick Start: SITL Simulation (3 Terminals)

### Prerequisites
- Ubuntu 22.04 (Native or WSL2) with **ArduPilot SITL** and **Gazebo Harmonic**
- Python 3.10+ (`pip install -r requirements.txt`)

### Execution Steps
1. **Terminal 1 — Launch Headless Gazebo Physics Engine:**
   ```bash
   chmod +x scripts/start_headless_sim.sh
   ./scripts/start_headless_sim.sh
   ```
2. **Terminal 2 — Start ArduCopter SITL:**
   ```bash
   cd ~/ardupilot/Tools/autotest
   ./sim_vehicle.py -v ArduCopter -f gazebo-iris --model JSON --out=127.0.0.1:14555
   ```
   *Wait until `EKF3 IMU0 is using GPS` appears.*
3. **Terminal 3 — Run IBVS Visual Guidance Controller:**
   ```bash
   python3 src/sim_ibvs_strike.py
   ```

---

## Inert Training Payload & Two-Stage Safe/Arm Architecture

For safe field validation of center-of-gravity (CG) dynamics and terminal impact accuracy without pyrotechnics:
- **3D Enclosure (`hardware/inert_payload_enclosure.scad`):** Mounts to the `30.5x30.5 mm` bottom frame holes, housing an inert ballast chamber (`550g–700g`) and a nose-mounted roller micro limit switch.
- **Stage 1 — Software Arming (`AUX OUT 1` / Servo 9):** `src/hardware_ibvs_strike.py` keeps the RC PWM switch locked (`1100 µs` Safe) until terminal dive criteria (`alt <= 5.0m` and target centered) are met (`1900 µs` Armed).
- **Stage 2 — Hardware Impact & Logging (`AUX OUT 2` / GPIO 51):** Physical nose contact closes the micro switch circuit, activating the buzzer/strobe indicator and logging the exact impact timestamp and GPS coordinates (`BTN` message) to the Cube Orange+ DataFlash log via a `10kΩ / 3.3kΩ` voltage divider.

---

## Hardware Deployment Roadmap (Cube Orange+ & Jetson Orin Nano)

1. **Avionics & Payload Assembly:** Follow `hardware/Otonom_IHA_Baglanti_Semasi_ve_Montaj_Kilavuzu.docx` for Clean/Dirty power isolation (Matek BEC12S-PRO set to `12.0V`), cross-wired `TELEM2` (`TX <-> RX`, `GND` only), and `AUX1/AUX2` payload wiring.
2. **Autopilot Configuration:** Load `config/cube_orange_plus_kamikaze.param` onto the Cube Orange+ via Mission Planner and perform accelerometer, compass, and ESC calibrations.
3. **Edge-AI Setup:** Install JetPack, Ultralytics YOLOv8 (with TensorRT acceleration), and `pymavlink` on the Jetson Orin Nano NVMe SSD.
4. **Bench & Field Testing:** Complete all items in `docs/preflight_and_safety_checklist.md` (propellers removed) before executing `python3 src/hardware_ibvs_strike.py` outdoors.