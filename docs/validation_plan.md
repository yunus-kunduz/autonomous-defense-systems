# Validation Plan

## 1. Evidence levels

| Level | What it proves | Where it runs |
| :--- | :--- | :--- |
| Unit | Pure decision logic and limits | Laptop / CI |
| Replay | Detector behavior on recorded or synthetic frames | Laptop |
| Sim | Closed-loop kinematic patrol, passive RF bearing tracking, planar GNSS/odometry navigation integrity, passive timing-offset/holdover integrity, passive planar-wavefront acoustic-bearing integrity, passive horizontal-field magnetic-heading integrity, passive scalar-altitude/barometric-channel integrity, passive quaternion-attitude/inertial-channel integrity, and safety-gate integration | Laptop / pure Python |
| SITL | MAVLink + guidance + synthetic camera integration | ArduPilot SITL / Gazebo |
| Bench | Sensor, servo, PWM, power, motor, watchdog, safe-state, passive RF receiver/bearing/network, passive navigation-source, passive timing-source, passive acoustic-array/TDOA, passive magnetometer-channel/field-vector, passive scalar-altitude/barometric-channel, and passive attitude/inertial-channel behavior | Hardware with actuators removed/isolated and wheels raised; receive-only RF, authorized non-interfering navigation setup, read-only timing-source setup with no system-clock write, read-only acoustic-array setup with no raw-audio capture/persistence and privacy/legal/safety review, read-only magnetometer-channel setup with no field generation/cancellation or anomaly targeting and privacy/legal/safety/hardware review, read-only barometric-channel setup with no pressure-sensor driver/I2C/SPI/radar/lidar/GNSS/terrain input, pressure-conversion/calibration validation outside this prototype, no raw pressure persistence, no flight-controller connection, and privacy/legal/safety/hardware review, and read-only inertial-channel setup with no IMU/gyroscope/accelerometer/magnetometer driver, I2C/SPI, raw inertial acquisition, calibration/AHRS fusion, flight-controller connection, raw inertial persistence, and privacy/legal/safety/hardware review |
| Field | End-to-end behavior in a lawful, controlled environment | Requires separate safety/spectrum review |

A lower level never substitutes for a higher level when hardware behavior is claimed.

## 2. Automated test matrix

| Area | Tests | Requirement |
| :--- | :--- | :--- |
| Body-frame geometry | Rotation and projection known values | UAV-02 |
| Guidance limits | Vertical-speed and yaw-rate clamps | UAV-03 |
| Terminal condition | Altitude and range thresholds | UAV-06 |
| Payload policy | No target, invalid altitude, off-center, valid arm | UAV-04, UAV-05, UAV-07 |
| Mission transitions | Valid path and rejected invalid transitions | UAV-08 |
| Looming | Window, ratio, reset, area bounds | CUAS-02, CUAS-03 |
| Distance tracker | Freshness, closing speed, TTC | CUAS-04, CUAS-05, CUAS-06 |
| Trigger evaluator | Each gate independently blocks; all gates allow | CUAS-01…CUAS-06 |
| Launcher state | Fire-once and safe transitions | CUAS-07 |
| Runtime events | Schema, sequence, config fingerprint, JSONL sink | C-08 |
| Runtime session | Code-revision gate, optional sink, missing-revision abort, close/idempotence | C-08, C-09 |
| Supervisor | Starts stale, heartbeat, stale timeout, sticky fault, clock rollback | C-09 |
| Hardware adapters | MAVLink command framing/telemetry parsing, ToF polling, servo pulse sequence, OpenCV seams with fake objects | C-11, C-12, C-13 |
| Property invariants | Clamp bounds, rotation distance, fail-safe gates, finite speed | C-10 |
| Adapter/scenario harness | Scripted telemetry/frames/ranges, terminal/fire-once behavior, stale and invalid-input safe exits | C-11, C-12, UAV-04…UAV-08, CUAS-01…CUAS-07 |
| Event metrics | Empty/mixed-run logs, schema and metadata checks, non-finite measurements, backwards timestamps, CLI output | C-08 |
| SITL launch helpers | Shell syntax, fixed port/sysid/speedup, parameter file, seed validation, manifest contents | C-08, N-05 |
| Differential drive | Wheel mixing, speed clamp, RPM conversion, pose integration | UGV-01 |
| Patrol guidance | Heading alignment, slowdown, in-place turn, command bounds | UGV-02 |
| Patrol route | Tolerance, dwell, monotonic progress, explicit reset | UGV-03 |
| Obstacle guard | Initial block, stop/clear hysteresis, missing/stale/future/invalid range | UGV-04 |
| UGV safety gate | Telemetry freshness, battery, tilt, geofence, obstacle, deterministic order | UGV-05 |
| UGV mission | Valid transitions, safe/fault latch, guarded reset | UGV-06 |
| UGV scenario | Route completion, return home, supervisor stale, safety exits, max steps | UGV-07, UGV-08 |
| Serial rover adapter | Lazy pyserial import, JSON frames, malformed/timeout fail-safe, `M`/`S` framing | UGV-09 |
| UGV simulation | Summary and JSONL event output, fault-injection flags, `sim` evidence label | UGV-10 |
| JSONL durability | One complete JSON object per line across multiple session events | C-14 |
| Bearing geometry | Compass north/east vectors, angle wrap half-open bounds, validation | RF-02 |
| RF measurement gate and health | Rejection reasons/order, node online/stale/unknown, invalid clock | RF-03 |
| Robust triangulation | Exact/noisy fusion, outlier removal, poor geometry/uncertainty/coincident failures, covariance | RF-04 |
| RF tracker | Lifecycle, confirmation, coasting/reacquisition/loss, gates, velocity clamp, multi-target, ghost support scoring | RF-05, RF-06 |
| RF perimeter assessment | Unknown/alert/warning/clear, uncertainty margin, clear hysteresis, immediate escalation | RF-07 |
| RF passive scenario | Default alert run, stale/future rejection, supervisor degradation, clear on coast/loss, events | RF-08 |
| RF UDP gateway | Fake-socket bind/scan/close, strict JSON schema, malformed accounting, budget/error paths, no send calls | RF-10 |
| RF simulation entry point | Summary/JSONL output, `sim` label, noise/seed, stale/future/outage faults, argument validation | RF-09 |
| Navigation geometry/gate | Finite north/east geometry, sample/spec validation, deterministic rejection reasons/order, sensor health | NAV-02 |
| Navigation filter | Bounded prediction, Joseph updates, 2D innovation/Mahalanobis, singular/invalid-input failures, symmetric non-negative covariance | NAV-03 |
| Navigation integrity | Nominal fusion, fault declaration, quarantine/recovery hysteresis, stale/PL degradation, latched `UNTRUSTED`, reset | NAV-04…NAV-06 |
| Navigation scenario/simulation | Default fault/recovery, supervisor degradation/initializing precedence, untrusted loop stop, stale/empty/outage faults, summary/JSONL, CLI fail-closed | NAV-07…NAV-09 |
| Architecture | Core, runtime, adapters, and scenarios have no hardware/ML/socket/audio-capture/magnetometer-driver/barometer-driver/IMU-driver imports; gateway imports socket lazily and has no transmit calls; navigation, timing, acoustic, magnetic, altitude, and attitude code have no actuator/network/RF/clock-write/raw-audio/field-generation/barometer/IMU/I2C/SPI/pressure-conversion/raw-inertial-acquisition seam | N-01, RF-01, NAV-01, TIM-01, ACO-01, MAG-01, ALT-01, ATT-01 |
| Timing clock math/gate | Finite offset/age validation, sample/spec validation, deterministic rejection reasons/order, source health online/stale/unknown | TIM-02 |
| Timing clock filter | Bounded prediction, Joseph offset updates, scalar innovation/Mahalanobis, singular/invalid-input failures, symmetric non-negative covariance | TIM-03 |
| Timing integrity | Locked initialization, fault declaration, quarantine/recovery hysteresis, primary staleness/holdover, protection-level degradation, covariance/holdover latches, reset | TIM-04…TIM-06 |
| Timing scenario/simulation | Default fault/recovery/holdover, supervisor degradation precedence, untrusted loop stop, stale/empty/primary/combined outage faults, summary/JSONL, CLI fail-closed | TIM-07…TIM-09 |
| Timing architecture | No hardware/network/socket/os/subprocess/system-clock-write or actuator seam; timing simulation read-only and labels non-hardware `sim` evidence | TIM-01, TIM-10 |
| Acoustic geometry/gate | Microphone array/reference/aperture validation, TDOA sign prediction, compass wrap, finite observation/spec validation, deterministic rejection reasons/order, channel health online/stale/unknown | ACO-02 |
| Acoustic robust solver | Exact far-field bearings, exhaustive pair seeding with outlier rejection, Huber IRLS, degenerate geometry/eigenvalue/norm/numeric failures, custom config, covariance-derived std and inlier RMS | ACO-03 |
| Acoustic integrity | Initialization, channel residual declaration, quarantine/recovery hysteresis, bearing uncertainty/jump latches, invalid-clock latch, latched snapshot metrics omission, reset | ACO-04…ACO-06 |
| Acoustic scenario/simulation | Default channel fault/recovery, supervisor degradation precedence, untrusted loop stop, stale/future/jump/initial-uncertainty/persistent-fault/outage paths, summary/JSONL, CLI fail-closed | ACO-07…ACO-09 |
| Acoustic architecture | No audio/microphone/network/socket/os/subprocess or actuator seam; no waveform/raw-audio/transmit capture calls; acoustic simulation read-only and labels non-audio/non-hardware `sim` evidence | ACO-01, ACO-10 |
| Magnetic geometry/gate | Horizontal-field vector/heading/declination geometry, wrap, minimum/channel uniqueness validation, deterministic observation/spec rejection reasons/order, field-magnitude gate, channel health online/stale/unknown | MAG-02 |
| Magnetic robust solver | Exact headings, exhaustive pair seeding with outlier rejection, Huber IRLS, implausible/non-finite/invalid/sufficient-inlier failures, custom config, linearized heading std and inlier residual RMS | MAG-03 |
| Magnetic integrity | Initialization residual rejection, channel residual declaration, quarantine/recovery hysteresis, heading uncertainty/jump latches, invalid-clock/residual-gate latch, latched snapshot metrics omission, reset | MAG-04…MAG-06 |
| Magnetic scenario/simulation | Default channel vector fault/recovery, supervisor degradation precedence, untrusted loop stop, stale/future/jump/initial-uncertainty/persistent-fault/outage paths, summary/JSONL, CLI fail-closed | MAG-07…MAG-09 |
| Magnetic architecture | No magnetometer-driver/I2C/SPI/field-generation/network/socket/os/subprocess or actuator seam; no GPIO/PWM/send/coil-driver calls; magnetic simulation read-only and labels non-magnetometer/non-field-generation `sim` evidence | MAG-01, MAG-10 |
| Altitude vertical geometry/gate | Altitude difference/vertical-rate validation, minimum/channel uniqueness validation, deterministic observation/config rejection reasons/order, staleness/future/uncertainty/quality/altitude-range gates, channel health online/stale/unknown | ALT-02 |
| Altitude robust solver | Exact altitudes, exhaustive pair seeding with outlier rejection, Huber IRLS, non-finite/implausible/sufficient-inlier failures, custom config, weighted altitude std and inlier residual RMS | ALT-03 |
| Altitude integrity | Initialization residual rejection, channel residual declaration, quarantine/recovery hysteresis, altitude uncertainty/jump latches, invalid-clock/residual-gate latch, latched snapshot metrics omission, reset | ALT-04…ALT-06 |
| Altitude scenario/simulation | Default channel scalar bias/recovery, supervisor degradation precedence, untrusted loop stop, stale/future/jump/initial-uncertainty/persistent-fault/outage paths, summary/JSONL, CLI fail-closed | ALT-07…ALT-09 |
| Altitude architecture | No barometer/pressure-sensor driver, I2C/SPI, radar/lidar, GNSS, terrain, flight-controller, pressure-conversion, network/socket/os/subprocess, or actuator seam; no GPIO/PWM/send/barometer-driver calls; altitude simulation read-only and labels non-barometer/non-pressure-sensor `sim` evidence | ALT-01, ALT-10 |
| Attitude rotation/gate | Euler/quaternion conversions (axes, yaw wrap, gimbal lock, sign folding), geodesic residuals, minimum/channel uniqueness validation, deterministic observation/config rejection reasons/order, staleness/future/uncertainty/quality/roll-pitch-range gates, channel health online/stale/unknown | ATT-02 |
| Attitude robust solver | Exact orientations, exhaustive quaternion pair seeding with outlier rejection, Huber IRLS, non-finite/implausible-consensus-pitch/numeric/insufficient-inlier failures, custom config, weighted attitude std and inlier residual RMS | ATT-03 |
| Attitude integrity | Initialization residual rejection, channel geodesic residual declaration, quarantine/recovery hysteresis, attitude uncertainty/jump latches, invalid-clock/residual-gate latch, latched snapshot metrics omission, reset | ATT-04…ATT-06 |
| Attitude scenario/simulation | Default channel yaw step-bias/recovery, supervisor degradation precedence, untrusted loop stop, stale/future/jump/initial-uncertainty/persistent-fault/outage paths, summary/JSONL, CLI fail-closed | ATT-07…ATT-09 |
| Attitude architecture | No IMU/gyroscope/accelerometer/magnetometer driver, I2C/SPI, raw inertial acquisition, calibration/AHRS fusion, network/socket/os/subprocess, or actuator seam; no GPIO/PWM/send/IMU-driver calls; attitude simulation read-only and labels non-IMU/non-inertial-sensor `sim` evidence | ATT-01, ATT-10 |

