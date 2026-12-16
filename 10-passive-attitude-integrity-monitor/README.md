# 10 — Passive Attitude and Inertial-Channel Integrity Monitor

Research/education prototype for a **passive, read-only** local attitude and
inertial-channel integrity monitor. It consumes local roll/pitch/yaw attitude
observations in radians from simulated redundant inertial channels, gates each
observation, robustly solves a consensus orientation with unit quaternions and geodesic
residuals, declares and quarantines inconsistent channels, recovers them only after
consecutive consistent observations, tracks channel health, and latches `UNTRUSTED`
when solver, residual, attitude-uncertainty, attitude-jump, or clock integrity limits are
violated. It contains no IMU driver, gyroscope/accelerometer hardware access, I2C/SPI
bus access, magnetometer interface, GNSS interface, raw inertial sample acquisition,
RF interface, network client, flight-controller link, actuator, or control output.

> **Safety, legal, and scope**
>
> This is not a certified attitude, inertial-navigation, AHRS, or flight-control
> system. It must not be used as the sole attitude or navigation source, must not be
> connected to an autopilot, flight controller, actuator, or mission control loop, and
> must not access IMU, gyroscope, accelerometer, magnetometer, or hardware-bus devices
> from this repository. It does not open IMU registers, drive I2C/SPI buses, process
> magnetometer or GNSS signals, persist raw inertial samples, or command hardware. All
> results in this repository are deterministic **simulation** only.

---

## What is implemented

- `attitude_integrity.core` — pure Python, standard-library-only logic with no IMU,
  gyroscope/accelerometer, magnetometer, hardware-bus, flight-controller, network,
  socket, RF, GNSS, or actuator imports:
  - `clock_math.py`: finite scalar validation and non-negative age helpers.
  - `attitude.py`: angle wrapping, unit quaternion and intrinsic Z-Y-X Euler
    conversions, geodesic quaternion residuals, and a robust multi-channel attitude
    consensus solver with exhaustive two-observation seeding, hard residual inlier
    gating, and Huber IRLS refinement.
  - `measurement.py`: read-only attitude observation/config types, deterministic
    measurement gate with stable rejection reasons, and per-channel online/stale/unknown
    health monitoring.
  - `integrity.py`: fail-closed `AttitudeIntegrityMonitor` with initialization,
    residual channel-fault declaration, quarantine, consecutive recovery hysteresis,
    attitude uncertainty/jump limits, latched `UNTRUSTED` mode, immutable
    snapshots/events, and explicit `reset()`.
- `attitude_integrity.runtime` — stdlib-only clock, validated configuration/fingerprint,
  versioned JSONL events, heartbeat supervisor, and `RuntimeSession` bootstrap.
- `attitude_integrity.adapters` — read-only `AttitudeObservationSource` protocol,
  `ScriptedAttitudeSource`, and a deterministic `SimulatedAttitudeEnvironment` with
  four logical inertial channels, seeded attitude noise, linear synthetic Euler motion,
  timestamp offsets, channel outages, and a deterministic yaw step-bias window.
- `attitude_integrity.scenario` — finite watch loop that validates supervisor health,
  gates and solves attitude scans, tracks channel fault/recovery and mode transitions,
  tracks channel health, and stops fail-closed on supervisor failure or a latched
  `UNTRUSTED` result.
- `src/sim_attitude_integrity.py` — dependency-free deterministic simulation entry point.

The project uses local intrinsic yaw-pitch-roll Euler angles in radians and unit
quaternions in scalar-last `(x, y, z, w)` order with active rotation
`R = Rz(yaw) @ Ry(pitch) @ Rx(roll)`. It does not access IMU hardware, read raw
gyroscope or accelerometer registers, integrate angular rates, estimate gyroscope bias,
fuse magnetometer or GNSS data, calibrate sensors, model vibration or temperature, or
produce a control command.

## Quick start (simulation only)

