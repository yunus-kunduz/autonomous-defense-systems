# 04 — Passive RF Perimeter Fusion Network

Research/education prototype for a **receive-only** network of bearing-only sensor nodes
that estimates the positions of radio-emitting targets, tracks them across scans, and
raises uncertainty-aware perimeter alerts. It contains no RF front end, no transmitter, no
jamming, and no effector interface. The repository ships pure-Python core logic, a
deterministic simulation, and a fake-tested receive-only UDP gateway seam; no physical RF
sensor node or field deployment has been validated.

> **Safety, legal, and scope**
>
> This is not a certified surveillance or counter-UAS system. It must not be used to
> intercept communications, jam or interfere with radio signals, or direct any kinetic or
> non-kinetic effector. Radio monitoring is regulated and varies by jurisdiction; obtain
> legal/spectrum review before connecting real antennas or receivers. Never connect
> transmit-capable hardware or a launcher/effector to this project. Only run the UDP
> gateway on networks and sensor nodes you are authorized to monitor.

---

## What is implemented

- `rf_perimeter.core` — pure Python, standard-library-only logic with no socket, serial,
  RF, or actuator imports:
  - `geometry.py`: local north/east points and compass-style bearings (clockwise from
    north), half-open angle wrapping, angular differences.
  - `measurement.py`: configured sensor nodes, validated bearing samples, freshness /
    uncertainty / quality gating with stable reason codes, and per-node
    online/stale/unknown health monitoring.
  - `triangulation.py`: robust bearing-only fusion with closed-form ray-intersection
    initialization, pair-hypothesis robust loss selection for three or more bearings,
    Huber-weighted Gauss-Newton refinement, residual inlier rejection, covariance /
    semi-axis calculation, and fail-closed geometry/uncertainty errors.
  - `tracker.py`: multi-target association with angular and position gates, bounded
    alpha-beta position/velocity filtering, explicit
    `TENTATIVE → CONFIRMED → COASTING → LOST` lifecycle, reacquisition, deterministic IDs,
    and multi-sensor support scoring to suppress cross-target ghost intersections.
  - `perimeter.py`: non-kinetic circular warning/alert assessment with uncertainty margins
    and clear-side hysteresis; unconfirmed, coasting, or over-uncertain tracks are
    `UNKNOWN` and never alert.
- `rf_perimeter.runtime` — stdlib-only clock, validated config/fingerprint, versioned JSONL
  events, heartbeat supervisor, and `RuntimeSession` bootstrap.
- `rf_perimeter.adapters` — `SensorFeed` protocol, `ScriptedSensorFeed`, and deterministic
  `SimulatedRfEnvironment` with seeded bearing noise and fault-injection hooks.
- `rf_perimeter.scenario` — finite passive watch loop that validates supervisor health,
  gates measurements, updates health and tracking, emits zone transitions, and degrades
  closed (stops processing and suppresses new alerts) on supervisor failure.
- `rf_perimeter.network_io` — receive-only `UdpSensorGateway` using stdlib `socket`,
  bounded datagrams, strict JSON validation, malformed-datagram accounting, and
  fail-closed bind/receive/close errors.
- `src/sim_perimeter.py` — dependency-free deterministic simulation entry point.
- `src/gateway_perimeter.py` — receive-only UDP gateway entry point, compile/fake-tested
  only.

## Quick start (simulation only)

The core, simulation, and test suite have no third-party runtime dependencies.

```bash
cd 04-passive-rf-perimeter
python3 -m pip install -e ".[dev]"

# Run the default converging-emitter scenario and print JSON
python3 src/sim_perimeter.py --steps 80

# Record summary and JSONL events (outside a git checkout set RFPERIM_CODE_REVISION)
mkdir -p logs/sim
RFPERIM_EVENT_LOG=logs/sim/events.jsonl \
  python3 src/sim_perimeter.py --steps 80 --output logs/sim/summary.json

# Fault-injection runs exit non-zero and must not produce alerts
python3 src/sim_perimeter.py --stale-measurements
python3 src/sim_perimeter.py --future-measurements
python3 src/sim_perimeter.py --outage-sensor S1 --outage-sensor S2

# Tests, lint, and strict type checks
python3 -m pytest --cov=rf_perimeter --cov-report=term-missing
python3 -m ruff check src tests
python3 -m ruff format --check src tests
python3 -m mypy src/rf_perimeter src/sim_perimeter.py src/gateway_perimeter.py
```

A successful default run reports `final_state: "COMPLETE"`, two confirmed tracks, no
transmit/effector action, and `highest_alert: "alert"` after the approaching emitter enters
the protected zone. The summary note records that this is passive bearing-only simulation
only, not RF hardware, bench, or field evidence.

Set `RFPERIM_CODE_REVISION` when running outside a git checkout. Set `RFPERIM_EVENT_LOG` to
append one JSON object per line to a durable JSONL sink; otherwise events remain in memory.
Every event carries `run_id`, `scenario_id`, `evidence_level`, `code_revision`,
`config_hash`, `component`, `event`, and validated finite `data`.

## Default simulation layout

The demo uses three configured receivers around a protected circular area centred at
`(0, 0)` m:

| Sensor | North (m) | East (m) |
| :--- | ---: | ---: |
| S1 | -30 | -20 |
| S2 | -30 | 20 |
| S3 | 30 | 0 |

