# 06 — Passive Timing-Integrity and Holdover Monitor

Research/education prototype for a **passive, read-only** local timing monitor. It consumes
timestamped source-minus-local clock offset observations from a simulated primary reference
(`PPS`) and backup reference (`TOD`), gates each observation, fuses accepted offsets with a
bounded two-state clock filter, excludes a repeatedly inconsistent source, reports bounded
holdover when the primary reference is unavailable, and latches `UNTRUSTED` when covariance
or the holdover horizon is exceeded. It contains no PPS receiver, NTP/network client, system
clock write, RF interface, actuator, or control output.

> **Safety, legal, and scope**
>
> This is not a certified timing, time-transfer, or clock-disciplining system. It must not be
> used to steer an oscillator, discipline a system clock, synchronize safety-critical
> equipment, or drive any actuator. It does not query NTP/PTP servers, open sockets, capture
> RF, or adjust hardware clocks. Do not connect it to a system-clock API, oscillator control,
> network service, or vehicle/mission control loop. All results in this repository are
> deterministic **simulation** only.

---

## What is implemented

- `timing_integrity.core` — pure Python, standard-library-only logic with no hardware,
  network, socket, RF, system-clock, or actuator imports:
  - `clock_math.py`: finite scalar validation and non-negative age helpers.
  - `measurement.py`: configured primary/backup timing sources, validated offset samples,
    staleness/future/uncertainty/quality gating with stable reason codes, and per-source
    online/stale/unknown health monitoring.
  - `filter.py`: bounded two-state `[offset_s, drift_s_per_s]` clock-offset filter with
    drift-process prediction, Joseph-form offset updates, and Mahalanobis innovation
    distance.
  - `integrity.py`: innovation gating, consecutive-failure fault declaration, source
    quarantine, recovery hysteresis, bounded holdover reporting, fail-closed covariance and
    holdover-horizon limits, latched `UNTRUSTED` mode, and read-only trust snapshots.
- `timing_integrity.runtime` — stdlib-only clock, validated configuration/fingerprint,
  versioned JSONL events, heartbeat supervisor, and `RuntimeSession` bootstrap.
- `timing_integrity.adapters` — read-only `TimingSensorSource` protocol,
  `ScriptedTimingSource`, and a deterministic `SimulatedTimingEnvironment` with seeded
  offset noise, outages, timestamp offsets, and a primary-reference step-fault window.
- `timing_integrity.scenario` — finite monitor loop that validates supervisor health, gates
  and fuses offset observations, tracks holdover/exclusion/recovery events, publishes trust
  transitions, and stops fail-closed on supervisor failure or a latched `UNTRUSTED` result.
- `src/sim_timing_integrity.py` — dependency-free deterministic simulation entry point.

The project uses local offset seconds relative to a simulated monitor clock, not a real
time scale, PPS hardware signal, NTP packet, or oscillator steering loop. It is a
trust-monitoring prototype, not a certified timing receiver or clock-discipline solution.

## Quick start (simulation only)

```bash
cd 06-passive-timing-integrity-monitor
python3 -m pip install -e ".[dev]"

# Default scenario: primary-reference step fault at step 25, declared, quarantined, recovered
python3 src/sim_timing_integrity.py --steps 80

# Record a summary and JSONL events (outside a git checkout set TIMINGINT_CODE_REVISION)
mkdir -p logs/sim
TIMINGINT_EVENT_LOG=logs/sim/events.jsonl \
  python3 src/sim_timing_integrity.py --steps 80 --output logs/sim/summary.json

# Fail-closed fault injections exit non-zero and do not report a LOCKED monitor
python3 src/sim_timing_integrity.py --stale-measurements
python3 src/sim_timing_integrity.py --future-measurements
python3 src/sim_timing_integrity.py --steps 40 \
  --reference-outage-start 5 --reference-outage-duration 35

# Tests, lint, and strict type checks
python3 -m pytest --cov=timing_integrity --cov-report=term-missing
python3 -m ruff check src tests
python3 -m ruff format --check src tests
python3 -m mypy src/timing_integrity src/sim_timing_integrity.py tests
```

A successful default run reports `final_state: "COMPLETE"`, `final_mode: "LOCKED"`,
`highest_mode: "HOLDOVER"`, one fault declaration, one recovery, and one holdover entry.
The estimate returns to `LOCKED` after the injected primary-reference step fault ends and
the recovery window is met. The summary records that the result is simulated timing-offset
evidence only, not PPS, NTP, RF, receiver, bench, or field validation, and that the monitor
is read-only with no system-clock write or actuator interface.

Set `TIMINGINT_CODE_REVISION` when running outside a git checkout. Set `TIMINGINT_EVENT_LOG`
to append one JSON object per line; otherwise events remain in memory. Every event carries
`run_id`, `scenario_id`, `evidence_level`, `code_revision`, `config_hash`, `component`,
`event`, and validated finite `data`.

## Default simulation

| Item | Default |
| :--- | :--- |
| Truth offset / drift | `0 s` base offset, `0 s/s` drift relative to simulated local clock |
| Scan interval / limit | `0.5 s`, `100` steps |
| Primary `PPS` reference noise | `0.0004 s` offset sigma |
| Backup `TOD` reference noise | `0.0008 s` offset sigma |
| Primary step fault | starts at step 25 for 12 steps, `+0.02 s` offset bias |
| Measurement gate | stale after `0.75 s`, future tolerance `0 s`, uncertainty ≤ `0.01 s`, quality ≥ `0.25` |
| Filter model | drift process sigma `0.0005 s_per_s`, initial offset sigma `0.0005 s`, initial drift sigma `0.0002 s_per_s`, max prediction `2 s` |
| Innovation gate | one-dimensional chi-square gate `10.8276` (99.9%) |
| Fault declaration | 2 consecutive rejected samples |
| Recovery | 3 consecutive consistent samples while quarantined |
| Protection level / alert limit | `3 ×` offset standard deviation, alert limit `0.005 s` |
| Holdover entry / horizon | primary reference age `> 0.75 s`; latch `UNTRUSTED` at age `> 10 s` |
| Untrusted offset limit | offset standard deviation `> 0.01 s` |