```bash
cd 10-passive-attitude-integrity-monitor
python3 -m pip install -e ".[dev]"

# Default scenario: IMU2 +0.45 rad yaw step bias at step 25, declared, quarantined, recovered
python3 src/sim_attitude_integrity.py --steps 100

# Record a summary and JSONL events (outside a git checkout set ATTITUDE_CODE_REVISION)
mkdir -p logs/sim
ATTITUDE_EVENT_LOG=logs/sim/events.jsonl \
  python3 src/sim_attitude_integrity.py --steps 100 --output logs/sim/summary.json

# Fail-closed fault injections exit non-zero and never claim MONITORING
python3 src/sim_attitude_integrity.py --stale-measurements
python3 src/sim_attitude_integrity.py --future-measurements
python3 src/sim_attitude_integrity.py --steps 10 --attitude-jump-gate-rad 0.0001
python3 src/sim_attitude_integrity.py --steps 60 --fault-start 5 --fault-duration 60

# Tests, lint, and strict type checks
python3 -m pytest --cov=attitude_integrity --cov-report=term-missing
python3 -m ruff check src tests
python3 -m ruff format --check src tests
python3 -m mypy src/attitude_integrity src/sim_attitude_integrity.py tests
```

A successful default run reports `final_state: "COMPLETE"`, `final_mode: "MONITORING"`,
`highest_mode: "DEGRADED"`, one channel-fault declaration, one recovery, three mode
events, `387` accepted and `13` rejected measurements out of `400`, and a final
orientation error of about `0.0036 rad` (`0.21°`) against simulated truth in the
default seeded run. The summary records that the result is simulated attitude and
inertial-channel evidence only, not IMU, gyroscope, accelerometer, inertial-sensor,
magnetometer, GNSS, hardware, bench, SITL, field, or certified attitude/navigation
validation, and that the monitor is read-only with no IMU-driver, flight-controller,
network, or actuator interface.

Set `ATTITUDE_CODE_REVISION` when running outside a git checkout. Set `ATTITUDE_EVENT_LOG`
to append one JSON object per line; otherwise events remain in memory. Every event carries
`run_id`, `scenario_id`, `evidence_level`, `code_revision`, `config_hash`, `component`,
`event`, and validated finite `data` where present.

## Default simulation

| Item | Default |
| :--- | :--- |
| Inertial channels | Four logical channels: `IMU0`, `IMU1`, `IMU2`, `IMU3` |
| Truth attitude / rates | Initial roll `0.08 rad`, pitch `-0.04 rad`, yaw `0.20 rad`; rates `+0.03`, `+0.02`, `+0.06 rad/s` |
| Scan interval / limit | `0.25 s`, `100` steps |
| Noise / declared uncertainty | `0.008 rad` per-axis attitude noise sigma, `0.012 rad` one-sigma declared uncertainty |
| Channel step fault | `IMU2` yaw bias `+0.45 rad` at steps `25` through `36` |
| Measurement gate | stale after `0.75 s`, future tolerance `0 s`, uncertainty ≤ `0.10 rad`, quality ≥ `0.25`, roll in `[-pi, pi]`, pitch in `[-pi/2, pi/2]` |
| Solver | max residual `0.12 rad`, Huber delta `2.0`, min inliers `3`, pitch range `[-pi/2, pi/2]`, max iterations `12` |
| Fault declaration / recovery | 2 consecutive rejected scans; 2 consecutive recovery hits while quarantined |
| Residual thresholds | fault `0.12 rad`, recovery `0.08 rad` |
| Attitude limits | alert std `0.05 rad` (`DEGRADED`), max std `0.20 rad` (latch `UNTRUSTED`), jump gate `0.75 rad` (latch `UNTRUSTED`) |
| Channel health timeout | `2.0 s` in core; `2.5 s` in the CLI scenario |

The simulator emits local roll/pitch/yaw observations with scalar uncertainty and
quality only. It does not simulate IMU electronics, gyroscope/accelerometer physics,
bias random walks, scale-factor or misalignment errors, vibration, magnetic fields,
GNSS, an autopilot, or hardware.

## Core behaviour

### Attitude convention and channel gate

At least three locally configured channel IDs are required so a single inconsistent
channel can be excluded while retaining a consensus. Every observation carries `node_id`,
timestamp, finite `roll_rad`, `pitch_rad`, and `yaw_rad`, positive one-sigma
`uncertainty_rad`, and quality in `(0, 1]`; it contains no raw gyroscope or accelerometer
sample, bias estimate, calibration trace, magnetometer sample, GNSS data, or hardware
timestamp. `yaw_rad` is wrapped to `[-pi, pi)` on construction.

