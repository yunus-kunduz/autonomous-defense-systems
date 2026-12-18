# EMC Applicability Matrix (P2) — MIL-STD-461-Style Design Targets

- **Baseline:** P2 (2026-12-18)
- **Status:** Applicability and design-control baseline. **No EMC test has been executed and no compliance claim is made.**
- **Machine-readable companion:** [`emc_applicability_matrix.csv`](emc_applicability_matrix.csv) (13 methods)
- **Requirements:** SYS-AVN-002, SYS-ENV-002, SYS-COM-001; design controls in the [electrical architecture](../electrical-architecture/electrical_avionics_architecture.md)

## 1. Basis and tailoring

The matrix applies MIL-STD-461-style test methods as design targets for a civil/industrial, battery-powered robot and its operator station/charger. It is a tailoring and planning tool, not a qualification test procedure. Applicability is assigned by platform impact: battery/charger/motor power conversion (CE102, CE106, CE107, CS101, CS103, CS114, CS115, CS116), low-frequency magnetic fields (RE101, RS101), and radiated electric fields across the enclosure, harnesses, sensors, and radio (RE102, RS103). RS105 (transient electromagnetic field/EMP) is tailored out for this civil/industrial baseline; if a customer or regulatory requirement introduces it, it must be added through change control with a dedicated hardening study.

Civil spectrum rules (e.g. FCC/CE/ETSI for the selected sub-GHz or 2.4 GHz band) govern the radio module and are not replaced by CE106/CS103. The radio band, EIRP, duty cycle, antenna, and module certification are subject to spectrum approval (RISK-020).

## 2. Matrix summary

| Method | Title | Range / test | Applicability | Status |
| :--- | :--- | :--- | :--- | :--- |
| CE102 | Conducted emissions, power leads | 10 kHz-10 MHz | Applicable | PLANNED_NOT_EXECUTED |
| CE106 | Conducted emissions, antenna port | 10 kHz-40 GHz (tailored to radio bands and harmonics) | Tailored | PLANNED_NOT_EXECUTED |
| CE107 | Power-line spikes | Switched transients on DC input (tailored) | Tailored | PLANNED_NOT_EXECUTED |
| CS101 | Conducted susceptibility, power leads | 30 Hz-150 kHz | Applicable | PLANNED_NOT_EXECUTED |
| CS103 | Intermodulation, antenna port | 15 kHz-10 GHz (tailored to receiver bands) | Tailored | PLANNED_NOT_EXECUTED |
| CS114 | Conducted susceptibility, bulk cable injection | 10 kHz-200 MHz | Applicable | PLANNED_NOT_EXECUTED |
| CS115 | Conducted susceptibility, impulse excitation | Bulk cable injection, impulse | Applicable | PLANNED_NOT_EXECUTED |
| CS116 | Conducted susceptibility, damped sinusoidal transients | 10 kHz-100 MHz | Applicable | PLANNED_NOT_EXECUTED |
| RE101 | Radiated emissions, magnetic field | 30 Hz-100 kHz | Applicable | PLANNED_NOT_EXECUTED |
| RE102 | Radiated emissions, electric field | 10 kHz-18 GHz | Applicable | PLANNED_NOT_EXECUTED |
| RS101 | Radiated susceptibility, magnetic field | 30 Hz-100 kHz | Applicable | PLANNED_NOT_EXECUTED |
| RS103 | Radiated susceptibility, electric field | 9 kHz-18 GHz (tailored) | Applicable | PLANNED_NOT_EXECUTED |
| RS105 | Radiated susceptibility, transient electromagnetic field (EMP) | Transient electromagnetic field | Not applicable | NOT_APPLICABLE_TAILORED_OUT |

## 3. Method rationale, design controls, and planned verification

### CE102 — Conducted emissions, power leads

- **Range / test:** 10 kHz-10 MHz
- **Applicability:** Applicable
- **Rationale and platform impact:** Battery, charger, motor and payload rails can conduct switching noise onto the platform harness and charger.
- **Design controls:** Input EMI filter on HW-POWER; twisted/shielded motor leads; controlled PWM slew/edge rate; star grounding; bulk/decoupling capacitors; DC-DC layout with minimised hot loops.
- **Planned verification:** External EMC chamber / MIL-STD-461G-style CE102 setup on robot and charger; pre-compliance LISN scan planned before chamber.
- **Status:** `PLANNED_NOT_EXECUTED`

