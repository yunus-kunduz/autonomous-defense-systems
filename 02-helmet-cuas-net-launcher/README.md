# Helmet-Mounted Autonomous C-UAS Net Launcher System

A self-contained, helmet-mounted active protection (Counter-UAS) prototype designed to detect high-speed incoming FPV/loitering drone threats in the terminal phase and deploy a **1.5m × 1.5m Kevlar capture net** via a **$CO_2$ pneumatic launcher** before impact.

---

## System Architecture & Weight Distribution

To preserve neck ergonomics and center-of-gravity (CG) balance, the hardware is distributed across three helmet zones:

| Helmet Zone | Target Mass | Integrated Subsystems |
| :--- | :---: | :--- |
| **Front NVG Shroud Mount** | ~260 g | Arducam 120fps Global Shutter Camera, Pololu VL53L1X ToF Sensor, MG90S Metal-Gear Micro Servo, 16g Threaded $CO_2$ Cartridge + Push-Type Valve, and 4× 12mm Aluminum Barrels (`15°` outward spread). |
| **Side ARC Rail** | ~45 g | Picatinny Rail Adapter with physical `KN3(B)-2A` Safe/Arm Toggle Switch (hardware power cut-off). |
| **Rear Counterweight Box** | ~280 g | `3S 11.1V 1000mAh` LiPo Battery, `5V 3A` UBEC Regulator, and **Raspberry Pi Zero 2 W** Edge-AI Controller. |

---

## Repository Structure

```text
helmet-cuas-net-launcher/
├── assets/                                                          # HUD and trigger-terminal validation screenshots
├── hardware/
│   ├── Kask_Ustu_Anti_Drone_Baglanti_Semasi_ve_Montaj_Kilavuzu.docx # Pinout, pneumatic schematic & BOM manual
│   └── kask_anti_drone_launcher.scad                               # Parametric 3D STL CAD for NVG mount & counterweight box
├── src/
│   └── helmet_cuas_detector.py                                     # 120 FPS Looming-Effect + VL53L1X ToF trigger controller
├── README.md
└── requirements.txt
```

---

## Trigger Logic (Multi-Stage Verification)

To prevent false discharges against birds or static obstacles, the `MG90S` pneumatic trigger fires only when all of the following conditions are met:
1. **Center Collision Cone ROI:** A fast-moving silhouette enters the central `65%` forward field of view.
2. **Exponential Looming Effect ($\frac{dA}{dt}$):** The target's pixel area expands rapidly across consecutive 120 FPS frames (`>= 32%` growth over 4 frames), confirming a direct collision trajectory.
3. **ToF Range Gate:** The `VL53L1X` laser rangefinder confirms the target distance is within the **`0.40 m – 3.80 m`** engagement window.
4. **Closing Speed Gate:** The estimated approach speed is at least **`6.0 m/s`**, filtering out pedestrians and slow objects.
5. **Time-to-Collision Gate:** The estimated time to impact (`distance / closing speed`) is at most **`0.35 s`**, matching the terminal engagement requirement.

---

## Quick Start & Bench Testing

### 1. Desktop Simulation Mode (Windows / Linux)
```bash
pip install opencv-python numpy
python src/helmet_cuas_detector.py
```

### 2. Raspberry Pi Zero 2 W Deployment
```bash
pip install -r requirements.txt
python3 src/helmet_cuas_detector.py
```

> **Safety Warning:** Always remove the 16g $CO_2$ cartridge and switch the side-rail Safe/Arm toggle to `OFF` during bench calibration and software testing.