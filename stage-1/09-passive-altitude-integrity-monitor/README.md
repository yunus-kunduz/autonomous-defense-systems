# 09 — Passive Altitude and Barometric-Channel Integrity Monitor

Research/education prototype for a **passive, read-only** local scalar-altitude and
barometric-channel integrity monitor. It consumes local altitude observations in metres
from simulated redundant barometric channels, gates each observation, robustly solves a
consensus altitude, declares and quarantines inconsistent channels, recovers them only
after consecutive consistent observations, tracks channel health, and latches `UNTRUSTED`
when solver, residual, altitude-uncertainty, altitude-jump, or clock integrity limits are
violated. It contains no barometer or pressure-sensor driver, I2C/SPI access, radar/lidar
altimeter or GNSS interface, raw pressure/temperature acquisition, terrain database, RF
interface, network client, flight-controller link, actuator, or control output.

> **Safety, legal, and scope**
>
> This is not a certified altimeter, vertical-navigation, terrain-awareness, or
> flight-control system. It must not be used as the sole altitude or vertical-navigation
> source, must not be connected to an autopilot, flight controller, actuator, or mission
> control loop, and must not access barometer or pressure-sensor hardware from this
> repository. It does not read barometer registers, drive I2C/SPI buses, emit or process
> radar/lidar/GNSS signals, persist raw pressure samples, or command hardware. All results
> in this repository are deterministic **simulation** only.

---

## What is implemented

- `altitude_integrity.core` — pure Python, standard-library-only logic with no barometer
  hardware, I2C/SPI, flight-controller, network, socket, RF, GNSS, or actuator imports:
  - `clock_math.py`: finite scalar validation and non-negative age helpers.
  - `altitude.py`: scalar vertical helpers (`altitude_difference_m`,
    `vertical_rate_mps`), plus a robust multi-channel consensus solver with exhaustive
    two-observation seeding, hard residual inlier gating, and Huber IRLS refinement.
  - `measurement.py`: read-only altitude observation/config types, deterministic
    measurement gate with stable rejection reasons, and per-channel online/stale/unknown
    health monitoring.
  - `integrity.py`: fail-closed `AltitudeIntegrityMonitor` with initialization, residual
    channel-fault declaration, quarantine, consecutive recovery hysteresis, altitude
    uncertainty/jump limits, latched `UNTRUSTED` mode, immutable snapshots/events, and
    explicit `reset()`.
- `altitude_integrity.runtime` — stdlib-only clock, validated configuration/fingerprint,
  versioned JSONL events, heartbeat supervisor, and `RuntimeSession` bootstrap.
- `altitude_integrity.adapters` — read-only `AltitudeObservationSource` protocol,
  `ScriptedAltitudeSource`, and a deterministic `SimulatedAltitudeEnvironment` with four
  logical barometric channels, seeded altitude noise, linear true-altitude motion,
  timestamp offsets, channel outages, and a deterministic channel step-bias window.
- `altitude_integrity.scenario` — finite watch loop that validates supervisor health, gates
  and solves altitude scans, tracks channel fault/recovery and mode transitions, tracks
  channel health, and stops fail-closed on supervisor failure or a latched `UNTRUSTED`
  result.
- `src/sim_altitude_integrity.py` — dependency-free deterministic simulation entry point.

The project uses local scalar altitude above a configured vertical reference in metres
and a positive one-sigma altitude uncertainty in metres. It does not access barometer
hardware, read raw pressure/temperature registers, model pressure conversion or
temperature compensation, perform barometric calibration, query terrain/GNSS data, or
produce a control command.

## Quick start (simulation only)

```bash
cd 09-passive-altitude-integrity-monitor
python3 -m pip install -e ".[dev]"

# Default scenario: BAR2 +18 m step bias at step 25, declared, quarantined, recovered
python3 src/sim_altitude_integrity.py --steps 100

# Record a summary and JSONL events (outside a git checkout set ALTITUDE_CODE_REVISION)
mkdir -p logs/sim
ALTITUDE_EVENT_LOG=logs/sim/events.jsonl \
  python3 src/sim_altitude_integrity.py --steps 100 --output logs/sim/summary.json

# Fail-closed fault injections exit non-zero and never claim MONITORING
python3 src/sim_altitude_integrity.py --stale-measurements
python3 src/sim_altitude_integrity.py --future-measurements
python3 src/sim_altitude_integrity.py --steps 10 --altitude-jump-gate-m 0.0001
python3 src/sim_altitude_integrity.py --steps 60 --fault-start 5 --fault-duration 60

# Tests, lint, and strict type checks
python3 -m pytest --cov=altitude_integrity --cov-report=term-missing
python3 -m ruff check src tests
python3 -m ruff format --check src tests
python3 -m mypy src/altitude_integrity src/sim_altitude_integrity.py tests
```

