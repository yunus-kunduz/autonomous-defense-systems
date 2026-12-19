# 08 — Passive Magnetic-Heading and Magnetometer-Channel Integrity Monitor

Research/education prototype for a **passive, read-only** planar magnetic-heading monitor.
It consumes local horizontal magnetic-field vector scalars from simulated redundant
magnetometer channels, gates each observation, robustly solves a consensus field vector
and true heading, declares and quarantines inconsistent channels, recovers them only
after consecutive consistent observations, tracks channel health, and latches `UNTRUSTED`
when residual, heading-uncertainty, or heading-jump integrity limits are violated. It
contains no magnetometer driver, magnetic-field generation or cancellation, raw sensor
acquisition, anomaly-targeting or surveillance logic, RF interface, network client,
actuator, or control output.

> **Safety, legal, and scope**
>
> This is not a certified compass, heading, navigation, magnetic-anomaly detection,
> surveillance, or targeting system. It must not be used to detect or track people,
> classify magnetic anomalies, direct any effector, or drive a vehicle or mission control
> loop. It does not access magnetometer hardware, drive coils, generate or cancel magnetic
> fields, transmit or jam RF/magnetic signals, intercept communications, or command
> hardware. Do not connect it to a magnetometer driver, I2C/SPI bus, field generator,
> network service, vehicle control loop, or actuator. All results in this repository are
> deterministic **simulation** only.

---

## What is implemented

- `magnetic_heading.core` — pure Python, standard-library-only logic with no hardware,
  network, socket, RF, field-generation, or actuator imports:
  - `clock_math.py`: finite scalar validation and non-negative age helpers.
  - `heading.py`: horizontal magnetic-field geometry and heading conversion
    (`horizontal_field_vector`, `magnetic_heading_deg`, `heading_deg_from_vector`,
    `angular_difference_deg`), plus a robust multi-channel consensus solver with
    exhaustive two-observation seeding, hard residual inlier gating, and Huber IRLS
    refinement.
  - `measurement.py`: read-only field observation/config types, deterministic measurement
    gate with stable rejection reasons, and per-channel online/stale/unknown health
    monitoring.
  - `integrity.py`: fail-closed `MagneticHeadingMonitor` with initialization, residual
    channel-fault declaration, quarantine, consecutive recovery hysteresis, heading
    uncertainty/jump limits, latched `UNTRUSTED` mode, immutable snapshots/events, and
    explicit `reset()`.
- `magnetic_heading.runtime` — stdlib-only clock, validated configuration/fingerprint,
  versioned JSONL events, heartbeat supervisor, and `RuntimeSession` bootstrap.
- `magnetic_heading.adapters` — read-only `MagneticObservationSource` protocol,
  `ScriptedMagneticSource`, and a deterministic `SimulatedMagneticEnvironment` with four
  logical aligned magnetometer channels, seeded field-vector noise, true-heading motion,
  declination, timestamp offsets, channel outages, and a deterministic channel
  step-bias window.
- `magnetic_heading.scenario` — finite watch loop that validates supervisor health, gates
  and solves field-vector scans, tracks channel fault/recovery and mode transitions,
  tracks channel health, and stops fail-closed on supervisor failure or a latched
  `UNTRUSTED` result.
- `src/sim_magnetic_heading.py` — dependency-free deterministic simulation entry point.

The project uses body-frame horizontal-field components `(bx_ut, by_ut)` in microtesla
and an isotropic per-component uncertainty. It does not access magnetometer hardware,
perform sensor calibration, model hard/soft-iron effects or magnetic anomalies, or
produce a control command.

## Quick start (simulation only)