Run locally:

```bash
make lint
make typecheck
make test
make check
make mutation   # manual, optional; requires the mutation extras
```

`make test` enforces a 90% coverage floor for each package. The current suites cover the
core, replay, runtime, session, hardware-adapter seams, scenario, property, architecture,
metrics, SITL dry-run checks, UGV kinematic simulation, serial rover framing, passive RF
bearing geometry, measurement gating, robust triangulation, tracking, perimeter alerting,
receive-only UDP parsing/error seams, deterministic GNSS/odometry simulation, planar
filter/integrity gating, navigation fault exclusion/recovery, deterministic timing-offset
simulation, two-state clock-offset filter/integrity gating, timing fault exclusion/
holdover recovery, deterministic planar-wavefront acoustic-bearing simulation, robust
far-field TDOA solving, acoustic channel fault exclusion/recovery, deterministic
horizontal-field magnetic-heading simulation, robust multi-channel heading solving,
magnetic channel fault exclusion/recovery, deterministic scalar-altitude simulation, robust
multi-channel altitude solving, altitude channel fault exclusion/recovery, deterministic
quaternion-attitude simulation, robust multi-channel quaternion attitude solving, and
attitude channel geodesic fault exclusion/recovery; hardware, navigation receiver, timing
receiver, acoustic-array/microphone, magnetometer/magnetic-bench, barometer/barometric-bench,
IMU/inertial-sensor, and RF entry points are validated by bench procedures instead of unit
coverage. Concrete MAVLink/camera/ToF/servo/
serial adapters are tested with fake underlying objects only, and the RF UDP gateway is
tested only with fake sockets. Scenario tests, UGV simulation, RF simulation, navigation
simulation, timing simulation, acoustic simulation, magnetic simulation, altitude simulation,
and attitude simulation use only in-memory adapters, synthetic/simulated inputs, and
kinematic/bearing/GNSS-odometry/clock-offset/TDOA/horizontal-field/scalar-altitude/
quaternion-attitude models; they are not SITL, bench, driving, RF hardware, navigation
receiver, timing receiver, microphone/acoustic-array hardware, raw-audio,
magnetometer/field-generation hardware, barometer/pressure-sensor hardware, IMU/gyroscope/
accelerometer/inertial-sensor hardware, raw-pressure/raw-inertial data, or field evidence.

## 2.1 Mutation testing

Mutation testing is a manual, non-gating review aid for safety-critical decision code. The
targets are configured in each `pyproject.toml`; install the optional extras and run the
root target:

```bash
python3 -m pip install -e "stage-1/01-autonomous-ibvs-uav[dev,mutation]" \
                      -e "stage-1/02-helmet-cuas-net-launcher[dev,mutation]" \
                      -e "stage-1/03-autonomous-ground-patrol-ugv[dev,mutation]" \
                      -e "stage-1/04-passive-rf-perimeter[dev,mutation]" \
                      -e "stage-1/05-navigation-integrity-monitor[dev,mutation]" \
                      -e "stage-1/06-passive-timing-integrity-monitor[dev,mutation]" \
                      -e "stage-1/07-passive-acoustic-bearing-monitor[dev,mutation]" \
                      -e "stage-1/08-passive-magnetic-heading-monitor[dev,mutation]" \
                      -e "stage-1/09-passive-altitude-integrity-monitor[dev,mutation]" \
                      -e "stage-1/10-passive-attitude-integrity-monitor[dev,mutation]"
make mutation
```

