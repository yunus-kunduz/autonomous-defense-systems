# Hardware Calibration and BOM Practice

The assembly manuals are the primary wiring references:

- `stage-1/01-autonomous-ibvs-uav/hardware/Otonom_IHA_Baglanti_Semasi_ve_Montaj_Kilavuzu.docx`
- `stage-1/02-helmet-cuas-net-launcher/hardware/Kask_Ustu_Anti_Drone_Baglanti_Semasi_ve_Montaj_Kilavuzu.docx`

This page defines the minimum record-keeping expected before a powered test.

## 1. Bill of materials (BOM) fields

Every build should record:

| Field | Example |
| :--- | :--- |
| Item | VL53L1X ToF breakout |
| Quantity | 1 |
| Manufacturer / part number | Pololu #3415 or equivalent |
| Bus / interface | I²C, 3.3 V |
| Calibration or firmware | timing budget 33 ms, address 0x29 |
| Substitute / risk | Verify compatible 3.3 V logic |
| Source / date | Supplier and purchase date |

Do not commit supplier invoices or personal addresses.

## 2. Calibration log fields

| Field | Example |
| :--- | :--- |
| Date / operator | 2026-12-14 / YK |
| Device / serial | Helmet launcher rev A |
| Sensor | VL53L1X |
| Reference distances | 0.5, 1.0, 2.0, 3.0, 4.0 m |
| Measured values | 0.49, 1.02, 2.05, 3.04, 4.11 m |
| Environment | Indoor, 22 °C, matte target |
| Servo safe pulse | 0.5 ms / 2.5 % duty |
| Servo fire pulse | 1.5 ms / 7.5 % duty |
| Safe/Arm switch verified | Yes / No |
| Notes / follow-up | Repeat outdoors; check sunlight |

## 3. Minimum bench sequence

1. Remove propellers, payload, and CO₂ cartridge.
2. Inspect polarity, strain relief, and fastener torque.
3. Power from a current-limited supply where possible.
4. Verify the software starts in the safe state.
5. Verify loss of camera/telemetry/ToF leaves the actuator safe.
6. Verify physical Safe/Arm switch independently blocks actuation.
7. Measure servo pulses before connecting the linkage.
8. Record results and attach them to the build log (not to a public issue if they contain
   sensitive location data).

## 4. Mechanical checks

- Center of gravity within the documented envelope.
- No cable loading on the servo horn or valve linkage.
- Fasteners captive or thread-locked where vibration is possible.
- Cartridge guard and vent direction reviewed.
- Enclosure fasteners accessible for safe disarm.

## 5. Limits

Do not treat the software state machine as the primary safety barrier. The physical
Safe/Arm switch, disconnected cartridge, and removed propellers are the barriers used
during bench work.