```bash
cd 08-passive-magnetic-heading-monitor
python3 -m pip install -e ".[dev]"

# Default scenario: MAG2 step bias at step 25, declared, quarantined, recovered
python3 src/sim_magnetic_heading.py --steps 100

# Record a summary and JSONL events (outside a git checkout set MAGNETIC_CODE_REVISION)
mkdir -p logs/sim
MAGNETIC_EVENT_LOG=logs/sim/events.jsonl \
  python3 src/sim_magnetic_heading.py --steps 100 --output logs/sim/summary.json

# Fail-closed fault injections exit non-zero and never claim MONITORING
python3 src/sim_magnetic_heading.py --stale-measurements
python3 src/sim_magnetic_heading.py --future-measurements
python3 src/sim_magnetic_heading.py --steps 10 --heading-jump-gate-deg 0.0001
python3 src/sim_magnetic_heading.py --steps 60 --fault-start 5 --fault-duration 60

# Tests, lint, and strict type checks
python3 -m pytest --cov=magnetic_heading --cov-report=term-missing
python3 -m ruff check src tests
python3 -m ruff format --check src tests
python3 -m mypy src/magnetic_heading src/sim_magnetic_heading.py tests
```

A successful default run reports `final_state: "COMPLETE"`, `final_mode: "MONITORING"`,
`highest_mode: "DEGRADED"`, one channel-fault declaration, one recovery, three mode
events, and a final heading within a few tenths of a degree of the simulated truth in the
default seeded run. The summary records that the result is simulated horizontal-field
magnetic-heading evidence only, not magnetometer, magnetic-field-generation,
anomaly-detection, hardware, bench, field, RF, or effector validation, and that the
monitor is read-only with no magnetometer-driver, field-generation, network, or actuator
interface.

Set `MAGNETIC_CODE_REVISION` when running outside a git checkout. Set
`MAGNETIC_EVENT_LOG` to append one JSON object per line; otherwise events remain in
memory. Every event carries `run_id`, `scenario_id`, `evidence_level`, `code_revision`,
`config_hash`, `component`, `event`, and validated finite `data` where present.

## Default simulation

| Item | Default |
| :--- | :--- |
| Magnetometer channels | Four logical aligned channels: `MAG0`, `MAG1`, `MAG2`, `MAG3` |
| Truth heading / rate | Initial true heading `35°` clockwise from true north, `1.0 deg/s` |
| Magnetic declination | `+4.0°` east-positive; magnetic north lies east of true north |
| Horizontal field strength | `20.0 µT` per channel, no simulated anomaly or gradient |
| Scan interval / limit | `0.25 s`, `100` steps |
| Noise / declared uncertainty | `0.15 µT` per-component noise sigma, `0.22 µT` one-sigma component uncertainty |
| Channel step fault | `MAG2` vector bias `(+7.0, -5.0) µT` at steps `25` through `36` |
| Measurement gate | stale after `0.75 s`, future tolerance `0 s`, uncertainty ≤ `1.0 µT`, quality ≥ `0.25`, field magnitude in `[5.0, 100.0] µT` |
| Solver | max vector residual `1.5 µT`, Huber delta `2.0`, min inliers `3`, field range `[5.0, 100.0] µT`, max iterations `12` |
| Fault declaration / recovery | 2 consecutive rejected scans; 2 consecutive recovery hits while quarantined |
| Residual thresholds | fault `1.5 µT`, recovery `1.2 µT` |
| Heading limits | alert std `1.0°` (`DEGRADED`), max std `5.0°` (latch `UNTRUSTED`), jump gate `30.0°` (latch `UNTRUSTED`) |
| Channel health timeout | `2.0 s` in core; `2.5 s` in the CLI scenario |

The simulator emits body-forward/body-right horizontal magnetic-field vector observations
with scalar uncertainty and quality only. It does not simulate magnetometer electronics,
sensor calibration, hard/soft-iron distortion, magnetic gradients, anomalies, field
generation, RF, or hardware.

## Core behaviour

### Magnetic-field convention and channel gate

At least three locally configured channel IDs are required so a single inconsistent
channel can be excluded while retaining a consensus. For true heading `psi` clockwise
from true north, east-positive declination `delta`, and horizontal field strength `H`,
the simulated clean body-frame horizontal-field vector is:

