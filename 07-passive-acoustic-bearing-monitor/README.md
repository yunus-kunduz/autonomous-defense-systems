# 07 — Passive Acoustic-Bearing and Microphone-Channel Integrity Monitor

Research/education prototype for a **passive, read-only** planar acoustic-bearing monitor.
It consumes local time-difference-of-arrival (TDOA) scalar observations from a simulated
non-collinear microphone array, gates each observation, solves a robust far-field bearing
from the robustly selected inlier channels, declares and quarantines inconsistent
microphone channels, recovers them only after consecutive consistent observations, tracks
channel health, and latches `UNTRUSTED` when geometry, residual, bearing-uncertainty, or
bearing-jump integrity limits are violated. It contains no audio capture, raw waveform
recording, microphone hardware access, RF interface, network client, actuator, or control
output.

> **Safety, legal, and scope**
>
> This is not a certified acoustic localization, bearing, surveillance, or targeting
> system. It must not be used to locate or track people, direct any effector, or drive a
> vehicle or mission control loop. It does not open microphones, record or persist audio,
> synthesize waveforms, transmit or jam acoustic/RF signals, intercept communications, or
> command hardware. Do not connect it to a microphone-capture API, raw-audio pipeline,
> network service, vehicle control loop, or actuator. All results in this repository are
> deterministic **simulation** only.

---

## What is implemented

- `acoustic_bearing.core` — pure Python, standard-library-only logic with no hardware,
  network, socket, RF, raw-audio, or actuator imports:
  - `clock_math.py`: finite scalar validation and non-negative age helpers.
  - `geometry.py`: validated planar east/north microphone geometry (`MicrophoneSpec`,
    `validate_microphone_array`), far-field TDOA prediction, compass angular difference,
    and a robust weighted least-squares far-field bearing solver with exhaustive
    two-observation seeding, hard residual inlier gating, and Huber IRLS refinement.
  - `measurement.py`: read-only TDOA observation/config types, deterministic measurement
    gate with stable rejection reasons, and per-channel online/stale/unknown health
    monitoring.
  - `integrity.py`: fail-closed `AcousticBearingMonitor` with initialization, residual
    channel-fault declaration, quarantine, consecutive recovery hysteresis, bearing
    uncertainty/jump limits, latched `UNTRUSTED` mode, immutable snapshots/events, and
    explicit `reset()`.
- `acoustic_bearing.runtime` — stdlib-only clock, validated configuration/fingerprint,
  versioned JSONL events, heartbeat supervisor, and `RuntimeSession` bootstrap.
- `acoustic_bearing.adapters` — read-only `AcousticObservationSource` protocol,
  `ScriptedAcousticSource`, and a deterministic `SimulatedAcousticEnvironment` with a
  four-microphone square array, seeded TDOA noise, bearing motion, timestamp offsets,
  channel outages, and a deterministic channel step-fault window.
- `acoustic_bearing.scenario` — finite watch loop that validates supervisor health, gates
  and solves TDOA scans, tracks channel fault/recovery and mode transitions, tracks
  channel health, and stops fail-closed on supervisor failure or a latched `UNTRUSTED`
  result.
- `src/sim_acoustic_bearing.py` — dependency-free deterministic simulation entry point.

The project uses local TDOA scalars relative to a configured reference microphone and a
far-field planar wavefront model. It does not capture audio, perform waveform-level or
near-field acoustic localization, apply acoustic-array calibration, or produce a control
command.

## Quick start (simulation only)

```bash
cd 07-passive-acoustic-bearing-monitor
python3 -m pip install -e ".[dev]"

# Default scenario: MIC2 step bias at step 25, declared, quarantined, recovered
python3 src/sim_acoustic_bearing.py --steps 100

# Record a summary and JSONL events (outside a git checkout set ACOUSTIC_CODE_REVISION)
mkdir -p logs/sim
ACOUSTIC_EVENT_LOG=logs/sim/events.jsonl \
  python3 src/sim_acoustic_bearing.py --steps 100 --output logs/sim/summary.json

# Fail-closed fault injections exit non-zero and never claim MONITORING
python3 src/sim_acoustic_bearing.py --stale-measurements
python3 src/sim_acoustic_bearing.py --future-measurements
python3 src/sim_acoustic_bearing.py --steps 10 --bearing-jump-gate-deg 0.0001
python3 src/sim_acoustic_bearing.py --steps 60 --fault-start 5 --fault-duration 60

# Tests, lint, and strict type checks
python3 -m pytest --cov=acoustic_bearing --cov-report=term-missing
python3 -m ruff check src tests
python3 -m ruff format --check src tests
python3 -m mypy src/acoustic_bearing src/sim_acoustic_bearing.py tests
```