The configured targets cover geometry/guidance, payload/trigger gates, UGV drive/route/
obstacle/safety/mission gates, passive RF geometry/measurement/triangulation/tracker/
perimeter logic, navigation geometry/measurement gate/Kalman filter/integrity monitor,
timing clock math/measurement gate/clock filter/integrity monitor, acoustic clock math/
array geometry/solver/TDOA measurement gate/integrity monitor, magnetic clock math/
horizontal-field geometry/heading solver/measurement gate/integrity monitor, altitude clock
math/vertical helpers/altitude solver/measurement gate/integrity monitor, attitude clock
math/quaternion-attitude solver/measurement gate/integrity monitor, and runtime
session/supervisor code. The architecture test is excluded from the mutant run
because mutmut injects its own import trampoline; architecture is still checked by the
normal suite.

Local baseline (mutmut 3.10.0, Python 3.12; Projects 01–02 at v0.7.0, Project 03 added in
v0.8.0, Project 04 added in v0.9.0, Project 05 added in v0.10.0, Project 06 added in
v0.11.0, Project 07 added in v0.12.0, Project 08 added in v0.13.0, Project 09 added in v0.14.0,
Project 10 added in v0.15.0):

| Project | Killed | Total | Killed share |
| :--- | ---: | ---: | ---: |
| 01 | 207 | 273 | 75.8% |
| 02 | 341 | 443 | 77.0% |
| 03 | 645 | 854 | 75.5% |
| 04 | 1632 | 2200 | 74.2% |
| 05 | 1777 | 2061 | 86.2% |
| 06 | 1732 | 1872 | 92.5% |
| 07 | 2022 | 2442 | 82.8% |
| 08 | 2027 | 2491 | 81.4% |
| 09 | 1824 | 2178 | 83.7% |
| 10 | 2368 | 2798 | 84.6% |

Project 03 was added in v0.8.0 with mutation targets covering its kinematics, guidance,
route, geofence, obstacle guard, safety gate, mission state machine, session, and
supervisor. Project 04 was added in v0.9.0 with mutation targets covering geometry,
measurement gating/health, robust triangulation, multi-target tracking, perimeter
assessment, session, and supervisor. Project 05 targets geometry, measurement gating/health,
planar Kalman filter, integrity/fault exclusion, session, and supervisor; its final local
baseline recorded 1777 killed and 284 surviving mutants out of 2061 with no timeouts.
Project 06 targets clock math, measurement gating/health, clock filter, integrity/fault
exclusion/holdover, session, and supervisor. Its final local baseline recorded 1732
killed and 139 surviving mutants out of 1872, with 1 tool-classified suspicious mutant and
no timeouts. Survivor triage added tests for inclusive/strict threshold boundaries,
configuration propagation, event snapshot identity, rejected-sample preservation,
dataclass numeric coercion, reference-before-backup ordering, reset/recovery counter
transitions, and supervisor/session clock and file-handle contracts. The remaining
survivors are predominantly validation/diagnostic text and case changes,
`require_finite` field-label changes, equivalent falsy or internal-state variants, and
partial-initialization guards that cannot occur through the public API. The one suspicious
mutant changes the JSONL append mode open flag; it is not counted as killed. Project 07
targets clock math, microphone-array geometry/robust bearing solver, TDOA measurement
gating/health, acoustic integrity/fault exclusion, session, and supervisor. Its local
baseline recorded 2022 killed and 413 surviving mutants out of 2442 (82.8%), with 6
timeouts and 1 tool-classified suspicious mutant, no skipped mutants. A first-pass
survivor triage found survivors predominantly in validation/diagnostic text and casing,
`require_finite` field labels, error-detail changes, and equivalent optional/default
argument variants (`strict=None`, omitted optional arguments), plus dataclass validation
message and small reset/process/solver internal-state variants not distinguished by
current tests. The 6 timeouts are in `predict_tdoa_s`; the suspicious mutant changes
`_last_timestamp_s` to `None` in an initializing process path and is not counted as
killed. Project 08 targets clock math, horizontal-field geometry/heading solver, field-vector
measurement gating/health, magnetic integrity/fault exclusion, session, and supervisor. Its
local baseline recorded 2027 killed and 422 surviving mutants out of 2491 (81.4%), with 41
timeouts and 1 tool-classified suspicious mutant, no skipped mutants. A first-pass survivor
triage found survivors predominantly in validation/diagnostic text and `require_finite`
labels, error-detail/`None` arguments, equivalent optional/default or `strict=None`
variants, and dataclass-validation messages, with smaller reset/process/solver internal-state
variants not distinguished by current tests. The 41 timeouts are in dataclass
validation-label mutants (`HeadingSolverConfig.__post_init__` and
`MagneticObservation.__post_init__`); the suspicious mutant removes the `bx_ut` error detail
in `solve_heading` and is not counted as killed. No additional targeted tests were added
after this baseline; remaining survivors should be reviewed before treating mutation
coverage as a fault-detection measure. The baseline is not used as a release gate.
Project 09 targets clock math, vertical helpers/altitude solver, altitude measurement
gating/health, altitude integrity/fault exclusion, session, and supervisor. Its local
baseline recorded 1824 killed and 353 surviving mutants out of 2178 (83.7%), with 0 timeouts
and 1 tool-classified suspicious mutant, no skipped mutants. The 353 survivors are
concentrated in `altitude.py` (145), `integrity.py` (149), and `measurement.py` (52), with 8
in clock math/session/supervisor; they remain to be triaged in detail as missing tests versus
equivalent mutants. The suspicious mutant changes the `AltitudeSnapshot.__post_init__`
`residual_rms_m` field assignment to `RESIDUAL_RMS_M` and is not counted as killed. No
additional targeted tests were added after this baseline; remaining survivors should be
reviewed before treating mutation coverage as a fault-detection measure. The baseline is not
used as a release gate.
Project 10 targets clock math, quaternion/Euler attitude math and solver, attitude
measurement gating/health, attitude integrity/fault exclusion, session, and supervisor. Its
local baseline recorded 2368 killed and 425 surviving mutants out of 2798 (84.6%), with 5
timeouts, 0 tool-classified suspicious mutants, and no skipped mutants. The 425 survivors
are concentrated in `attitude.py` (185), `integrity.py` (161), and `measurement.py` (67),
with 6 in clock math and 6 in session/supervisor; they remain to be triaged in detail as
missing tests versus equivalent mutants. The 5 timeouts are in
`AttitudeSolution.__post_init__` validation-label mutants. No additional targeted tests were
added after this baseline; remaining survivors should be reviewed before treating mutation
coverage as a fault-detection measure. The baseline is not used as a release gate.

Baselines were recorded locally with the same mutmut/Python versions. Mutation testing is a
baseline/review aid, not evidence of hardware, flight, launcher, driving, RF, navigation,
timing, acoustic, magnetic, barometric-altitude, inertial/attitude, or field safety.

## 2.2 Fault-injection matrix