The simulator emits source-minus-local offset observations for `PPS` (primary reference)
and `TOD` (backup reference) only. It does not simulate a PPS receiver, GNSS/GPS timing
front end, NTP/PTP network, oscillator hardware, or system-clock adjustment.

## Core behaviour

### Measurement gate

Samples are rejected before the filter with deterministic reasons, in this order:

1. `clock-invalid` (non-finite scan clock)
2. `source-unknown` (source ID not in the local registry)
3. `kind-mismatch` (sample kind differs from the configured source kind)
4. `timestamp-in-future`
5. `measurement-stale` (default older than `0.75 s`)
6. `uncertainty-too-large` (default above `0.01 s`)
7. `quality-too-low` (default below `0.25`)

Source identities and accepted measurement times stay local; no network service or remote
packet can add or move a source. Health is reported as `online`, `stale`, or `unknown` for
each configured source.

### Bounded clock-offset filter

The state is `[offset_s, drift_s_per_s]`, where offset is source minus simulated local
clock error and drift is its rate of change. Prediction rejects backwards time and
intervals longer than `2 s`, applies exact constant-drift transition with a white-noise
drift process covariance, and checks finite state. Offset observations update the state
with the Joseph form, so covariance remains symmetric and non-negative on the diagonal in
normal operation. The scalar innovation variance is `offset covariance + measurement
uncertainty²`; non-finite or singular innovations fail closed with a stable `FilterError`
reason.

### Fault detection, exclusion, and recovery

For each source, an offset observation whose Mahalanobis distance exceeds the configured
chi-square gate is rejected. `fault_declare_after_rejects` consecutive rejections mark
that source as faulted. A faulted source is quarantined: consistent samples are counted as
recovery evidence but not fused until `recovery_hits` consecutive hits are reached. This
prevents a single noisy sample from causing exclusion, and prevents a transient good sample
from immediately restoring a faulty source. A source may recover without resetting the
whole monitor, but covariance, holdover-horizon, invalid-clock, or filter failures latch
`UNTRUSTED` until an explicit `reset()` after review.

The monitor never silently substitutes a source or keeps using a quarantined one. Only
measurements actually applied to the filter are reported as accepted; gate, quarantine, and
filter failures are reported with stable reason codes.

### Trust modes and protection level

| Mode | Meaning |
| :--- | :--- |
| `INITIALIZING` | No trusted primary-reference offset has initialized the filter yet |
| `LOCKED` | Estimate is initialized, primary reference is fresh and not faulted, no source is faulted, measurements were not rejected, and protection level is within the alert limit |
| `HOLDOVER` | A primary/backup source is excluded, primary reference is stale, measurements were rejected, or protection level exceeds the alert limit; the bounded estimate is tracked but is not reported as locked |
| `UNTRUSTED` | Offset covariance, holdover horizon, scan clock, or filter prediction/operation violated a fail-closed limit; the mode latches until explicit reset |

`protection_level_s = protection_level_factor × offset_standard_deviation_s`.
`holdover_active` is true when the estimate is initialized, not `UNTRUSTED`, and no primary
reference has been accepted within `holdover_after_s`. In `UNTRUSTED`, holdover is not
presented as a usable timing solution; the scenario stops processing and exits non-zero.

## CLI reference

| Flag | Purpose |
| :--- | :--- |
| `--steps`, `--dt` | Finite run length and scan interval |
| `--seed`, `--reference-noise-s`, `--backup-noise-s` | Deterministic offset-noise configuration |
| `--base-offset-s`, `--drift-s-per-s` | Initial true offset and constant drift |
| `--reference-step-at`, `--reference-step-duration` | Primary step-fault window |
| `--reference-step-offset-s` | Primary step-fault offset bias |
| `--reference-outage-start`, `--reference-outage-duration` | Omit primary reports for a step window |
| `--backup-outage-start`, `--backup-outage-duration` | Omit backup reports for a step window |
| `--holdover-after-s`, `--max-holdover-s` | Holdover entry age and fail-closed horizon |
| `--stale-measurements` / `--future-measurements` | Timestamp every report in the past/future |
| `--output` | Write the JSON summary to a path instead of stdout |

Exit codes:

- `0`: run completed and the final mode is `LOCKED`
- `1`: fail-closed result (`INITIALIZING`, `HOLDOVER`, or `UNTRUSTED`), supervisor failure, or `DEGRADED` run
- `2`: invalid CLI configuration or missing code revision

## Validation status

| Check | Status |
| :--- | :--- |
| Core unit, property, scenario, and simulation tests | Automated, passing |
| Deterministic timing-offset/holdover simulation | Automated, no PPS, NTP, RF, or clock hardware |
| Fault declaration, quarantine, recovery, holdover, and latch paths | Automated simulation only |
| Real PPS/GNSS timing receiver, oscillator, antenna, or RF validation | Not included or validated |
| NTP/PTP network capture, packet timing, or live network validation | Not included or validated |
| System-clock write, oscillator discipline, bench, or field timing validation | Not validated; requires separate safety, legal, and hardware review |

See [the bring-up and evidence-boundary checklist](docs/bringup_and_evidence_boundary.md)
before connecting any real timing source, serial device, network feed, or clock interface.
This project has no system-clock write or control output and must not be connected to one.