```text
bx = H * cos(psi - delta)    (body-forward component, µT)
by = -H * sin(psi - delta)   (body-right component, µT)
```

Magnetic heading is `atan2(-by, bx)` wrapped to `[0, 360)`, and true heading is
`(magnetic_heading + delta) mod 360`. Every observation carries `node_id`, timestamp,
finite `bx_ut`, finite `by_ut`, positive one-sigma `uncertainty_ut`, and quality in
`(0, 1]`; it contains no raw sensor dump, field-generation command, or target label.

Samples are rejected before the solver with deterministic reasons, in this order:

1. `clock-invalid` (non-finite scan clock; every sample is rejected)
2. `channel-unknown` (node is not a configured magnetometer channel)
3. `duplicate-channel` (more than one observation for the same channel in one scan)
4. `measurement-future` (timestamp ahead beyond future tolerance)
5. `measurement-stale` (older than the configured staleness limit)
6. `uncertainty-too-large`
7. `quality-too-low`
8. `field-magnitude-invalid` (vector norm outside the configured plausible horizontal-field range)

Accepted field vectors are local and tied to the configured body-frame axes; no remote
device, network datagram, or magnetometer stream can add or move a channel. Health is
reported as `online`, `stale`, or `unknown` per configured channel from accepted
measurements only.

### Robust multi-channel heading solver

Each observation is a body-frame horizontal-field vector with an isotropic one-sigma
component uncertainty. The solver validates observation count, channel uniqueness,
finite values, positive uncertainty, and plausible field magnitude, then:

- exhaustively evaluates every two-observation weighted seed pair and chooses the
  candidate that maximizes the number of observations within `max_vector_residual_ut`,
  breaking ties by the lowest capped squared normalized vector residual;
- hard-excludes observations beyond the solver residual gate from the initial inlier
  set and iteratively refines the consensus vector with Huber weights beyond
  `huber_delta` using a weighted component mean;
- rejects numeric overflow/non-finite accumulator, covariance, or robust-weight states,
  implausible consensus field magnitude, and insufficient inliers with a stable
  `HeadingError` reason;
- returns true heading in `[0, 360)`, a linearized heading standard deviation in degrees,
  inlier vector-residual RMS in microtesla, consensus field strength, inlier/total
  counts, and the consensus horizontal-field vector.

The exhaustive pair seeding prevents a single biased or disturbed channel from dragging
the initial fit into a wrong field vector, while the hard residual gate prevents an
outlier from influencing the refined consensus.

### Fault detection, quarantine, and recovery

During initialization, channels whose vector residual against the solved consensus
exceeds `fault_residual_ut` are rejected as `residual-gate` rather than reported as
accepted; if the configured declaration threshold is reached the channel is immediately
marked faulted. During steady-state monitoring, a channel whose vector residual against
the previous solution exceeds `fault_residual_ut` is rejected for that scan and
accumulates a consecutive rejection streak. After `fault_declare_after_rejects`
consecutive rejections the channel is marked faulted and a `channel-fault-declared` event
is emitted. Faulted channels are quarantined: their observations are compared against the
previous consensus field vector and counted as recovery evidence only while the vector
residual is at or below `recovery_residual_ut`. A quarantined channel resumes
contributing to the solver only after `recovery_hits` consecutive recovery observations,
at which point a `channel-fault-cleared` event is emitted. A single noisy scan does not
quarantine a healthy channel, and a single good scan does not immediately restore a
faulty one.

The monitor never silently uses a quarantined channel. Only observations actually
accepted into the solved heading are reported as accepted; gate, quarantine, residual,
and solver failures are reported with stable reason codes. Solver failure, initial or
steady-state heading-uncertainty exceedance, invalid clock, or a heading jump beyond the
configured gate latches `UNTRUSTED` until an explicit `reset()` after review.

### Trust modes