| Injected fault | Expected safe behavior |
| :--- | :--- |
| Heartbeat stops | Supervisor becomes `STALE`; entry point takes safe path |
| Clock moves backwards | Supervisor latches `FAULT` |
| Invalid/NaN clock | Supervisor latches `FAULT` |
| Missing target | Payload `SAFE`; looming history cleared |
| Stale ToF | Closing speed zeroed; trigger blocked |
| NaN/out-of-range range | Trigger blocked with a stable reason |
| Invalid config mapping | `RuntimeConfig` rejects wrong types, unknown keys, and missing code revisions before a run can claim evidence |
| Missing code revision | `RuntimeSession` aborts before the entry point opens hardware |
| Event sink failure | Logging error propagates; the event is not recorded as successfully persisted and the entry point takes its safe path |
| Optional hardware dependency missing | Concrete adapter raises a fail-closed error before a command is sent |
| Missing/stale/future range sample | Obstacle guard blocks; UGV stops and enters `SAFE` |
| Low battery or excessive tilt | UGV safety gate stops and enters `SAFE` |
| Geofence breach | UGV safety gate stops and enters `SAFE` |
| Malformed or timed-out serial frame | Rover adapter returns no telemetry/range; UGV stops; `finally` sends `S` |
| Serial read/write failure | `HardwareIOError` propagates; entry point `finally` attempts `S` and closes the port |
| Stale/future bearing measurements | RF gate rejects all reports; no tracks and no alerts |
| Missing/stale sensor reports | Sensor health marks node stale/unknown; tracks coast then are lost; no new alert |
| Poor-geometry or outlier bearing | Fusion fails closed or drops the outlier; no bad track update/alert |
| Supervisor fault during passive watch | Scenario ends `DEGRADED`, emits `perimeter.degraded`, and suppresses new alerts |
| Malformed/oversized/unknown-key UDP datagram | Gateway records decode error and drops it; valid samples still scan |
| UDP bind/receive/close failure | Gateway raises `HardwareIOError`; entry point returns nonzero and closes socket/event sink |
| Stale/future/out-of-order GNSS or odometry measurements | Measurement gate rejects all reports with stable reason; no filter update or accepted count |
| GNSS step fault or odometry velocity fault | Repeated out-of-gate innovations declare the source fault; quarantined while faulted; recover only after consecutive recovery hits |
| GNSS/odometry outage or excessive covariance | Stale absolute position degrades and dead reckoning is not trusted `NOMINAL`; covariance above limit latches `UNTRUSTED` and the scenario stops |
| Supervisor fault before first fix or during run | Final state is `DEGRADED` with supervisor reason; loop stops; no scan after fault |
| Invalid navigation CLI/filter configuration | Entry point exits `2`; invalid snapshot/filter state raises and fails closed with no hardware/output path available |
| Stale/future/unknown timing-offset measurements | Timing gate rejects all reports with stable reason; no filter update or accepted count; monitor remains initializing when no reference initializes |
| Timing offset step fault or drift anomaly | Repeated out-of-gate innovations declare the source fault; quarantined while faulted; recover only after consecutive recovery hits |
| Primary timing-reference outage or excessive covariance | Bounded `HOLDOVER` is reported while age is below the horizon; covariance limit or holdover horizon latches `UNTRUSTED` and the scenario stops |
| Combined primary/backup timing outage | Covariance/holdover limit latches `UNTRUSTED` and stops; no locked timing solution is reported |
| Invalid timing CLI/filter configuration | Entry point exits `2`; invalid snapshot/filter state raises and fails closed with no system-clock or output path available |
| Stale/future/unknown/reference-mismatched/duplicate acoustic TDOA sample | Acoustic gate rejects with stable reason; no solver update or accepted count; monitor remains `INITIALIZING` when no scan initializes |
| Acoustic channel residual bias/outlier | Pair-seeded solver/limit rejects outlier; repeated residual rejects declare and quarantine channel; recover only after consecutive recovery hits |
| Acoustic degenerate array/solver failure, uncertainty exceedance, or bearing jump | Solver/geometry/limit failures latch `UNTRUSTED` with bearing metrics omitted; scenario stops and exits nonzero |
| Invalid acoustic CLI/monitor configuration | Entry point exits `2`; invalid snapshot/monitor state raises and fails closed with no audio-capture or output/actuator path available |
| Stale/future/unknown/duplicate/over-uncertain/low-quality/implausible-magnitude magnetic field sample | Magnetic gate rejects with stable reason; no solver update or accepted count; monitor remains `INITIALIZING` when no scan initializes |
| Magnetic channel vector residual bias/outlier | Pair-seeded solver/limit rejects outlier including during initialization; repeated residual rejects declare and quarantine channel; recover only after consecutive recovery hits |
| Magnetic invalid solver/heading uncertainty exceedance/heading jump/invalid clock | Invalid observation, magnitude, non-finite solver/limit failures latch `UNTRUSTED` with heading metrics omitted; scenario stops and exits nonzero |
| Invalid magnetic CLI/monitor configuration | Entry point exits `2`; invalid snapshot/monitor state raises and fails closed with no magnetometer-driver/field-generation or output/actuator path available |
| Stale/future/unknown/duplicate/over-uncertain/low-quality/out-of-range altitude sample | Altitude gate rejects with stable reason; no solver update or accepted count; monitor remains `INITIALIZING` when no scan initializes |
| Altitude channel scalar residual bias/outlier | Pair-seeded solver/limit rejects outlier including during initialization; repeated residual rejects declare and quarantine channel; recover only after consecutive recovery hits |
| Altitude invalid observation/non-finite solver/altitude uncertainty exceedance/altitude jump/invalid clock | Invalid observation, non-finite solver/limit failures latch `UNTRUSTED` with altitude metrics omitted; scenario stops and exits nonzero |
| Invalid altitude CLI/monitor configuration | Entry point exits `2`; invalid snapshot/monitor state raises and fails closed with no barometer-driver/flight-controller/pressure-conversion or output/actuator path available |
| Stale/future/unknown/duplicate/over-uncertain/low-quality/out-of-range roll/pitch attitude sample | Attitude gate rejects with stable reason; no solver update or accepted count; monitor remains `INITIALIZING` when no scan initializes |
| Attitude channel yaw step bias or geodesic residual outlier | Pair-seeded quaternion solver/geodesic residual limit rejects outlier including during initialization; repeated residual rejects declare and quarantine channel; recover only after consecutive recovery hits |
| Attitude invalid observation/non-finite solver/attitude uncertainty exceedance/attitude jump/invalid clock | Invalid observation, non-finite solver/implausible-pitch/limit failures latch `UNTRUSTED` with attitude metrics omitted; scenario stops and exits nonzero |
| Invalid attitude CLI/monitor configuration | Entry point exits `2`; invalid snapshot/monitor state raises and fails closed with no IMU-driver/flight-controller/raw-inertial-acquisition or output/actuator path available |

## 3. UGV kinematic simulation (Project 03)

This is pure software simulation, not SITL, bench, or field evidence.

1. From `stage-1/03-autonomous-ground-patrol-ugv/`, install the dev extra and run:
   ```bash
   python3 src/sim_patrol.py --steps 800 --output logs/sim/summary.json
   ```
2. Set `PATROL_EVENT_LOG=logs/sim/events.jsonl` to record the event stream; set
   `PATROL_CODE_REVISION` when running outside a git checkout.
3. Repeat with `--battery-v 10.0`, `--tilt-rad 0.9`, `--range-m 0.3`, and `--no-range`.
   Each fault-injection run exits non-zero and reports `final_state: "SAFE"`,
   `returned_home: false`, and `command_count: 0` with the corresponding reason.
4. Record the summary, event-log path, step count, and reason strings.

Acceptance: default run reaches `IDLE` with `route_complete: true` and `returned_home: true`;
fault runs stop before any wheel command; event JSONL contains one object per line and the
`evidence_level` is `sim`. Do not label these outputs as bench or field validation.

## 3.1 Passive RF perimeter simulation (Project 04)

This is a deterministic bearing-only software simulation, not RF front-end, bench, or field
evidence. The package and simulation use only the Python standard library and never access a
radio or transmit.

1. From `stage-1/04-passive-rf-perimeter/`, install the dev extra and run:
   ```bash
   python3 src/sim_perimeter.py --steps 80 --dt 0.5 --output logs/sim/summary.json
   ```
2. Set `RFPERIM_EVENT_LOG=logs/sim/events.jsonl` to record the event stream; set
   `RFPERIM_CODE_REVISION` when running outside a git checkout.
3. Repeat with `--stale-measurements`, `--future-measurements`, and enough
   `--outage-sensor` flags to leave fewer than two active sensors. Each fault-injection run
   exits non-zero with no confirmed tracks or alert transitions.
4. Record the summary, event-log path, seed, noise sigma, code revision, accepted/rejected
   counts, track lifecycle counts, alert transitions, and zone states.
5. Confirm the summary note states that this is passive bearing-only simulation only, not RF
   hardware, bench, or field validation. A single-sensor outage may reduce alert certainty
   because the uncertainty margin grows; do not disable the uncertainty check to force an
alert.

Acceptance: the default run reaches `final_state: "COMPLETE"`, confirms the two simulated
emitters, reports `highest_alert: "alert"` after the converging emitter enters the protected
zone, emits alert/clear events without any effector output, and writes one complete JSON
object per JSONL line with `evidence_level: "sim"`. Stale/future/insufficient-sensor runs
reject measurements and produce no alerts. With only two sensors and multiple persistent
emitters, cross-target ghost intersections remain a documented geometric limitation; the
three-sensor default uses multi-sensor support scoring to avoid confirming such ghosts.

## 3.2 Receive-only UDP gateway seam (Project 04)

The UDP gateway is an I/O seam only and is tested with fake sockets; no physical RF sensor
node, packet timing, antenna geometry, or network-security deployment has been validated.

1. Run the automated gateway tests and confirm malformed JSON/UTF-8, unknown keys, missing
   fields, wrong types, non-finite numbers, oversized/budget limits, bind failure, receive
   timeout/error, close failure, and closed-gateway paths.
2. Verify the architecture test rejects `.send(`, `.sendto(`, and `.sendall(` in all source
   files and requires the socket import to stay lazy inside `network_io.py`.