Samples are rejected before the solver with deterministic reasons, in this order:

1. `clock-invalid` (non-finite scan clock; every sample is rejected)
2. `channel-unknown` (node is not a configured inertial channel)
3. `duplicate-channel` (more than one observation for the same channel in one scan)
4. `measurement-future` (timestamp ahead beyond future tolerance)
5. `measurement-stale` (older than the configured staleness limit)
6. `uncertainty-too-large`
7. `quality-too-low`
8. `attitude-out-of-range` (roll or pitch outside configured bounds)

Accepted attitude observations are local and tied to the configured channel set; no
remote device, network datagram, hardware register, or inertial stream can add or move a
channel. Health is reported as `online`, `stale`, or `unknown` per configured channel
from accepted measurements only.

### Robust multi-channel attitude solver

Each observation is an intrinsic yaw-pitch-roll attitude with a positive one-sigma
uncertainty. The solver validates observation count, channel uniqueness, finite values,
positive uncertainty, canonical roll/pitch range, and converts each sample to a unit
quaternion. It then:

- exhaustively evaluates every two-observation weighted seed pair as a sign-aligned
  normalized quaternion mean and chooses the candidate that maximizes the number of
  observations within `max_residual_rad` under geodesic quaternion angle, breaking ties
  by the lowest capped squared normalized residual;
- hard-excludes observations beyond the solver residual gate from the initial inlier set
  and iteratively refines the consensus orientation with Huber weights beyond
  `huber_delta` using a sign-aligned weighted quaternion mean;
- resolves the `q`/`-q` double cover explicitly by aligning each quaternion to the current
  reference and measures all residuals with the geodesic rotation angle in `[0, pi]`;
- rejects numeric overflow/non-finite accumulator, weight, or covariance states,
  implausible consensus pitch, and insufficient inliers with a stable `AttitudeError`
  reason;
- returns the consensus quaternion and canonical Euler angles, a weighted attitude
  standard deviation in radians, inlier residual RMS in radians, and inlier/total counts.

Exhaustive pair seeding prevents a single biased or disturbed channel from dragging the
initial fit into a wrong orientation, while the hard residual gate prevents an outlier
from influencing the refined consensus. Residuals never subtract Euler angles directly,
so yaw wrap-around and quaternion double-cover sign flips cannot create false large
errors. Exact gimbal-lock extraction uses a documented roll-zero Euler convention, while
consensus and residual math remain quaternion-based.

### Fault detection, quarantine, and recovery

During initialization, channels whose geodesic attitude residual against the solved
consensus exceeds `fault_residual_rad` are rejected as `residual-gate` rather than
reported as accepted and increment the channel's consecutive rejection streak; once
`fault_declare_after_rejects` is reached the channel is marked faulted and a
`channel-fault-declared` event is emitted. During steady-state monitoring, a channel whose
geodesic residual against the solved consensus exceeds `fault_residual_rad` is rejected
for that scan and accumulates a consecutive rejection streak. After
`fault_declare_after_rejects` consecutive rejections the channel is marked faulted and a
`channel-fault-declared` event is emitted.

Faulted channels are quarantined: their observations are compared against the previous
consensus orientation and counted as recovery evidence only while the geodesic residual
is at or below `recovery_residual_rad`. A quarantined channel resumes contributing to the
solver only after `recovery_hits` consecutive recovery observations, at which point a
`channel-fault-cleared` event is emitted. A single noisy scan does not quarantine a
healthy channel, and a single good scan does not immediately restore a faulty one.

Recovery compares a quarantined observation with the previous consensus and performs no
motion compensation; choose `recovery_residual_rad` larger than the expected per-scan
attitude change for the intended scan interval and angular rates, or a fast-moving
simulated trajectory can keep a recovered channel quarantined. The monitor never
silently uses a quarantined channel. Only observations actually accepted into the solved
attitude are reported as accepted; gate, quarantine, residual, and solver failures are
reported with stable reason codes. Solver failure, initial or steady-state
attitude-uncertainty exceedance, invalid clock, or an attitude jump beyond the configured
gate latches `UNTRUSTED` until an explicit `reset()` after review.

