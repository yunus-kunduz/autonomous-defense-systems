# 05 — Navigation Integrity and GNSS Fault-Exclusion Monitor

Research/education prototype for a **passive, read-only** planar navigation monitor. It
combines absolute GNSS position fixes with odometry velocity reports, checks each
measurement against a bounded Kalman-filter prediction, excludes a source after repeated
innovation failures, and reports whether the fused navigation solution may be trusted. It
contains no GNSS receiver, radio, actuator, guidance, or control-command interface.

> **Safety, legal, and scope**
>
> This is not a certified navigation or integrity system. It must not be used as the sole
> source of navigation for an aircraft, vehicle, or any safety-critical system. It does not
> transmit, jam, spoof, or intercept GNSS/RF signals, and it has no effector or vehicle
> control path. Do not connect it to flight controls, motor drivers, or an autonomous
> decision loop. GNSS interference testing is regulated; obtain legal and RF-safety review
> before any real receiver or antenna work. All results in this repository are deterministic
> **simulation** only.

---

## What is implemented

- `nav_integrity.core` — pure Python, standard-library-only logic with no hardware, socket,
  serial, RF, or actuator imports:
  - `geometry.py`: finite local north/east vectors and planar distance operations.
  - `measurement.py`: configured GNSS/odometry sources, validated timestamped samples,
    staleness/future/sigma/quality gating with stable reason codes, and per-source
    online/stale/unknown health monitoring.
  - `filter.py`: bounded four-state (north, east, north velocity, east velocity) Kalman
    filter with constant-velocity prediction, Joseph-form position/velocity updates,
    two-dimensional innovation covariance, and Mahalanobis distance.
  - `integrity.py`: innovation gating, consecutive-failure fault declaration, source
    quarantine, recovery hysteresis, fail-closed covariance/protection limits, latched
    `UNTRUSTED` state, and read-only trust snapshots.
- `nav_integrity.runtime` — stdlib-only clock, validated configuration/fingerprint,
  versioned JSONL events, heartbeat supervisor, and `RuntimeSession` bootstrap.
- `nav_integrity.adapters` — read-only `NavigationSensorSource` protocol,
  `ScriptedNavigationSource`, and a deterministic planar `SimulatedNavigationEnvironment`
  with seeded noise, outages, timestamp offsets, and GNSS step-fault injection.
- `nav_integrity.scenario` — finite monitor loop that validates supervisor health, gates and
  fuses measurements, tracks exclusion/recovery events, publishes trust transitions, and
  stops fail-closed on supervisor failure or a latched `UNTRUSTED` result.
- `src/sim_nav_integrity.py` — dependency-free deterministic simulation entry point.

The project deliberately uses local planar metres rather than a geodesic model. It is a
trust/fault-exclusion prototype, not a certified GNSS receiver, RAIM implementation, or
flight navigation solution.

## Quick start (simulation only)

```bash
cd 05-navigation-integrity-monitor
python3 -m pip install -e ".[dev]"

# Default scenario: GNSS step fault at step 25, declared, quarantined, and recovered
python3 src/sim_nav_integrity.py --steps 80

# Record a summary and JSONL events (outside a git checkout set NAVINT_CODE_REVISION)
mkdir -p logs/sim
NAVINT_EVENT_LOG=logs/sim/events.jsonl \
  python3 src/sim_nav_integrity.py --steps 80 --output logs/sim/summary.json

# Fail-closed fault injections exit non-zero and do not produce a trusted solution
python3 src/sim_nav_integrity.py --stale-measurements
python3 src/sim_nav_integrity.py --future-measurements
python3 src/sim_nav_integrity.py --gnss-outage-start 0 --gnss-outage-duration 30

# Tests, lint, and strict type checks
python3 -m pytest --cov=nav_integrity --cov-report=term-missing
python3 -m ruff check src tests
python3 -m ruff format --check src tests
python3 -m mypy src/nav_integrity src/sim_nav_integrity.py tests
```

A successful default run reports `final_state: "COMPLETE"`, `final_mode: "NOMINAL"`,
`highest_mode: "DEGRADED"`, one fault declaration, and one recovery. The estimate returns
to nominal after the injected GNSS step fault ends and the recovery window is met. The
summary records that the result is simulated navigation evidence only, not GNSS, receiver,
bench, or field validation, and that the monitor is read-only with no control interface.

Set `NAVINT_CODE_REVISION` when running outside a git checkout. Set `NAVINT_EVENT_LOG` to
append one JSON object per line; otherwise events remain in memory. Every event carries
`run_id`, `scenario_id`, `evidence_level`, `code_revision`, `config_hash`, `component`,
`event`, and validated finite `data`.

## Default simulation

| Item | Default |
| :--- | :--- |
| Truth trajectory | north `0 m`, east `0 m`, velocity `4 m/s` north, `0 m/s` east |
| Scan interval / limit | `0.5 s`, `100` steps |
| GNSS noise | `1.2 m` position sigma |
| Odometry noise | `0.15 m/s` velocity sigma |
| GNSS step fault | starts at step 25 for 12 steps, `+30 m` north bias |
| Measurement gate | stale after `0.75 s`, future tolerance `0 s`, position sigma ≤ `8 m`, velocity sigma ≤ `1 m/s`, quality ≥ `0.25` |
| Integrity gate | two-dimensional chi-square gate `13.8155` (99.9%) |
| Fault declaration | 2 consecutive rejected samples |
| Recovery | 3 consecutive consistent samples |
| Alert limit / PL factor | `10 m`, `3 ×` position standard deviation |
| Absolute-stale limit | `1.5 s` since the last accepted GNSS fix |
| Untrusted limit | position standard deviation `> 20 m` |