3. On an isolated localhost/lab network only and after legal/spectrum review, run:
   ```bash
   RFPERIM_CODE_REVISION=<revision> python3 src/gateway_perimeter.py \
     --bind 127.0.0.1 --port 5055 --steps 120 --evidence-level bench
   ```
4. Feed only authorized passive bearing-node datagrams using the strict JSON schema in
   `stage-1/04-passive-rf-perimeter/README.md`; sensor positions remain locally configured.
5. Record decode-error counts, socket/port, evidence level, events, tracks, alerts, and any
   failure exit codes. Do not connect transmit-capable hardware, a jammer, or an effector.

Acceptance: no send call exists; malformed data is dropped and logged; valid bounded data is
gated and tracked; bind/receive/close failures fail closed. Fake-socket tests are not bench
or field evidence.

## 3.3 Navigation integrity simulation (Project 05)

This is deterministic planar GNSS/odometry simulation only, not receiver, antenna,
odometry hardware, RF interference, bench, field, or flight evidence. The package and
simulation use only the Python standard library and have no receiver, network, RF, or
control/actuator interface.

1. From `stage-1/05-navigation-integrity-monitor/`, install the dev extra and run:
   ```bash
   python3 src/sim_nav_integrity.py --steps 80 --dt 0.5 --output logs/sim/summary.json
   ```
2. Set `NAVINT_EVENT_LOG=logs/sim/events.jsonl` to record the event stream; set
   `NAVINT_CODE_REVISION` when running outside a git checkout.
3. Confirm the default run emits one fault declaration and one recovery after the GNSS step
   fault ends, records `highest_mode: "DEGRADED"`, finishes `final_mode: "NOMINAL"`, and
   exits `0`. Record seed, noise, step threshold, recovery streak, accepted/rejected counts,
   and final error.
4. Repeat with `--stale-measurements`, `--future-measurements`, and
   `--gnss-outage-start 0 --gnss-outage-duration 30`. Each must exit non-zero, not claim a
   trusted solution, and show rejected reasons.
5. Run a combined GNSS/odometry outage (for example `--steps 40 --gnss-outage-start 5
   --gnss-outage-duration 35 --odometry-outage-start 5 --odometry-outage-duration 35`) and
   confirm covariance exceedance latches `UNTRUSTED` and the scenario stops.
6. Run with `--gnss-step-duration 0` and confirm a no-fault nominal run.
7. Record the summary, event-log path, code revision, mode/fault/recovery transitions, and
   the explicit non-hardware note. Confirm events are one JSON object per line with
   `evidence_level: "sim"`.

Acceptance: the default run recovers to `NOMINAL` after exclusion; invalid/stale/future and
insufficient-sensor runs fail closed; no actuator/network/RF output exists; geometry is
local planar north/east metres, and no receiver or geodesic navigation claim is made.
GNSS/odometry bench work must follow the
[bring-up and evidence-boundary checklist](../stage-1/05-navigation-integrity-monitor/docs/bringup_and_evidence_boundary.md).

## 3.4 Timing integrity simulation (Project 06)

This is deterministic local timing-offset/holdover simulation only, not PPS/NTP network,
GNSS/timing receiver, oscillator, antenna, RF, system-clock write, bench, field, or
certification evidence. The package and simulation use only the Python standard library
and have no receiver, network, RF, system-clock or control/actuator interface.

1. From `stage-1/06-passive-timing-integrity-monitor/`, install the dev extra and run:
   ```bash
   python3 src/sim_timing_integrity.py --steps 80 --dt 0.5 --output logs/sim/summary.json
   ```
2. Set `TIMINGINT_EVENT_LOG=logs/sim/events.jsonl` to record the event stream; set
   `TIMINGINT_CODE_REVISION` when running outside a git checkout.
3. Confirm the default run emits one primary-source fault declaration, one recovery, and one
   holdover entry after the offset step fault, records `highest_mode: "HOLDOVER"`, finishes
   `final_mode: "LOCKED"`, and exits `0`. Record seed, noise, step fault window/threshold,
   recovery streak, holdover horizon, accepted/rejected counts, and final error.
4. Repeat with `--stale-measurements`, `--future-measurements`, and
   `--reference-outage-start 0 --reference-outage-duration 30`. Each must exit non-zero and
   must not claim a locked timing solution; stale/future runs remain `INITIALIZING`.
5. Run a longer primary-reference outage (for example `--steps 40
   --reference-outage-start 5 --reference-outage-duration 35`) and confirm bounded
   `HOLDOVER` followed by latched `UNTRUSTED` with a holdover/covariance reason and loop
   stop. Repeat with matching `--backup-outage-start 5 --backup-outage-duration 35` to
   confirm the combined outage latches `UNTRUSTED` instead of reporting locked timing.
6. Run with `--reference-step-duration 0` and confirm a no-fault `LOCKED` run.
7. Record the summary, event-log path, code revision, mode/fault/recovery/holdover
   transitions, and the explicit non-hardware note. Confirm events are one JSON object per
   line with `evidence_level: "sim"`.

Acceptance: the default run returns to `LOCKED` after exclusion/recovery; stale/future and
outage runs fail closed; no system-clock write, network, RF, or actuator output exists;
offsets are local offset seconds and no PPS/NTP/traceable-time/clock-discipline claim is
made. Timing bench work must follow the
[bring-up and evidence-boundary checklist](../stage-1/06-passive-timing-integrity-monitor/docs/bringup_and_evidence_boundary.md).

## 3.5 Acoustic-bearing simulation (Project 07)

This is deterministic planar-wavefront TDOA simulation only, not audio capture, waveform,
microphone/array, RF, bench, field, SITL, or localization-certification evidence. The
package and simulation use only the Python standard library and have no audio-capture,
raw-audio persistence, microphone, network, RF, or control/actuator interface.

1. From `stage-1/07-passive-acoustic-bearing-monitor/`, install the dev extra and run:
   ```bash
   python3 src/sim_acoustic_bearing.py --steps 100 --dt 0.25 --output logs/sim/summary.json
   ```
2. Set `ACOUSTIC_EVENT_LOG=logs/sim/events.jsonl` to record the event stream; set
   `ACOUSTIC_CODE_REVISION` when running outside a git checkout.
3. Confirm the default run emits one `MIC2` channel-fault declaration, one recovery, three
   mode events, `highest_mode: "DEGRADED"`, finishes `final_state: "COMPLETE"` plus
   `final_mode: "MONITORING"`, and exits `0`. Record seed, array geometry, bearing/rate,
   noise/uncertainty, step-fault window/bias, residual/uncertainty/jump limits, accepted/
   rejected counts, and final bearing error.
4. Repeat with `--stale-measurements` and `--future-measurements`. Each must exit non-zero,
   remain `INITIALIZING`, report no bearing solution, and show rejected reasons.
5. Run a tight `--bearing-jump-gate-deg` (for example `--steps 10 --bearing-jump-gate-deg
   0.0001`) and a tight `--max-bearing-std-deg`; both must latch `UNTRUSTED`, emit
   `acoustic.untrusted-latched`, stop the loop, and exit `1`.
6. Run `--steps 60 --fault-start 5 --fault-duration 60` and confirm a persistent channel
   fault ends `DEGRADED` with nonzero exit; run a channel outage with
   `--outage-channel MIC2 --outage-start 5 --outage-duration 10` and confirm remaining
   healthy channels can still solve or the monitor fails closed, without raw audio.
7. Record the summary, event-log path, code revision, mode/fault/recovery transitions, and
   the explicit non-audio/non-hardware note. Confirm events are one JSON object per line
   with `evidence_level: "sim"`.

Acceptance: the default run recovers to `MONITORING` after channel quarantine/recovery;
stale/future, persistent fault, jump, and uncertainty runs fail closed; no audio-capture,
raw-audio storage, network, RF, or actuator output exists; coordinates are local planar
east/north metres, TDOA observations are local scalars, and no waveform/microphone/array or
localization claim is made. Acoustic bench work must follow the
[bring-up and evidence-boundary checklist](../stage-1/07-passive-acoustic-bearing-monitor/docs/bringup_and_evidence_boundary.md).

## 3.6 Magnetic-heading simulation (Project 08)

This is deterministic horizontal magnetic-field vector simulation only, not magnetometer
hardware access, sensor calibration, magnetic-bench/field, anomaly-detection, RF, SITL, or
navigation-certification evidence. The package and simulation use only the Python standard
library and have no magnetometer-driver, I2C/SPI, field-generation/cancellation, coil,
anomaly-targeting, network, RF, or control/actuator interface.