### Trust modes

| Mode | Meaning |
| :--- | :--- |
| `INITIALIZING` | No attitude solution has been initialized yet (for example, insufficient or all-rejected observations) |
| `MONITORING` | Solution is initialized, no channel is faulted, attitude std is within the alert limit, and no measurement in the scan was rejected |
| `DEGRADED` | A channel is quarantined/faulted, attitude std exceeds the alert limit, or one or more measurements were rejected; an attitude estimate may still be reported with degraded trust |
| `UNTRUSTED` | Solver/inlier failure, initial or steady-state attitude std above the max limit, attitude jump, or invalid scan clock; the mode latches and the scenario stops |

In `UNTRUSTED`, the latched snapshot omits attitude metrics but preserves available
channel ages and faulted-channel context. `untrusted-latched` events carry the previous
mode. The scenario produces final `UNTRUSTED` when the monitor latches, `DEGRADED` on
supervisor fault or persistent degraded final mode, `INITIALIZING` when never initialized,
and `COMPLETE` only for a completed run ending in `MONITORING`. `active_channels` lists
configured channels that are not currently faulted/quarantined; `faulted_channels` lists
the quarantined channels.

## CLI reference

| Flag | Purpose |
| :--- | :--- |
| `--steps`, `--dt` | Finite run length and scan interval |
| `--seed`, `--noise-sigma-rad`, `--uncertainty-rad` | Deterministic attitude noise and declared one-sigma uncertainty |
| `--initial-roll-rad`, `--initial-pitch-rad`, `--initial-yaw-rad` | Initial true roll, pitch, and yaw |
| `--roll-rate-rad-s`, `--pitch-rate-rad-s`, `--yaw-rate-rad-s` | True synthetic Euler angular rates |
| `--outage-channel`, `--outage-start`, `--outage-duration` | Drop one channel for a step window |
| `--fault-channel`, `--fault-start`, `--fault-duration` | Deterministic channel yaw step-bias window |
| `--fault-bias-rad` | Yaw bias during the step window, in radians |
| `--alert-attitude-std-rad`, `--max-attitude-std-rad` | `DEGRADED` and latched `UNTRUSTED` attitude-uncertainty limits |
| `--attitude-jump-gate-rad` | Single-scan attitude-jump gate that latches `UNTRUSTED` |
| `--stale-measurements` / `--future-measurements` | Timestamp every report 10 s in the past / 5 s in the future |
| `--output` | Write the JSON summary to a path instead of stdout |

Exit codes:

- `0`: run completed with final state `COMPLETE` and final mode `MONITORING`
- `1`: fail-closed or degraded result (`INITIALIZING`, `DEGRADED`, or `UNTRUSTED`) or supervisor failure
- `2`: invalid CLI configuration or missing code revision

## Validation status

| Check | Status |
| :--- | :--- |
| Core unit, property, scenario, and simulation tests | Automated, passing (`320` tests, `99.95%` statement/branch coverage) |
| Ruff lint/format and strict mypy (source and tests) | Passing |
| Mutation baseline (safety-critical core, session, supervisor) | Local baseline recorded in [the validation plan](../docs/validation_plan.md) when available; non-gating review aid |
| Deterministic attitude and inertial-channel simulation | Automated, no IMU, gyroscope, accelerometer, magnetometer, GNSS, RF, or other hardware |
| Channel fault declaration, quarantine, recovery, attitude-uncertainty/jump latch paths | Automated simulation only |
| Real IMU, gyroscope, accelerometer, magnetometer, or inertial-sensor hardware, calibration, bench/field testing | Not included or validated |
| GNSS/magnetometer aiding, sensor fusion, AHRS certification, or actuator/control output | Not present and out of scope |
| Real hardware/bench/field/SITL/certified attitude/navigation validation | Not validated; requires separate safety, privacy, legal, and hardware review |
| Raw inertial-sensor persistence or network/actuator interface | Not present |

See [the bring-up and evidence-boundary checklist](docs/bringup_and_evidence_boundary.md)
before considering any real read-only attitude or inertial-channel source integration.
This project has no IMU-driver, hardware-bus, flight-controller, network, or actuator path
and must not be connected to a hardware driver, autopilot, network service, or
control/effector loop.