The simulator emits GNSS position and odometry velocity only. It does not simulate a
receiver, antenna, RF front end, spoofing/jamming source, or a vehicle.

## Core behaviour

### Measurement gate

Samples are rejected before the filter with deterministic reasons, in this order:

1. `clock-invalid` (non-finite scan clock)
2. `sensor-unknown` (sensor ID not in the local registry)
3. `kind-mismatch` (sample kind differs from the configured source kind)
4. `timestamp-in-future`
5. `measurement-stale` (default older than `0.75 s`)
6. `sigma-too-large` (position or velocity limit depends on source kind)
7. `quality-too-low` (default below `0.25`)

Sensor identities and accepted measurement times stay local; no remote packet can add or
move a source. Health is reported as `online`, `stale`, or `unknown` for each configured
source.

### Bounded Kalman filter

The state is `[north, east, north_velocity, east_velocity]`. Prediction rejects backwards
time and intervals longer than `2 s`, then applies constant-velocity propagation with a
white-acceleration process-noise model. Position and velocity updates use the Joseph form,
so the covariance remains symmetric and positive on the diagonal in normal operation.
Innovation covariance and Mahalanobis distance are computed in two dimensions, and singular
or non-finite covariance fails closed with a stable `FilterError` reason.

### Fault detection, exclusion, and recovery

For each source, a sample whose Mahalanobis distance exceeds the configured chi-square gate
is rejected. `fault_declare_after_rejects` consecutive rejections mark that source as
faulted. A faulted source is quarantined: consistent samples are counted as recovery
evidence but not fused until `recovery_hits` consecutive hits are reached. This prevents a
single noisy sample from causing exclusion, and prevents a transient good sample from
immediately restoring a faulty source. A source may recover without resetting the whole
monitor, but any covariance/protection violation latches `UNTRUSTED` until an explicit
`reset()` after review.

The monitor never silently substitutes a source or keeps using a quarantined one. Only
measurements actually applied to the filter are reported as accepted; quarantine, gate, and
filter failures are reported with stable reason codes.

### Trust modes and protection level

| Mode | Meaning |
| :--- | :--- |
| `INITIALIZING` | No trusted GNSS position has initialized the filter yet |
| `NOMINAL` | Fused estimate is initialized, absolute position is fresh, no active fault, and protection level is within the alert limit |
| `DEGRADED` | A source is excluded/quarantined, absolute position is stale, measurements were rejected, or protection level exceeds the alert limit; the estimate may still be usable for monitoring |
| `UNTRUSTED` | Position covariance or a filter/time failure violates a fail-closed limit; the mode latches until explicit reset |

`protection_level_m = protection_level_factor × max(position standard deviation)`.
`dead_reckoning` is true when the estimate is initialized but no GNSS position has been
accepted within the absolute-staleness limit. In `UNTRUSTED`, dead-reckoning status is not
presented as a usable navigation solution; the monitor stops processing at the scenario
level.

## CLI reference

| Flag | Purpose |
| :--- | :--- |
| `--steps`, `--dt` | Finite run length and scan interval |
| `--seed`, `--gnss-noise-m`, `--odometry-noise-mps` | Deterministic noise configuration |
| `--start-north-m`, `--start-east-m` | Initial truth position |
| `--velocity-north-mps`, `--velocity-east-mps` | Constant truth velocity |
| `--gnss-step-at`, `--gnss-step-duration` | GNSS step-fault window |
| `--gnss-step-north-m`, `--gnss-step-east-m` | GNSS fault bias |
| `--gnss-outage-start`, `--gnss-outage-duration` | Omit GNSS reports for a step window |
| `--odometry-outage-start`, `--odometry-outage-duration` | Omit odometry reports for a step window |
| `--stale-measurements` / `--future-measurements` | Timestamp every report in the past/future |
| `--output` | Write the JSON summary to a path instead of stdout |

Exit codes:

- `0`: run completed and the final mode is `NOMINAL`
- `1`: fail-closed result (`INITIALIZING`, `DEGRADED`, or `UNTRUSTED`) or supervisor failure
- `2`: invalid CLI configuration or missing code revision

## Validation status

| Check | Status |
| :--- | :--- |
| Core unit, property, scenario, and simulation tests | Automated, passing |
| Deterministic planar GNSS/odometry simulation | Automated, no receiver or RF hardware |
| Fault declaration, quarantine, recovery, and latch paths | Automated simulation only |
| Real GNSS receiver, antenna, RF spoofing/jamming, or interference test | Not included or validated |
| Odometry hardware, wheel calibration, or real-time sensor timing | Not validated |
| Bench, field, or flight navigation validation | Not validated; requires separate safety, legal, and RF review |

See [the bring-up and evidence-boundary checklist](docs/bringup_and_evidence_boundary.md)
before connecting any real GNSS receiver, odometry source, serial device, or vehicle
interface. This project has no control output and must not be connected to one.