1. From `stage-1/08-passive-magnetic-heading-monitor/`, install the dev extra and run:
   ```bash
   python3 src/sim_magnetic_heading.py --steps 100 --dt 0.25 --output logs/sim/summary.json
   ```
2. Set `MAGNETIC_EVENT_LOG=logs/sim/events.jsonl` to record the event stream; set
   `MAGNETIC_CODE_REVISION` when running outside a git checkout.
3. Confirm the default run emits one `MAG2` channel-fault declaration, one recovery, three
   mode events, `highest_mode: "DEGRADED"`, finishes `final_state: "COMPLETE"` plus
   `final_mode: "MONITORING"`, and exits `0`. Record seed, channel count/axes, initial
   heading/rate, declination, field strength, noise/uncertainty, step-fault window/vector
   bias, residual/uncertainty/jump limits, accepted/rejected counts, and final heading
   error.
4. Repeat with `--stale-measurements` and `--future-measurements`. Each must exit non-zero,
   remain `INITIALIZING`, report no heading solution, and show rejected reasons.
5. Run a tight `--heading-jump-gate-deg` (for example `--steps 10 --heading-jump-gate-deg
   0.0001`) and a tight `--max-heading-std-deg`; both must latch `UNTRUSTED`, emit
   `magnetic.untrusted-latched`, stop the loop, and exit `1`.
6. Run `--steps 60 --fault-start 5 --fault-duration 60` and confirm a persistent channel
   fault ends `DEGRADED` with nonzero exit; run a channel outage with
   `--outage-channel MAG2 --outage-start 5 --outage-duration 10` and confirm remaining
   healthy channels can still solve or the monitor fails closed, without raw sensor dumps.
7. Record the summary, event-log path, code revision, mode/fault/recovery transitions, and
   the explicit non-magnetometer/non-field-generation note. Confirm events are one JSON
   object per line with `evidence_level: "sim"`.

Acceptance: the default run recovers to `MONITORING` after channel quarantine/recovery;
stale/future, persistent fault, jump, and uncertainty runs fail closed; no magnetometer
driver, I2C/SPI, field generation/cancellation, raw sensor dump, network, RF, or actuator
output exists; field vectors are local body-frame horizontal components in microtesla,
declination is east-positive, and no calibrated-compass/magnetometer/field-generation or
navigation claim is made. Magnetic bench work must follow the
[bring-up and evidence-boundary checklist](../stage-1/08-passive-magnetic-heading-monitor/docs/bringup_and_evidence_boundary.md).

## 3.7 Altitude-integrity simulation (Project 09)

This is deterministic local scalar-altitude simulation only, not barometer or
pressure-sensor hardware access, pressure-to-altitude conversion, temperature compensation,
sensor calibration, radar/lidar/GNSS input, terrain awareness, barometric bench/field, SITL,
flight-controller, or certified vertical-navigation evidence. The simulator emits configured
local scalar altitudes with positive one-sigma uncertainty and quality; it models noise,
linear vertical motion, timestamp offsets, channel outages, and scalar channel step biases,
and has no barometer driver, I2C/SPI, radar/lidar, GNSS, terrain, raw-pressure persistence,
network, or actuator seam.

To reproduce the default run:

1. From `stage-1/09-passive-altitude-integrity-monitor/`, install the dev extra and run:

   ```bash
   python3 src/sim_altitude_integrity.py --steps 100 --dt 0.25 --output logs/sim/summary.json
   ```

   The default injects a `BAR2` +18 m step bias at steps 25–36 with four logical channels,
   initial local altitude 120 m, vertical rate +0.8 m/s, 0.4 m noise sigma, and 0.6 m
   declared uncertainty. The expected result is final state `COMPLETE`, final mode
   `MONITORING`, highest mode `DEGRADED`, one channel-fault declaration, one recovery, and
   three mode events. Exit code `0` requires `COMPLETE` and `MONITORING`.
2. Inject stale and future timestamps with `--stale-measurements` and
   `--future-measurements`; the gate rejects all observations, the monitor remains
   `INITIALIZING`, and the entry point exits nonzero.
3. Tighten the altitude-jump gate (`--steps 10 --altitude-jump-gate-m 0.0001`); the
   uncertainty/jump check latches `UNTRUSTED`, emits `altitude.untrusted-latched`, stops the
   loop, and exits `1`.
4. Tighten the uncertainty limits (`--steps 10 --alert-altitude-std-m 0.05
   --max-altitude-std-m 0.1`); the altitude standard-deviation limit latches `UNTRUSTED`
   and stops the loop.
5. Use a channel outage (`--outage-channel BAR2 --outage-start 5 --outage-duration 10`) and
   a persistent channel fault (`--steps 60 --fault-start 5 --fault-duration 60`); confirm
   remaining healthy channels solve or the monitor fails closed, and a persistent fault ends
   `DEGRADED` with exit `1` rather than claiming `MONITORING`.
6. Confirm summary and JSONL events carry the recorded code revision, configuration hash,
   `sim` evidence label, and non-barometer/non-pressure-sensor note.

A successful run is `sim` evidence only; no barometer, pressure-sensor, calibrated-altimeter,
radar/lidar, GNSS, vertical-navigation, bench, field, or certified claim is made. Barometric
bench work must follow the
[bring-up and evidence-boundary checklist](../stage-1/09-passive-altitude-integrity-monitor/docs/bringup_and_evidence_boundary.md).

## 3.8 Attitude-integrity simulation (Project 10)

This is deterministic local quaternion-attitude simulation only, not IMU, gyroscope,
accelerometer, or magnetometer hardware access, raw inertial-sample acquisition, gyro
integration, bias/scale/misalignment calibration, AHRS fusion, magnetometer/GNSS aiding,
inertial bench/field, SITL, flight-controller, or certified attitude/navigation evidence.
The simulator emits configured local intrinsic yaw-pitch-roll attitudes in radians with
positive one-sigma uncertainty and quality; it models per-axis Gaussian attitude noise,
linear synthetic Euler motion, timestamp offsets, channel outages, and a yaw channel step
bias, and has no IMU driver, I2C/SPI, raw-inertial persistence, network, or actuator seam.

To reproduce the default run:

1. From `stage-1/10-passive-attitude-integrity-monitor/`, install the dev extra and run:

   ```bash
   python3 src/sim_attitude_integrity.py --steps 100 --dt 0.25 --output logs/sim/summary.json
   ```

   The default injects an `IMU2` +0.45 rad yaw step bias at steps 25–36 with four logical
   channels, initial roll/pitch/yaw 0.08/-0.04/0.20 rad, rates +0.03/+0.02/+0.06 rad/s,
   0.008 rad per-axis noise sigma, and 0.012 rad declared uncertainty. The expected result
   is final state `COMPLETE`, final mode `MONITORING`, highest mode `DEGRADED`, one
   channel-fault declaration, one recovery, three mode events, 387 accepted and 13 rejected
   measurements, and a final attitude error of about 0.0036 rad against simulated truth.
   Exit code `0` requires `COMPLETE` and `MONITORING`.
2. Inject stale and future timestamps with `--stale-measurements` and
   `--future-measurements`; the gate rejects all observations, the monitor remains
   `INITIALIZING`, and the entry point exits nonzero.
3. Tighten the attitude-jump gate (`--steps 10 --attitude-jump-gate-rad 0.0001`); the jump
   check latches `UNTRUSTED`, emits `attitude.untrusted-latched`, stops the loop, and exits
   `1`.
4. Tighten the uncertainty limits (`--steps 10 --alert-attitude-std-rad 0.001
   --max-attitude-std-rad 0.002`); the attitude standard-deviation limit latches `UNTRUSTED`
   and stops the loop.
5. Use a channel outage (`--outage-channel IMU1 --outage-start 0 --outage-duration 10`) and
   a persistent channel fault (`--steps 30 --fault-duration 50`); confirm remaining healthy
   channels solve or the monitor fails closed, and a persistent fault ends `DEGRADED` with
   exit `1` rather than claiming `MONITORING`.
6. Confirm summary and JSONL events carry the recorded code revision, configuration hash,
   `sim` evidence label, and non-IMU/non-inertial-sensor note. Confirm recovery cadence is
   compatible with expected per-scan attitude change because quarantine recovery has no
   motion compensation.

A successful run is `sim` evidence only; no IMU, gyroscope, accelerometer, magnetometer,
calibrated-AHRS, attitude/navigation, bench, field, or certified claim is made. Inertial
bench work must follow the
[bring-up and evidence-boundary checklist](../stage-1/10-passive-attitude-integrity-monitor/docs/bringup_and_evidence_boundary.md).