| Mode | Meaning |
| :--- | :--- |
| `INITIALIZING` | No heading solution has been initialized yet (for example, insufficient or all-rejected observations) |
| `MONITORING` | Solution is initialized, no channel is faulted, heading std is within the alert limit, and no measurement in the scan was rejected |
| `DEGRADED` | A channel is quarantined/faulted, heading std exceeds the alert limit, or one or more measurements were rejected; a heading estimate may still be reported with degraded trust |
| `UNTRUSTED` | Solver/inlier failure, initial or steady-state heading std above the max limit, heading jump, or invalid scan clock; the mode latches and the scenario stops |

In `UNTRUSTED`, the latched snapshot omits heading metrics but preserves available channel
ages and faulted-channel context. `untrusted-latched` events carry the previous mode. The
scenario produces final `UNTRUSTED` when the monitor latches, `DEGRADED` on supervisor
fault or persistent degraded final mode, `INITIALIZING` when never initialized, and
`COMPLETE` only for a completed run ending in `MONITORING`. `active_channels` lists
configured channels that are not currently faulted/quarantined; `faulted_channels` lists
the quarantined channels.

## CLI reference

| Flag | Purpose |
| :--- | :--- |
| `--steps`, `--dt` | Finite run length and scan interval |
| `--seed`, `--noise-sigma-ut`, `--uncertainty-ut` | Deterministic field-vector noise and declared component uncertainty |
| `--initial-heading-deg`, `--heading-rate-deg-per-s` | Initial true heading and heading rate |
| `--declination-deg`, `--field-strength-ut` | East-positive magnetic declination and horizontal field strength |
| `--outage-channel`, `--outage-start`, `--outage-duration` | Drop one channel for a step window |
| `--fault-channel`, `--fault-start`, `--fault-duration` | Deterministic channel step-bias window |
| `--fault-bias-bx-ut`, `--fault-bias-by-ut` | Body-forward and body-right channel bias during the step window |
| `--alert-heading-std-deg`, `--max-heading-std-deg` | `DEGRADED` and latched `UNTRUSTED` heading-uncertainty limits |
| `--heading-jump-gate-deg` | Single-scan heading-jump gate that latches `UNTRUSTED` |
| `--stale-measurements` / `--future-measurements` | Timestamp every report 10 s in the past / 5 s in the future |
| `--output` | Write the JSON summary to a path instead of stdout |

Exit codes:

- `0`: run completed with final state `COMPLETE` and final mode `MONITORING`
- `1`: fail-closed or degraded result (`INITIALIZING`, `DEGRADED`, or `UNTRUSTED`) or supervisor failure
- `2`: invalid CLI configuration or missing code revision

## Validation status

| Check | Status |
| :--- | :--- |
| Core unit, property, scenario, and simulation tests | Automated, passing (`328` tests, `99.15%` statement/branch coverage) |
| Ruff lint/format and strict mypy | Passing |
| Mutation baseline (safety-critical core, session, supervisor) | Local manual baseline: `2027/2491` killed (`81.4%`), `422` survivors, `41` timeouts, `1` tool-classified suspicious mutant; non-gating review aid, survivor triage ongoing |
| Deterministic horizontal-field magnetic-heading simulation | Automated, no magnetometer, field-generation, RF, or other hardware |
| Channel fault declaration, quarantine, recovery, heading-uncertainty/jump latch paths | Automated simulation only |
| Real magnetometer hardware, sensor calibration, hard/soft-iron characterization, magnetic bench/field testing | Not included or validated |
| Magnetic-anomaly detection, surveillance, field generation/cancellation, or actuator/control output | Not present and out of scope |
| Real hardware/bench/field/SITL/RF validation | Not validated; requires separate safety, privacy, legal, and hardware review |
| Raw sensor persistence or network/actuator interface | Not present |

See [the bring-up and evidence-boundary checklist](docs/bringup_and_evidence_boundary.md)
before considering any real read-only magnetometer or field-vector source integration.
This project has no magnetometer-open, I2C/SPI, field-generation, or actuator path and
must not be connected to a hardware driver, network service, or control/effector loop.