Perimeter zones are `alert_radius_m = 10 m`, `warning_radius_m = 20 m`, with a `2σ`
uncertainty margin and `1.5 m` clear-side hysteresis. The simulation contains a converging
emitter (`E1`, starting at north `22 m`, east `6 m`, velocity `-0.45` north / `-0.15` east
m/s) and an external emitter (`E2`) that remains outside the warning zone. All bearings
come from the simulator; no radio hardware is accessed.

`--outage-sensor` can silence one or more configured sensors. With only two sensors, the
system can still triangulate a single target, but persistent multiple emitters create
geometric ghost intersections because two bearing lines are ambiguous; the default
three-sensor layout uses multi-sensor support scoring to resolve that ambiguity on new
tracks. This limitation is documented rather than hidden.

## Core behaviour

### Measurement gate and sensor health

Samples are rejected with deterministic reasons before tracking:

1. `clock-invalid` (non-finite scan clock)
2. `sensor-unknown` (sensor ID not in the locally configured registry)
3. `timestamp-in-future`
4. `measurement-stale` (default older than 1.0 s)
5. `sigma-too-large` (default above 0.35 rad)
6. `quality-too-low` (default below 0.25)

Sensor positions come only from the local registry, never from untrusted packets. The
health monitor reports each configured node as `online`, `stale`, or `unknown` using
accepted-measurement times.

### Robust bearing-only fusion

Fusion requires at least two distinct configured sensors and a valid baseline. It rejects
duplicate sensors, unknown sensors, coincident or too-short baselines, parallel/poor
geometry, non-finite solutions, excessive uncertainty, and inconsistent residuals. With
three or more bearings, it scores pair hypotheses with a Huber robust loss, chooses the
best consistent subset, and refines with damped Gauss-Newton. The returned covariance is
the inverse information matrix of the final angular-residual Jacobian; semi-axis lengths
are exposed for downstream uncertainty checks.

### Multi-target tracking and ghost suppression

Existing tracks predict forward with bounded velocity and associate at most one bearing per
sensor within angular and position gates. Successful updates use an alpha-beta filter with
a speed clamp. A tentative track needs `confirm_hits` consistent updates (default 3) to
become `CONFIRMED`; missed updates move confirmed tracks to `COASTING` and then `LOST` after
the configured budget. Unassociated bearing pairs become new tentative candidates, scored
first by how many additional unused sensors agree with the intersection. This favors a
three-sensor real target over a two-bearing cross-target ghost.

### Perimeter alerting

Only confirmed, fresh, bounded-uncertainty tracks can leave `UNKNOWN`. An alert requires the
uncertainty-expanded position to be inside the alert radius; warning also allows an
uncertainty overlap with the warning ring. Clear-side hysteresis prevents boundary chatter;
escalation is immediate. The project emits **events only**: there is no command, RF
transmission, jamming, or interception path anywhere in the package.

## Receive-only UDP gateway (fake-tested only)

`gateway_perimeter.py` binds a local UDP socket and accepts JSON datagrams from sensor
nodes. It never calls a send API; the architecture test checks that no transmit calls exist.
Sensor node positions are configured locally with repeatable
`--sensor ID:NORTH_M:EAST_M` arguments (defaulting to the demo layout above), and at least
two sensors are required. Example (bench/dev network only, not validated with RF hardware):

```bash
RFPERIM_CODE_REVISION=<revision> python3 src/gateway_perimeter.py \
  --bind 127.0.0.1 --port 5055 --steps 120 --evidence-level bench
```

Datagram JSON schema (UTF-8, bounded to the configured receive buffer, default 4096 bytes):

```json
{"sensor_id": "S1", "bearing_rad": 0.46, "timestamp_s": 123.4, "sigma_rad": 0.02, "quality": 1.0}
```

`timestamp_s`, `sigma_rad`, and `quality` are optional; omitted `timestamp_s` uses the
gateway's local monotonic receive time. Unknown keys, malformed JSON, invalid UTF-8, and
non-finite or wrong-type values are rejected and recorded as `gateway.decode_error` events.
The gateway enforces a per-scan datagram budget. A bind failure returns exit code 2;
socket receive/close failures raise `HardwareIOError` (runtime path returns 3); the entry
point closes the receive socket and event sink in `finally`.

The gateway has been tested only with fake sockets. It has not been run against physical
RF receivers, calibrated antennas, real network timing, or an authorized spectrum
deployment. It performs no authentication or replay protection; use only on a trusted,
isolated sensor network until that threat model is designed and reviewed.

## Validation status

| Check | Status |
| :--- | :--- |
| Core unit/property tests | Automated, passing |
| Deterministic bearing simulation | Automated, no RF hardware |
| UDP gateway / datagram parser | Fake-socket tests only |
| RF front end, antenna calibration, bearing accuracy | Not included or validated |
| Network timing / clock synchronization / security | Not validated |
| Physical sensor-node deployment / field trial | Not validated; requires separate legal and safety review |

See [the receive-only bring-up checklist](docs/bringup_and_safety_checklist.md) before
connecting real receivers or opening a UDP port beyond localhost. This project does not
claim RF hardware, bench, or field validation, and it has no transmit or effector
capability.