## 4. SITL validation (Project 01)

The checked-in helpers pin the connection endpoint, parameter file, sysid, and speedup so a
run can be reproduced. They do not themselves prove a run happened.

1. From `stage-1/01-autonomous-ibvs-uav/`, check the launch commands without starting processes:
   ```bash
   ./scripts/start_headless_sim.sh --dry-run
   ./scripts/start_ardupilot_sitl.sh --dry-run
   ./scripts/run_ibvs_sitl.sh --dry-run
   ```
2. Start the headless Gazebo server with `./scripts/start_headless_sim.sh`.
3. Start ArduCopter SITL with `./scripts/start_ardupilot_sitl.sh` and confirm heartbeat and
   parameter load.
4. Set `IBVS_CODE_REVISION` if running outside a git checkout; optionally override
   `IBVS_SITL_SEED`, `IBVS_RUN_ID`, or `IBVS_LOG_DIR`.
5. Run `./scripts/run_ibvs_sitl.sh`. The helper writes `manifest.json`, `events.jsonl`, and
   `summary.json` under `logs/sitl/<run-id>/` by default. The manifest records the seed,
   code revision, fixed connection, and evidence level; the summary is produced by
   `python3 -m ibvs_uav.metrics <events.jsonl>`.
6. Record: takeoff altitude, time to first lock, terminal altitude/range, mode changes,
   payload state transitions, supervisor transitions, event-log path, summary path, and any
   MAVLink errors.
7. Repeat with target offset, target loss, and `q` abort to verify search/RTL behavior.

Acceptance: no payload arm event before the altitude/centering gate; commands remain within
configured bounds; terminal event occurs once; RTL is requested on exit; the manifest and
summary refer to the same run ID and code revision.

> **Status:** the scripts are syntax-checked and dry-run tested. No live Gazebo/ArduPilot
> run has been recorded for this revision, so no SITL result is claimed here.

## 5. Replay validation (Project 02)

Record short clips with a target approaching, a person walking, a stationary drone, and a
camera shake. Replay each clip through the pure harness:

```bash
helmet-cuas-replay replay.csv
```

The repository currently ships **synthetic** positive/negative fixtures under
`stage-1/02-helmet-cuas-net-launcher/scenarios/` and `stage-1/01-autonomous-ibvs-uav/scenarios/`; these are
software regression inputs, not recorded sensor or flight data. Replace or supplement them
with licensed recordings when camera/SITL data collection is available.

The CSV format is `timestamp_s,area_px,distance_m`; empty cells represent a missing target
or range sample. Log for each step:

- contour area sequence and looming ratio;
- ToF distance and timestamp;
- closing speed and TTC;
- trigger decision and reason string.

Acceptance: approaching fast target may trigger only after all gates; people/stationary
targets/stale ToF never trigger.

## 6. Bench validation (hardware)

### Project 01

- [ ] Payload servo disconnected from flight battery; observe PWM at boot and on target loss.
- [ ] Verify `SAFE`/`ARMED` endpoints with a servo tester before linkage connection.
- [ ] Confirm altitude source and `GLOBAL_POSITION_INT` timestamp behavior.
- [ ] Verify MAVLink mode, arm, takeoff, velocity, and servo command framing with a
      flight-controller bench setup.
- [ ] Verify failsafe/RTL mode with propellers removed.
- [ ] Confirm payload remains safe on telemetry loss, supervisor stale/fault, and event-sink
      failure.

### Project 02

- [ ] Remove CO₂ cartridge and disconnect the valve linkage.
- [ ] Verify servo starts at safe duty and returns to safe after a commanded pulse.
- [ ] Measure pulse width at the servo with an oscilloscope/logic analyzer.
- [ ] Verify ToF timing budget, I²C address, and stale-reading behavior.
- [ ] Verify the real ToF adapter clears interrupts and returns safe on read failure.
- [ ] Verify physical Safe/Arm switch independently blocks actuation.
- [ ] Check center of gravity and rail rigidity with the cartridge absent, then inert dummy.

### Project 03

- [ ] Raise the drive wheels and use a fused supply with an independent emergency stop.
- [ ] Verify microcontroller firmware clamps wheel commands and has a serial watchdog that
      stops motors on host loss (not included in this repository).
- [ ] Verify motor direction, left/right sign convention, and `S` stop command.
- [ ] Verify wheel speed scaling against the millimetre/second protocol.
- [ ] Verify pose yaw convention and battery/tilt scaling against the safety thresholds.
- [ ] Verify range sensor units, stop/clear thresholds, and missing/stale/future sample
      handling.
- [ ] Verify geofence boundary, route tolerance/dwell, return-home behavior, and safe exit
      on step limit.
- [ ] Run at low speed with a spotter and record summary plus JSONL events; do not disable a
      safety gate to make a run pass.

### Project 04 (receive-only; no RF hardware validated)

- [ ] Obtain legal/spectrum review; confirm all radios are receive-only and no transmit,
      jammer, launcher, or effector interface is connected.
- [ ] Measure/configure sensor local north/east positions and verify compass bearing
      zero/rotation convention with an authorized non-transmitting reference or shielded
      test source.
- [ ] Record per-node bearing bias/uncertainty and verify `sigma_rad`/quality rejection
      limits; never update sensor positions from network data.
- [ ] Verify host receive timestamps, node clock skew, freshness/future rejection, duplicate/
      reordered/lost packets, and malformed/oversized datagram handling.
- [ ] Confirm bind failure, receive timeout/error, closed socket, and `finally` cleanup
      return documented nonzero codes without stale processing.
- [ ] Confirm no send/transmit call and firewall-block unexpected outbound traffic.
- [ ] Review lack of datagram authentication/replay protection before any non-isolated
      network use.
- [ ] Validate alert/warning radii, uncertainty margin, confirmation hits, and clear
      hysteresis against an authorized synthetic/bench input set; confirm tentative,
      coasting, and over-uncertain tracks never alert; record observed outputs only after
      they occur.
- [ ] Follow the full
      [receive-only bring-up checklist](../stage-1/04-passive-rf-perimeter/docs/bringup_and_safety_checklist.md).

### Project 05 (passive, read-only; no receiver/odometry hardware validated)

- [ ] Obtain safety/legal/RF review; connect no actuator, motor, guidance, flight-control, or
      effector interface. Never generate real GNSS interference.
- [ ] Use only an authorized receiver/antenna/odometry setup and verify local north/east
      metre and metre/second conventions, signs, and coordinate conversion in test notes.
- [ ] Measure/configure position and velocity sigma and quality scales; verify timestamp
      monotonicity/shared clock assumptions and stale/future/sigma/quality rejection limits.
- [ ] Confirm unknown sources/kind mismatches cannot enter fusion and local source specs stay
      authoritative.
- [ ] Exercise authorized synthetic or locally injected position bias (not over-the-air
      GNSS interference) and confirm declaration, quarantine, and recovery hysteresis.
- [ ] Verify GNSS/odometry outage behavior, protection-level limits, dead-reckoning status,
      covariance exceedance latch, and explicit reset procedure.
- [ ] Confirm supervisor fault/degradation, fail-closed exit, finite JSON summary, and JSONL
      event evidence labelled `bench` only when a real bench run occurs; do not mislabel
      simulation or replay.
- [ ] Follow the full
      [passive bring-up and evidence-boundary checklist](../stage-1/05-navigation-integrity-monitor/docs/bringup_and_evidence_boundary.md).

### Project 06 (passive, read-only; no timing receiver/oscillator/system clock validated)

- [ ] Obtain safety/legal review; connect no system-clock setter, oscillator discipline
      input, network/NTP/PTP client, antenna, RF hardware, actuator, motor, flight-control,
      or effector interface. Never manipulate live timing services or generate RF
      interference.
- [ ] Use only an authorized passive timing source or captured offset feed and verify
      source-minus-local clock offset seconds and seconds-per-second sign/epoch conventions,
      local-clock monotonicity, and offset uncertainty/quality scales in test notes.
- [ ] Confirm unknown sources and kind mismatches cannot enter fusion and local source specs
      stay authoritative; verify stale/future/uncertainty/quality rejection limits.
- [ ] Exercise authorized synthetic or locally injected offset bias (not over-the-air RF or
      network interference) and confirm fault declaration, quarantine, and recovery
      hysteresis.
- [ ] Verify primary-source outage behavior, backup behavior, holdover reporting and
      horizon, protection-level limits, covariance exceedance latch, explicit reset, and
      supervisor fail-closed exit.
- [ ] Confirm finite JSON summary and JSONL event evidence are labelled `bench` only when a
      real passive bench run occurs; do not mislabel simulation or replay. Never connect the
      monitor to an oscillator or system-clock control API.