### CE106 — Conducted emissions, antenna port

- **Range / test:** 10 kHz-40 GHz (tailored to radio bands and harmonics)
- **Applicability:** Tailored
- **Rationale and platform impact:** Applies to the HW-RADIO antenna port only; civil spectrum limits (FCC/CE/ETSI) are the governing requirement for the chosen band.
- **Design controls:** Use a pre-certified radio module where possible; antenna matching network and low-pass harmonic filter; EIRP and duty cycle limited in configuration.
- **Planned verification:** Supplier radio test report + external conducted spurious test with the final antenna and enclosure.
- **Status:** `PLANNED_NOT_EXECUTED`

### CE107 — Power-line spikes

- **Range / test:** Switched transients on DC input (tailored)
- **Applicability:** Tailored
- **Rationale and platform impact:** Battery hot-plug, contactor switching, charger connection and motor regeneration produce transient spikes.
- **Design controls:** TVS/transient suppressor, load-dump and reverse-polarity protection, pre-charge/inrush limiting, contactor sequencing in HW-POWER.
- **Planned verification:** External transient injection on battery/charger port; robot safety functions must remain fail-safe.
- **Status:** `PLANNED_NOT_EXECUTED`

### CS101 — Conducted susceptibility, power leads

- **Range / test:** 30 Hz-150 kHz
- **Applicability:** Applicable
- **Rationale and platform impact:** Low-frequency ripple on the battery/power input can disturb BMS, regulators, and safety logic.
- **Design controls:** Input EMI filter, hold-up capacitors, wide-input regulators, isolated BMS/telemetry path, independent hardware protection rather than software-only thresholds.
- **Planned verification:** External CS101 injection; verify no arming, no release, and safe state preserved.
- **Status:** `PLANNED_NOT_EXECUTED`

### CS103 — Intermodulation, antenna port

- **Range / test:** 15 kHz-10 GHz (tailored to receiver bands)
- **Applicability:** Tailored
- **Rationale and platform impact:** Co-located emitters (motor PWM, DC-DC, radio harmonics) can intermodulate in the radio receiver.
- **Design controls:** Receiver front-end filtering, antenna placement/isolation, shielded radio harness, frequency planning; link manager rejects corrupt/unauthorised frames.
- **Planned verification:** External two-signal intermodulation test; radio range/link-health degradation log.
- **Status:** `PLANNED_NOT_EXECUTED`

### CS114 — Conducted susceptibility, bulk cable injection

- **Range / test:** 10 kHz-200 MHz
- **Applicability:** Applicable
- **Rationale and platform impact:** Motor, sensor, radio, and power cables act as pickup antennas for platform and external RF.
- **Design controls:** Filtered connectors, shielded/twisted cables, common-mode chokes, ferrites, TVS arrays, grounded enclosure; CAN-FD/SPI CRC and timeout protection.
- **Planned verification:** External CS114 injection on each harness class; verify fail-closed safety behaviour (no release, no unsafe motion).
- **Status:** `PLANNED_NOT_EXECUTED`

### CS115 — Conducted susceptibility, impulse excitation

- **Range / test:** Bulk cable injection, impulse
- **Applicability:** Applicable
- **Rationale and platform impact:** ESD, relay/contactor, and motor commutation transients couple into signal and power cables.
- **Design controls:** TVS/ESD protection on connectors, common-mode filtering, connector pin protection, shielded enclosures, transient-immune reset/supervisor circuits.
- **Planned verification:** External CS115 impulse test; verify no latch pulse, no unauthorised arm, safe state preserved.
- **Status:** `PLANNED_NOT_EXECUTED`

### CS116 — Conducted susceptibility, damped sinusoidal transients

- **Range / test:** 10 kHz-100 MHz
- **Applicability:** Applicable
- **Rationale and platform impact:** Resonant ringing on long harnesses can corrupt sensor, IPC, or radio data.
- **Design controls:** RF filtering, transient suppression, CRC/timeout supervision on every safety-relevant bus, cable routing and grounding control.
- **Planned verification:** External CS116 test on power and signal cables; verify watchdog/fault behaviour and no release.
- **Status:** `PLANNED_NOT_EXECUTED`

