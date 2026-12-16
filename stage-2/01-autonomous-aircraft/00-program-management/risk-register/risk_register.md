# Risk Register

Likelihood (L) and severity (S) use H/M/L. The register is reviewed at every phase gate.

| ID | Area | Risk | L | S | Mitigation / control | Verification / owner | Status |
| :--- | :--- | :--- | :--- | :--- | :--- | :--- | :--- |
| RISK-001 | Flight dynamics | Hybrid transition model does not represent real aerodynamic/propulsion coupling; control design is optimistic | M | H | 6-DOF hover/transition/wing model, sensitivity sweeps, partner aero data, conservative transition corridor | P3/P6 simulation review / Flight Dynamics + GNC | Open |
| RISK-002 | Navigation | GNSS/RTK loss, multipath, or spoofing degrades state estimate | H | H | Multi-sensor fusion, validity/innovation gating, GNSS-denied degradation, uncertainty index, Monte Carlo | P4/P5/P9 / Navigation | Open |
| RISK-003 | Sensors | Sensor noise/bias/latency model mismatch causes filter inconsistency or false confidence | M | H | Calibration assumptions, fault injection, NEES/NIS consistency, residual monitoring | P4/P5 / Navigation | Open |
| RISK-004 | Actuation | Actuator saturation or jam during hover/transition causes loss of control | L | H | Envelope protection, saturation management, actuator fault detection, HIL/Iron Bird tests | P6/P9 / GNC + Safety | Open |
| RISK-005 | Energy | Range/reserve estimate is optimistic in wind/turbulence; aircraft returns too late | M | H | Reserve policy, wind/density compensation, early-RTH trigger, weather scenarios | P6/P7/P9 / FMS + Autonomy | Open |
| RISK-006 | Landing | Pad/vertiport misidentification or late obstacle detection during approach | M | H | RTK + visual-marker fusion, pad occupancy scan, confidence score, go-around/divert criteria | P6/P9 / GNC | Open |
| RISK-007 | Datalink/cyber | Datalink loss, spoofing, or unauthorised command | M | H | Authenticated links/config, link-health score, deterministic backup plan, failsafe tests | P7/P8/P10 / Autonomy + Security | Open |
| RISK-008 | Human factors | Operator authority confusion or overload during abnormal events | M | H | Explicit HITL/HOTL state machine, approval list, countdown, prioritised alerts, human-in-the-loop scenarios | P7/P9 / Autonomy + HMI | Open |
| RISK-009 | Toolchain | MATLAB/Simulink and scientific Python are unavailable; model-based verification evidence cannot be produced | H | M | Early toolchain probe, Python fallback/reference, acquire licences/environment, document waivers | P0/P3 / Tooling | Open |
| RISK-010 | Embedded timing | Real-time deadline miss, watchdog misconfiguration, or memory fault in flight software | M | H | Fixed-rate scheduler, deterministic constraints, static analysis, timing tests, HIL, watchdog | P8/P9 / Embedded Software | Open |
| RISK-011 | Power/EMC | Harness, power, or EMC issue causes actuator/sensor upset | M | H | Power budget, harness/actuator fault tests, EMC test plan, Iron Bird integration | P9/P10 / Hardware + Safety | Open (requires hardware partner) |
| RISK-012 | Regulatory | Airspace/BVLOS/spectrum approvals delay or prevent field tests | M | M | Early authority engagement, SORA/airspace documentation, test cards, contingency sites; no certification claim | P1/P10 / Program + Operations | Open |
| RISK-013 | Scope | Scope drift introduces excluded weapon/effector or combat capabilities | L | H | ADR-0001 boundary, ICD/architecture review gate, requirement screening | Every phase gate / Systems + Safety | Controlled |
| RISK-014 | Test safety | Manual takeover or flight termination is unavailable or untested during field test | L | H | Independent takeover/termination design, bench/HIL/Iron Bird tests, test-card rehearsal, authorised test conductor | P8/P9/P10 / Safety + V&V | Open |