- [ ] Follow the full
      [passive timing bring-up and evidence-boundary checklist](../stage-1/06-passive-timing-integrity-monitor/docs/bringup_and_evidence_boundary.md).

### Project 07 (passive, read-only; no audio/microphone/array hardware validated)

- [ ] Obtain safety/privacy/legal review; connect no audio-capture or raw-audio-storage
      pipeline, network, RF hardware, actuator, motor, flight-control, effector, or
      surveillance/targeting/control interface. Never record raw audio or personal data,
      target/surveil people, or generate acoustic interference.
- [ ] Use only an authorized passive scalar-TDOA feed or locally injected simulation and
      verify node-minus-reference seconds sign convention, local east/north microphone
      coordinates, reference mic, and compass bearing convention in test notes.
- [ ] Confirm unknown nodes, reference mismatches, duplicate nodes, and non-collinear
      aperture requirements cannot enter solving; verify stale/future/uncertainty/quality
      rejection limits and channel online/stale/unknown health.
- [ ] Exercise authorized synthetic or locally injected TDOA bias (not acoustic
      interference) and confirm robust pair-seeded solving, channel fault declaration,
      quarantine, and consecutive recovery hysteresis.
- [ ] Verify degenerate geometry/solver failure, bearing uncertainty exceedance, bearing
      jump, invalid-clock latch, latched snapshot metrics omission, explicit reset, and
      supervisor fail-closed exit.
- [ ] Confirm finite JSON summary and JSONL event evidence are labelled `bench` only when a
      real passive scalar-TDOA bench run occurs; do not mislabel simulation or replay. Never
      connect the monitor to audio capture, raw-audio storage, network, or effector/control.
- [ ] Follow the full
      [passive acoustic bring-up and evidence-boundary checklist](../stage-1/07-passive-acoustic-bearing-monitor/docs/bringup_and_evidence_boundary.md).

### Project 08 (passive, read-only; no magnetometer/magnetic-bench hardware validated)

- [ ] Obtain safety/privacy/legal/hardware review; connect no magnetometer driver, I2C/SPI
      bus, field generator/coil, demagnetizer, network, RF hardware, actuator, motor,
      flight-control, effector, or surveillance/targeting/control interface. Never generate
      or cancel external magnetic fields, target anomalies, or retain location/personal data.
- [ ] Use only an authorized passive body-frame horizontal-field vector feed or locally
      injected simulation and verify microtesla units, body-forward/right axes, magnetic
      heading sign, east-positive declination, and isotropic uncertainty in test notes.
- [ ] Confirm channel alignment/calibration and hard/soft-iron and tilt assumptions are
      documented outside this prototype; verify unknown/duplicate channels, minimum three
      channels, field-magnitude range, and stale/future/uncertainty/quality rejection limits
      and channel online/stale/unknown health.
- [ ] Exercise authorized synthetic or locally injected vector bias (not field generation
      or interference) and confirm robust pair-seeded solving, initialization residual
      rejection, channel fault declaration, quarantine, and consecutive recovery hysteresis.
- [ ] Verify invalid-input/solver failure, heading uncertainty exceedance, heading jump,
      invalid-clock/residual-gate latch, latched snapshot metrics omission, explicit reset,
      and supervisor fail-closed exit.
- [ ] Confirm finite JSON summary and JSONL event evidence are labelled `bench` only when a
      real passive magnetometer-channel bench run occurs; do not mislabel simulation or
      replay. Never connect the monitor to field generation/cancellation, a network, or an
      effector/control loop.
- [ ] Follow the full
      [passive magnetic bring-up and evidence-boundary checklist](../stage-1/08-passive-magnetic-heading-monitor/docs/bringup_and_evidence_boundary.md).

### Project 09 (passive, read-only; no barometer/pressure-sensor/barometric-bench hardware validated)

- [ ] Obtain safety/privacy/legal/hardware review; connect no barometer or pressure-sensor
      driver, I2C/SPI bus, radar/lidar or GNSS receiver, terrain database, flight controller,
      autopilot, network, RF hardware, actuator, motor, or effector/control interface. Never
      use it as the sole altitude source, interfere with airspace systems, or retain raw
      pressure/temperature data or location/trajectory labels.
- [ ] Use only an authorized passive local scalar-altitude feed or locally injected
      simulation and verify metres above the documented vertical reference, positive
      one-sigma uncertainty in metres, quality in `(0, 1]`, monotonic timestamps, and channel
      alignment. Pressure-to-altitude conversion, reference-height/QNH/geoid handling,
      temperature compensation, and calibration must be documented outside this prototype.
- [ ] Confirm unknown/duplicate channels, minimum three channels, altitude range, and
      stale/future/uncertainty/quality rejection limits, plus channel online/stale/unknown
      health and no barometer-driver, pressure-conversion, or flight-controller path.
- [ ] Exercise authorized synthetic or locally injected scalar-altitude bias and outage
      feeds (not pressure/radar/lidar/GNSS/RF interference) and confirm robust pair-seeded
      solving, initialization residual rejection, channel fault declaration, quarantine, and
      consecutive recovery hysteresis.
- [ ] Verify invalid-input/solver failure, altitude uncertainty exceedance, altitude jump,
      invalid-clock/residual-gate latch, latched snapshot metrics omission, explicit reset,
      and supervisor fail-closed exit.
- [ ] Confirm finite JSON summary and JSONL event evidence are labelled `bench` only when a
      real passive barometric-channel bench run occurs; do not mislabel simulation or replay.
      Never connect the monitor to a flight controller, autopilot, network, or effector/control
      loop.
- [ ] Follow the full
      [passive altitude bring-up and evidence-boundary checklist](../stage-1/09-passive-altitude-integrity-monitor/docs/bringup_and_evidence_boundary.md).

### Project 10 (passive, read-only; no IMU/gyroscope/accelerometer/magnetometer/inertial-bench hardware validated)

- [ ] Obtain safety/privacy/legal/hardware review; connect no IMU, gyroscope, accelerometer,
      or magnetometer driver, I2C/SPI bus, raw-sample acquisition, calibration/AHRS fusion,
      magnetometer/GNSS aiding, flight controller, autopilot, network, RF hardware, actuator,
      motor, or effector/control interface. Never use it as the sole attitude source,
      interfere with airspace systems, or retain raw inertial data or location/trajectory
      labels.
- [ ] Use only an authorized passive local attitude feed or locally injected simulation and
      verify intrinsic Z-Y-X Euler angles in radians, active `R = Rz(yaw) @ Ry(pitch) @
      Rx(roll)`, scalar-last `(x, y, z, w)` quaternion order, canonical roll/pitch bounds,
      yaw wrap, positive one-sigma uncertainty in radians, quality in `(0, 1]`, monotonic
      timestamps, and channel alignment. Gyro integration, frame alignment, bias/scale
      calibration, and AHRS fusion must be documented outside this prototype.
- [ ] Confirm unknown/duplicate channels, minimum three channels, roll/pitch range, and
      stale/future/uncertainty/quality rejection limits, plus channel online/stale/unknown
      health and no IMU-driver, raw-acquisition, or flight-controller path.
- [ ] Exercise authorized synthetic or locally injected attitude/yaw bias and outage feeds
      (not GNSS/magnetometer/RF interference) and confirm robust pair-seeded quaternion
      solving, geodesic residual checks, initialization residual rejection, channel fault
      declaration, quarantine, and consecutive recovery hysteresis; verify recovery cadence
      versus expected per-scan attitude change.
- [ ] Verify invalid-input/solver failure, attitude uncertainty exceedance, attitude jump,
      invalid-clock/residual-gate latch, latched snapshot metrics omission, explicit reset,
      and supervisor fail-closed exit.
- [ ] Confirm finite JSON summary and JSONL event evidence are labelled `bench` only when a
      real passive inertial-channel bench run occurs; do not mislabel simulation or replay.
      Never connect the monitor to a flight controller, autopilot, network, or effector/control
      loop.
- [ ] Follow the full
      [passive attitude bring-up and evidence-boundary checklist](../stage-1/10-passive-attitude-integrity-monitor/docs/bringup_and_evidence_boundary.md).

## 7. Release checklist

- [ ] CI green on Python 3.10/3.11/3.12 for all ten packages.
- [ ] Strict `mypy` and 90% coverage gate pass for all ten packages.
- [ ] Unit tests cover every safety gate across all ten projects.
- [ ] No known credentials in tree/history.
- [ ] README limits match code constants.
- [ ] Hardware claims labeled with evidence level.
- [ ] Changelog updated.
