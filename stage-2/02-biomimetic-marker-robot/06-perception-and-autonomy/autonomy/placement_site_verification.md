# Placement-Site Verification Report (P6)

- **Baseline:** P6 (2026-12-18), revision P6-RevA
- **Status:** Host-simulation reference only — policy/interlock evaluation over synthetic site cases; advisory only, no release authority
- **Related:** [P6 README](../README.md), [P5 firmware architecture](../../05-embedded-control-and-avionics/architecture/firmware_architecture.md), [P5 IPC contract](../../05-embedded-control-and-avionics/architecture/dual_processor_partition_and_ipc.md), [`site_verification_cases.csv`](../data/site_verification_cases.csv)

## 1. Fail-closed policy

Before each placement the site verifier combines planned/reported site ID, known-site lookup, geofence match, localization pose validity and age, position error, terrain slope, clear-zone status, localization confidence and visual/operator confirmation into a **site confidence** and an accept/reject decision. Any missing, unknown, mismatched, stale, invalid or low-confidence input rejects the site fail-closed (SWR-AUT-002, SAF-002). A rejected site produces no accept flag and therefore cannot satisfy the P5 placement-gate interlocks.

## 2. Thresholds and confidence

- Position error ≤ **0.15 m** relative to the surveyed site.
- Terrain slope ≤ **15°**.
- Free clearance zone ≥ **0.20 m** and explicitly known.
- Pose age ≤ **500 ms** and pose valid.
- Localization confidence ≥ **0.70**.
- Visual confidence ≥ **0.80**, or operator confirmation substituting a floor of **0.90**.
- Site confidence = 0.5 × localization confidence + 0.5 × visual/operator confidence, and must be ≥ **0.75**.

The weights and thresholds are in [`perception_parameters.json`](../data/perception_parameters.json). The verifier outputs an advisory site confidence for the P5 IPC (`site_confidence`, `site_id`, `clearance`, flags) but **no direct release** authority; the MCU's `payload_gate.c` remains the single placement gate and rechecks all 11 release interlocks independently.

## 3. Positive cases

| Case | Scenario | Site confidence | Decision |
| :--- | :--- | ---: | :--- |
| `SV-01` | Nominal site with strong visual and operator confirmation | 0.950 | Accept |
| `SV-02` | Boundary case inside every gate (0.14 m, 14.9°, 0.21 m, 450 ms, loc 0.80, visual 0.85) | 0.825 | Accept |
| `SV-03` | Operator confirmation substitutes for weak visual confidence (0.30) | 0.900 | Accept |

All 3 positive cases are accepted as expected.

## 4. Negative fail-closed cases

| Case | Negative condition | Reason code | Decision |
| :--- | :--- | :--- | :--- |
| `SV-N01` | Unknown site ID `SITE-999` | `SITE_UNKNOWN;SITE_MISMATCH` | Reject |
| `SV-N02` | Planned/reported site ID mismatch | `SITE_MISMATCH` | Reject |
| `SV-N03` | Outside planned geofence | `GEOFENCE_MISMATCH` | Reject |
| `SV-N04` | Position error 0.16 m > 0.15 m | `POSITION_TOLERANCE` | Reject |
| `SV-N05` | Slope 16° > 15° | `SLOPE_LIMIT` | Reject |
| `SV-N06` | Clearance 0.15 m < 0.20 m | `CLEARANCE_LOW` | Reject |
| `SV-N07` | Clearance zone unknown | `CLEARANCE_UNKNOWN` | Reject |
| `SV-N08` | Pose age 600 ms > 500 ms | `POSE_STALE` | Reject |
| `SV-N09` | Localization confidence 0.55 < 0.70 | `LOCALIZATION_CONFIDENCE_LOW` | Reject |
| `SV-N10` | Pose marked invalid | `POSE_INVALID` | Reject |
| `SV-N11` | Neither visual (0.40) nor operator confirmation; confidence 0.65 | `VISUAL_OR_OPERATOR_MISSING;SITE_CONFIDENCE_LOW` | Reject |
| `SV-N12` | Visual 0.65 below 0.80 and no operator confirmation; confidence 0.725 | `VISUAL_OR_OPERATOR_MISSING;SITE_CONFIDENCE_LOW` | Reject |

All **12/12** negative cases are rejected fail-closed; the full CSV includes input values, expected/actual decisions, reason codes and human-readable reasons.

## 5. Integration with P5 and safety boundary

The verifier is an advisory component on the application SoC. Its result maps to the P5 `ADVISORY` fields (site confidence, clearance, site ID and validity flags); the MCU's placement gate still requires physical arm switch, valid authority/link, target cell presence, operator/HITL approval, stationary stance and all other P5 interlocks. No P6 code can call `hal_latch_enable_set` or `hal_set_cell_driver`; there is no second release path and no direct payload command from the planner. The P5 100 ms frame timeout and site/geofence guards remain the controlling interlocks on the MCU side.

## 6. Limitations

The cases are synthetic scalar inputs evaluating policy logic; they do not include real camera/visual recognition, operator-station workflow timing, site-list provenance, GNSS/map geofence geometry, or sensor-based slope/clearance estimation. HITL/HOTL approval, countdown/default-deny and operator workload are P7 scope; real site/tolerance verification on a prototype and in the field is **not executed** (OA-15). No bench or field evidence exists. ECR-0001 remains proposed and the SRS baseline is unchanged.