### RE101 — Radiated emissions, magnetic field

- **Range / test:** 30 Hz-100 kHz
- **Applicability:** Applicable
- **Rationale and platform impact:** Battery current, motor phases, contactor, and DC-DC converters generate low-frequency magnetic fields.
- **Design controls:** Minimise current-loop areas, twisted pairs, compact DC-DC layout, keep high-current paths away from IMU/compass and payload sensors.
- **Planned verification:** External RE101 measurement at 7 cm and 50 cm planned.
- **Status:** `PLANNED_NOT_EXECUTED`

### RE102 — Radiated emissions, electric field

- **Range / test:** 10 kHz-18 GHz
- **Applicability:** Applicable
- **Rationale and platform impact:** Complete robot and operator station emit from MCU/SoC clocks, CAN-FD, motor PWM, camera CSI, and radio.
- **Design controls:** Shielded enclosure/covers with bonded seams, filtered feedthroughs, clock/PWM edge control, spread-spectrum where permitted, board stackup and shielding cans, hopping/burst duty limits.
- **Planned verification:** Pre-compliance scan then external RE102 in chamber (robot and operator station, all modes).
- **Status:** `PLANNED_NOT_EXECUTED`

### RS101 — Radiated susceptibility, magnetic field

- **Range / test:** 30 Hz-100 kHz
- **Applicability:** Applicable
- **Rationale and platform impact:** Low-frequency magnetic fields from external sources can bias IMU/compass and payload sensors.
- **Design controls:** Sensor placement away from motors/battery, soft-magnetic shielding where useful, differential sensing, consistency checks/fusion gating in CMP-EST.
- **Planned verification:** External RS101 test; verify pose validity is flagged and failsafe triggers before invalid motion/release.
- **Status:** `PLANNED_NOT_EXECUTED`

### RS103 — Radiated susceptibility, electric field

- **Range / test:** 9 kHz-18 GHz (tailored)
- **Applicability:** Applicable
- **Rationale and platform impact:** External RF can disturb sensors, IPC, radio, motor drivers, and safety electronics.
- **Design controls:** Shielded/twisted harnesses, filtered connectors, bonded enclosure, ESD/RF protection, hardware watchdog, independent E-stop/proximity path; safety functions verified fail-safe under RF sweep.
- **Planned verification:** External RS103 sweep in chamber; monitor safety states, payload latch lines, and motor outputs throughout.
- **Status:** `PLANNED_NOT_EXECUTED`

### RS105 — Radiated susceptibility, transient electromagnetic field (EMP)

- **Range / test:** Transient electromagnetic field
- **Applicability:** Not applicable
- **Rationale and platform impact:** Civil/industrial product has no EMP hardening requirement; high-frequency transient robustness is covered by CS115/CS116/ESD. Revisit only with a customer/regulatory requirement and change control.
- **Design controls:** No dedicated EMP hardening allocated; standard ESD/TVS and filtering retained.
- **Planned verification:** Not planned in baseline; document tailoring rationale in compliance roadmap.
- **Status:** `NOT_APPLICABLE_TAILORED_OUT`

## 4. Compliance status and evidence boundary

- All applicable methods are marked `PLANNED_NOT_EXECUTED`; RS105 is `NOT_APPLICABLE_TAILORED_OUT` for the baseline.
- No pre-compliance scan, chamber test, LISN measurement, or radiated susceptibility sweep has been performed.
- P5 will define PCB layout, filtering, shielding, and non-releasing EMC test modes; P9 will prepare external test cards and procedures; P12 will hold external evidence or clearly state that it is blocked.
- Safety behaviour during EMC testing must be fail-safe: disturbances may cause denial, stop, safe-lock, or safe-stop, but must never cause actuator power on an invalid command, an unauthorised arm, a latch pulse outside the single placement gate, or release.
- A compliance claim requires external laboratory testing of the final enclosure, harnesses, antennas, firmware modes, and charger/operator station, with article serial, facility, procedure, date, operator, and result recorded.