A successful default run reports `final_state: "COMPLETE"`, `final_mode: "MONITORING"`,
`highest_mode: "DEGRADED"`, one channel-fault declaration, one recovery, three mode
events, `387` accepted and `13` rejected measurements out of `400`, and a final altitude
within a small fraction of a metre of the simulated truth in the default seeded run. The
summary records that the result is simulated scalar-altitude evidence only, not
barometer, pressure-sensor, radar/lidar-altimeter, GNSS, hardware, bench, SITL, field, or
certified vertical-navigation validation, and that the monitor is read-only with no
barometer-driver, flight-controller, network, or actuator interface.

Set `ALTITUDE_CODE_REVISION` when running outside a git checkout. Set `ALTITUDE_EVENT_LOG`
to append one JSON object per line; otherwise events remain in memory. Every event carries
`run_id`, `scenario_id`, `evidence_level`, `code_revision`, `config_hash`, `component`,
`event`, and validated finite `data` where present.

## Default simulation

| Item | Default |
| :--- | :--- |
| Barometric channels | Four logical channels: `BAR0`, `BAR1`, `BAR2`, `BAR3` |
| Truth altitude / rate | Initial local altitude `120 m`, vertical rate `+0.8 m/s` |
| Scan interval / limit | `0.25 s`, `100` steps |
| Noise / declared uncertainty | `0.4 m` altitude noise sigma, `0.6 m` one-sigma declared uncertainty |
| Channel step fault | `BAR2` bias `+18.0 m` at steps `25` through `36` |
| Measurement gate | stale after `0.75 s`, future tolerance `0 s`, uncertainty ≤ `5.0 m`, quality ≥ `0.25`, altitude in `[-100, 1000] m` |
| Solver | max residual `2.0 m`, Huber delta `2.0`, min inliers `3`, altitude range `[-100, 1000] m`, max iterations `12` |
| Fault declaration / recovery | 2 consecutive rejected scans; 2 consecutive recovery hits while quarantined |
| Residual thresholds | fault `2.0 m`, recovery `1.5 m` |
| Altitude limits | alert std `1.0 m` (`DEGRADED`), max std `5.0 m` (latch `UNTRUSTED`), jump gate `10.0 m` (latch `UNTRUSTED`) |
| Channel health timeout | `2.0 s` in core; `2.5 s` in the CLI scenario |

The simulator emits local scalar altitude observations with scalar uncertainty and
quality only. It does not simulate barometer electronics, pressure-to-altitude conversion,
temperature compensation, sensor calibration, pressure/temperature physics, radar/lidar,
GNSS, terrain, atmospheric gradients, or hardware.

## Core behaviour

### Altitude convention and channel gate

At least three locally configured channel IDs are required so a single inconsistent
channel can be excluded while retaining a consensus. Every observation carries `node_id`,
timestamp, finite `altitude_m` above the configured local vertical reference, positive
one-sigma `uncertainty_m`, and quality in `(0, 1]`; it contains no raw pressure sample,
temperature trace, terrain database, GNSS data, or channel-calibration record.

Samples are rejected before the solver with deterministic reasons, in this order:

1. `clock-invalid` (non-finite scan clock; every sample is rejected)
2. `channel-unknown` (node is not a configured barometric channel)
3. `duplicate-channel` (more than one observation for the same channel in one scan)
4. `measurement-future` (timestamp ahead beyond future tolerance)
5. `measurement-stale` (older than the configured staleness limit)
6. `uncertainty-too-large`
7. `quality-too-low`
8. `altitude-out-of-range`

Accepted scalar altitudes are local and tied to the configured vertical reference; no
remote device, network datagram, pressure register, or barometer stream can add or move a
channel. Health is reported as `online`, `stale`, or `unknown` per configured channel from
accepted measurements only.

### Robust multi-channel altitude solver

Each observation is a scalar local altitude with a positive one-sigma uncertainty. The
solver validates observation count, channel uniqueness, finite values, positive
uncertainty, and plausible altitude range, then:

- exhaustively evaluates every two-observation weighted seed pair and chooses the
  candidate that maximizes the number of observations within `max_residual_m`, breaking
  ties by the lowest capped squared normalized residual;
- hard-excludes observations beyond the solver residual gate from the initial inlier set
  and iteratively refines the consensus altitude with Huber weights beyond `huber_delta`
  using a weighted mean;
- rejects numeric overflow/non-finite accumulator, weight, or covariance states,
  implausible consensus altitude, and insufficient inliers with a stable `AltitudeError`
  reason;
- returns the consensus altitude in metres, a weighted altitude standard deviation in
  metres, inlier residual RMS in metres, and inlier/total counts.

Exhaustive pair seeding prevents a single biased or disturbed channel from dragging the
initial fit into a wrong altitude, while the hard residual gate prevents an outlier from
influencing the refined consensus.