A successful default run reports `final_state: "COMPLETE"`, `final_mode: "MONITORING"`,
`highest_mode: "DEGRADED"`, one channel-fault declaration, one recovery, three mode
events, and a final bearing within a few degrees of the simulated truth. The summary
records that the result is simulated planar-wavefront TDOA evidence only, not audio,
microphone, acoustic-hardware, bench, field, RF, or effector validation, and that the
monitor is read-only with no audio-capture, network, or actuator interface.

Set `ACOUSTIC_CODE_REVISION` when running outside a git checkout. Set `ACOUSTIC_EVENT_LOG`
to append one JSON object per line; otherwise events remain in memory. Every event carries
`run_id`, `scenario_id`, `evidence_level`, `code_revision`, `config_hash`, `component`,
`event`, and validated finite `data` where present.

## Default simulation

| Item | Default |
| :--- | :--- |
| Microphone array | Planar square: `MIC0(0,0)`, `MIC1(0.5,0)`, `MIC2(0.5,0.5)`, `MIC3(0,0.5)` in `(east_m, north_m)` |
| Reference microphone | `MIC0` |
| Truth bearing / rate | Initial far-field bearing `35°` clockwise from north, `1.0 deg/s` |
| Scan interval / limit | `0.25 s`, `100` steps |
| TDOA noise / declared uncertainty | `25e-6 s` noise sigma, `40e-6 s` one-sigma uncertainty |
| Wavefront speed | `343.0 m/s` |
| Channel step fault | `MIC2` biased by `+0.003 s` at steps `25` through `36` |
| Measurement gate | stale after `0.75 s`, future tolerance `0 s`, uncertainty ≤ `0.0005 s`, quality ≥ `0.25` |
| Solver | max TDOA residual `0.0004 s`, Huber delta `2.0`, min inliers `2`, min information eigenvalue `1e-8`, max iterations `12` |
| Fault declaration / recovery | 2 consecutive rejected scans; 2 consecutive recovery hits while quarantined |
| Residual thresholds | fault `0.0004 s`, recovery `0.00035 s` |
| Bearing limits | alert std `5.0°` (`DEGRADED`), max std `15.0°` (latch `UNTRUSTED`), jump gate `60.0°` (latch `UNTRUSTED`) |
| Channel health timeout | `2.0 s` in core; `2.5 s` in the CLI scenario |

The simulator emits local `node-minus-reference` TDOA scalar observations only. It does
not simulate microphone electronics, sensitivity/frequency response, acoustic reflections,
near-field sources, room acoustics, audio waveforms, RF, or hardware.

## Core behaviour

### TDOA convention and microphone gate

`tdoa_i = -(delta_p_i · u) / c`, where `delta_p_i` is the microphone position minus the
reference position in local east/north metres, `u` is the unit far-field source direction
with `u_east = sin(bearing)` and `u_north = cos(bearing)`, and bearing is measured
clockwise from north. Every observation carries `node_id`, `reference_id`, timestamp,
positive one-sigma uncertainty in seconds, and quality in `(0, 1]`; it contains no audio
samples or waveform data.

Samples are rejected before the solver with deterministic reasons, in this order:

1. `clock-invalid` (non-finite scan clock; every sample is rejected)
2. `reference-mismatch` (observation does not reference the configured reference mic)
3. `node-unknown` (node is not a configured non-reference microphone)
4. `duplicate-node` (more than one observation for the same node in one scan)
5. `measurement-future` (timestamp ahead beyond future tolerance)
6. `measurement-stale` (older than the configured staleness limit)
7. `uncertainty-too-large`
8. `quality-too-low`

Accepted TDOA times are local and tied to the configured array; no network datagram,
microphone stream, or remote device can add or move a microphone. Health is reported as
`online`, `stale`, or `unknown` per configured non-reference channel from accepted
measurements only.

### Robust far-field bearing solver

The array must contain at least three microphones and two non-reference microphones with
non-collinear planar aperture. Each observation contributes a linear far-field row
`A_i · u = tdoa_i` with `A_i = -(delta_p_i) / c`. The solver validates membership,
uniqueness, reference identity, finite values, and positive uncertainty, then:

- exhaustively evaluates every two-observation seed pair and chooses the candidate that
  maximizes the number of observations within `max_tdoa_residual_s`, breaking ties by the
  lowest capped squared normalized residual;
- hard-excludes observations beyond the solver residual gate from the initial inlier
  set and iteratively refines the unit direction with Huber weights (capped Cauchy-like
  down-weighting beyond `huber_delta`) using weighted normal equations;
- rejects degenerate geometry/singular information/eigenvalue failures, inconsistent
  direction-solution norms, non-finite normal equations/covariance, and insufficient
  inliers with a stable `BearingError` reason;
- returns compass bearing in `[0, 360)`, a linearized bearing standard deviation in
  degrees, inlier residual RMS in seconds, inlier/total counts, and the unit direction.

