# Autonomous Defense Systems

Research and engineering prototypes for autonomous perception, terminal guidance, and
counter-UAS (C-UAS) systems. The repository currently contains two independent projects
with separate hardware, software, and test procedures.

**Project page:** [yunus-kunduz.github.io/autonomous-defense-systems](https://yunus-kunduz.github.io/autonomous-defense-systems/)

> **Safety and scope**
>
> These projects are research/education prototypes, not certified or operational weapon
> systems. The UAV project uses an **inert training payload**; do not substitute live
> pyrotechnics or explosives. The helmet launcher uses a compressed CO₂ cartridge and can
> cause serious injury if discharged accidentally. Follow all local laws and airspace
> rules, use the documented Safe/Arm procedures, and never test near people, animals, or
> property. Hardware results must be validated on a bench with propellers/payloads removed
> before any field test.

---

## Projects

| Project | Purpose | Main hardware / stack |
| :--- | :--- | :--- |
| [01 — Autonomous IBVS UAV](01-autonomous-ibvs-uav/) | YOLOv8 target detection, MAVLink telemetry, image-based visual servoing (IBVS), terminal dive guidance, and a two-stage inert payload simulator. | Cube Orange+ / ArduPilot, Jetson Orin Nano, Python, OpenCV, pymavlink, Gazebo Harmonic SITL |
| [02 — Helmet C-UAS Net Launcher](02-helmet-cuas-net-launcher/) | Helmet-mounted detection of fast incoming drones using a global-shutter camera, looming-effect analysis, and VL53L1X range/time-to-collision gates; triggers a CO₂ net launcher. | Raspberry Pi Zero 2 W, Arducam global-shutter camera, VL53L1X, MG90S servo, Python, OpenCV |

---

## Repository layout

```text
autonomous-defense-systems/
├── 01-autonomous-ibvs-uav/
│   ├── assets/                  # SITL, Jetson HUD, and Mission Planner screenshots
│   ├── config/                  # ArduCopter parameter set and WSL configuration
│   ├── docs/                    # Architecture/math and preflight safety checklist
│   ├── hardware/                # Inert payload enclosure (SCAD) and assembly manual
│   ├── scripts/                 # Headless Gazebo launcher
│   ├── src/                     # SITL and hardware IBVS controllers
│   ├── README.md
│   └── requirements.txt
├── 02-helmet-cuas-net-launcher/
│   ├── assets/                  # Detector HUD and trigger-terminal screenshots
│   ├── hardware/                # Launcher enclosure (SCAD) and assembly manual
│   ├── src/                     # Looming-effect + ToF trigger controller
│   ├── README.md
│   └── requirements.txt
├── docs/                        # Static GitHub Pages landing page
├── CITATION.cff                 # Citation metadata (also shown in GitHub "Cite this repository")
├── LICENSE                      # MIT License
└── README.md                    # This file
```

---

## Quick start

### 1. Autonomous IBVS UAV (SITL)

Prerequisites: Ubuntu 22.04 (native or WSL2), ArduPilot SITL, Gazebo Harmonic, and Python 3.10+.

```bash
cd 01-autonomous-ibvs-uav
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
```

Then follow the three-terminal procedure in
[01-autonomous-ibvs-uav/README.md](01-autonomous-ibvs-uav/README.md):

1. Start the headless Gazebo physics server with `scripts/start_headless_sim.sh`.
2. Start ArduCopter SITL with `sim_vehicle.py`.
3. Run `python3 src/sim_ibvs_strike.py`.

Hardware deployment uses `src/hardware_ibvs_strike.py`; read the
[preflight and safety checklist](01-autonomous-ibvs-uav/docs/preflight_and_safety_checklist.md)
before connecting a flight battery or camera.

### 2. Helmet C-UAS Net Launcher

Desktop test (no Raspberry Pi hardware required):

```bash
cd 02-helmet-cuas-net-launcher
pip install opencv-python numpy
python3 src/helmet_cuas_detector.py
```

Raspberry Pi deployment:

```bash
cd 02-helmet-cuas-net-launcher
pip install -r requirements.txt
python3 src/helmet_cuas_detector.py
```

Before any powered test, remove the CO₂ cartridge and set the side-rail Safe/Arm switch
to **OFF**. See [02-helmet-cuas-net-launcher/README.md](02-helmet-cuas-net-launcher/README.md)
for the trigger logic, weight distribution, and hardware notes.

---

## Documentation

- [IBVS architecture and control math](01-autonomous-ibvs-uav/docs/architecture_and_math.md)
- [UAV preflight and safety checklist](01-autonomous-ibvs-uav/docs/preflight_and_safety_checklist.md)
- [UAV assembly and wiring manual](01-autonomous-ibvs-uav/hardware/Otonom_IHA_Baglanti_Semasi_ve_Montaj_Kilavuzu.docx)
- [Helmet launcher assembly and wiring manual](02-helmet-cuas-net-launcher/hardware/Kask_Ustu_Anti_Drone_Baglanti_Semasi_ve_Montaj_Kilavuzu.docx)
- [ArduCopter parameter set](01-autonomous-ibvs-uav/config/cube_orange_plus_kamikaze.param)

---

## Verification status and limitations

- The UAV pipeline is demonstrated in SITL with a synthetic perspective camera and
  MAVLink telemetry; it is not a substitute for flight-controller tuning or real sensor
  calibration.
- The helmet detector has a desktop simulation path and a Raspberry Pi path, but the ToF
  range gate, servo PWM endpoints, camera exposure, and Safe/Arm switch must be calibrated
  on the actual assembly.
- Hardware assembly drawings and CAD are prototypes. Verify fastener fit, center of
  gravity, cable strain relief, and fail-safe behavior before use.
- No field-qualified or independently safety-certified configuration is included in this
  repository.

## Citation

If you use this repository in academic or engineering work, citation metadata is provided
in [CITATION.cff](CITATION.cff).

## License

This project is licensed under the **MIT License**. See [LICENSE](LICENSE) for the
full text.

Copyright (c) 2026 Yunus Kunduz.