### Fault detection, quarantine, and recovery

During initialization, channels whose altitude residual against the solved consensus
exceeds `fault_residual_m` are rejected as `residual-gate` rather than reported as accepted
and increment the channel's consecutive rejection streak; once
`fault_declare_after_rejects` is reached the channel is marked faulted and a
`channel-fault-declared` event is emitted. During steady-state monitoring, a channel whose
altitude residual against the previous solution exceeds `fault_residual_m` is rejected for
that scan and accumulates a consecutive rejection streak. After
`fault_declare_after_rejects` consecutive rejections the channel is marked faulted and a
`channel-fault-declared` event is emitted. Faulted
channels are quarantined: their observations are compared against the previous consensus
altitude and counted as recovery evidence only while the altitude residual is at or below
`recovery_residual_m`. A quarantined channel resumes contributing to the solver only
after `recovery_hits` consecutive recovery observations, at which point a
`channel-fault-cleared` event is emitted. A single noisy scan does not quarantine a
healthy channel, and a single good scan does not immediately restore a faulty one.

The monitor never silently uses a quarantined channel. Only observations actually accepted
into the solved altitude are reported as accepted; gate, quarantine, residual, and solver
failures are reported with stable reason codes. Solver failure, initial or steady-state
altitude-uncertainty exceedance, invalid clock, or an altitude jump beyond the configured
gate latches `UNTRUSTED` until an explicit `reset()` after review.

### Trust modes

| Mode | Meaning |
| :--- | :--- |
| `INITIALIZING` | No altitude solution has been initialized yet (for example, insufficient or all-rejected observations) |
| `MONITORING` | Solution is initialized, no channel is faulted, altitude std is within the alert limit, and no measurement in the scan was rejected |
| `DEGRADED` | A channel is quarantined/faulted, altitude std exceeds the alert limit, or one or more measurements were rejected; an altitude estimate may still be reported with degraded trust |
| `UNTRUSTED` | Solver/inlier failure, initial or steady-state altitude std above the max limit, altitude jump, or invalid scan clock; the mode latches and the scenario stops |

In `UNTRUSTED`, the latched snapshot omits altitude metrics but preserves available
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
| `--seed`, `--noise-sigma-m`, `--uncertainty-m` | Deterministic altitude noise and declared one-sigma uncertainty |
| `--initial-altitude-m`, `--vertical-rate-mps` | Initial true local altitude and vertical rate |
| `--outage-channel`, `--outage-start`, `--outage-duration` | Drop one channel for a step window |
| `--fault-channel`, `--fault-start`, `--fault-duration` | Deterministic channel step-bias window |
| `--fault-bias-m` | Scalar altitude bias during the step window |
| `--alert-altitude-std-m`, `--max-altitude-std-m` | `DEGRADED` and latched `UNTRUSTED` altitude-uncertainty limits |
| `--altitude-jump-gate-m` | Single-scan altitude-jump gate that latches `UNTRUSTED` |
| `--stale-measurements` / `--future-measurements` | Timestamp every report 10 s in the past / 5 s in the future |
| `--output` | Write the JSON summary to a path instead of stdout |

Exit codes:

- `0`: run completed with final state `COMPLETE` and final mode `MONITORING`
- `1`: fail-closed or degraded result (`INITIALIZING`, `DEGRADED`, or `UNTRUSTED`) or supervisor failure
- `2`: invalid CLI configuration or missing code revision

## Validation status

| Check | Status |
| :--- | :--- |
| Core unit, property, scenario, and simulation tests | Automated, passing (`298` tests, `99.33%` statement/branch coverage) |
| Ruff lint/format and strict mypy (source and tests) | Passing |
| Mutation baseline (safety-critical core, session, supervisor) | Local manual baseline recorded in [the validation plan](../docs/validation_plan.md); non-gating review aid, survivor triage ongoing |
| Deterministic scalar-altitude simulation | Automated, no barometer, pressure-sensor, radar/lidar, GNSS, RF, or other hardware |
| Channel fault declaration, quarantine, recovery, altitude-uncertainty/jump latch paths | Automated simulation only |
| Real barometer hardware, pressure/temperature conversion, calibration, barometric bench/field testing | Not included or validated |
| Radar/lidar/GNSS altitude fusion, terrain awareness, or actuator/control output | Not present and out of scope |
| Real hardware/bench/field/SITL/certified vertical-navigation validation | Not validated; requires separate safety, privacy, legal, and hardware review |
| Raw pressure/sensor persistence or network/actuator interface | Not present |

See [the bring-up and evidence-boundary checklist](docs/bringup_and_evidence_boundary.md)
before considering any real read-only altitude or barometric-channel source integration.
This project has no barometer-open, I2C/SPI, flight-controller, network, or actuator path
and must not be connected to a hardware driver, autopilot, network service, or
control/effector loop.