The exhaustive two-observation seeding prevents a single large biased channel from
dragging the initial fit into a wrong solution, while the hard residual gate prevents an
outlier from influencing the refined fit.

### Fault detection, quarantine, and recovery

During steady-state monitoring, a channel whose absolute TDOA residual against the
previous solution exceeds `fault_residual_s` is rejected for that scan and accumulates a
consecutive rejection streak. After `fault_declare_after_rejects` consecutive rejections
the channel is marked faulted and a `channel-fault-declared` event is emitted. Faulted
channels are quarantined: their observations are compared against the predicted TDOA and
counted as recovery evidence only while the absolute residual is at or below
`recovery_residual_s`. A quarantined channel resumes contributing to the solver only after
`recovery_hits` consecutive recovery observations, at which point a
`channel-fault-cleared` event is emitted. A single noisy scan does not quarantine a
healthy channel, and a single good scan does not immediately restore a faulty one.

The monitor never silently uses a quarantined channel. Only observations actually
accepted into the solved bearing are reported as accepted; gate, quarantine, residual, and
solver failures are reported with stable reason codes. Solver failure, initial or
steady-state bearing-uncertainty exceedance, invalid clock, or a bearing jump beyond the
configured gate latches `UNTRUSTED` until an explicit `reset()` after review.

### Trust modes

| Mode | Meaning |
| :--- | :--- |
| `INITIALIZING` | No bearing solution has been initialized yet (for example, insufficient or all-rejected observations) |
| `MONITORING` | Solution is initialized, no channel is faulted, bearing std is within the alert limit, and no measurement in the scan was rejected |
| `DEGRADED` | A channel is quarantined/faulted, bearing std exceeds the alert limit, or one or more measurements were rejected; a bearing estimate may still be reported with degraded trust |
| `UNTRUSTED` | Solver/inlier failure, initial or steady-state bearing std above the max limit, bearing jump, or invalid scan clock; the mode latches and the scenario stops |

In `UNTRUSTED`, the latched snapshot omits bearing metrics but preserves available channel
ages and faulted-channel context. `untrusted-latched` events carry the previous mode. The
scenario produces final `UNTRUSTED` when the monitor latches, `DEGRADED` on supervisor
fault or persistent degraded final mode, `INITIALIZING` when never initialized, and
`COMPLETE` only for a completed run ending in `MONITORING`.

## CLI reference

| Flag | Purpose |
| :--- | :--- |
| `--steps`, `--dt` | Finite run length and scan interval |
| `--seed`, `--noise-sigma-tdoa-s`, `--uncertainty-s` | Deterministic TDOA noise and declared uncertainty |
| `--initial-bearing-deg`, `--bearing-rate-deg-per-s` | Initial true bearing and bearing rate |
| `--speed-of-sound-m-per-s` | Planar wavefront speed of sound |
| `--outage-channel`, `--outage-start`, `--outage-duration` | Drop one non-reference channel for a step window |
| `--fault-channel`, `--fault-start`, `--fault-duration`, `--fault-bias-s` | Deterministic channel step-bias window |
| `--alert-bearing-std-deg`, `--max-bearing-std-deg` | `DEGRADED` and latched `UNTRUSTED` bearing-uncertainty limits |
| `--bearing-jump-gate-deg` | Single-scan bearing-jump gate that latches `UNTRUSTED` |
| `--stale-measurements` / `--future-measurements` | Timestamp every report 10 s in the past / 5 s in the future |
| `--output` | Write the JSON summary to a path instead of stdout |

Exit codes:

- `0`: run completed with final state `COMPLETE` and final mode `MONITORING`
- `1`: fail-closed or degraded result (`INITIALIZING`, `DEGRADED`, or `UNTRUSTED`) or supervisor failure
- `2`: invalid CLI configuration or missing code revision

## Validation status

| Check | Status |
| :--- | :--- |
| Core unit, property, scenario, and simulation tests | Automated, passing |
| Deterministic planar-wavefront TDOA/bearing simulation | Automated, no audio, microphone, acoustic-array, or RF hardware |
| Channel fault declaration, quarantine, recovery, bearing-uncertainty/jump latch paths | Automated simulation only |
| Real microphone array, audio capture, waveform/wavefront validation, acoustic calibration | Not included or validated |
| Acoustic-array bench, anechoic/field, SITL, RF, or effector validation | Not validated; requires separate safety, legal, and hardware review |
| Raw-audio persistence or network/actuator interface | Not present |

See [the bring-up and evidence-boundary checklist](docs/bringup_and_evidence_boundary.md)
before considering any real acoustic-array or TDOA-source integration. This project has
no microphone-open or raw-audio path and must not be connected to a capture pipeline,
network service, or control/effector loop.
