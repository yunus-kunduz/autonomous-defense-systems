# Contributing

This repository contains safety-relevant research prototypes. Contributions are welcome,
but changes that affect guidance, payload arming, launcher triggering, UGV motion limits,
RF bearing fusion/tracking/perimeter alerts, navigation filter/integrity/fault-exclusion or
protection-level limits, timing clock filter/integrity/fault-exclusion/holdover limits,
acoustic bearing geometry/solver/integrity/channel-exclusion limits, magnetic heading
geometry/solver/integrity/channel-exclusion limits, altitude solver/measurement/integrity/
channel-exclusion/uncertainty/jump limits, attitude quaternion/Euler convention/solver/
measurement/integrity/channel-exclusion/uncertainty/jump limits, or hardware limits require
explicit test evidence and a safety review.

## Development setup

Python 3.10+ is required. The core test suite uses `pytest`, `pytest-cov`, `hypothesis`,
and `mypy` in addition to the standard library; optional application dependencies are not
needed for the core tests.

```bash
python3 -m venv .venv
source .venv/bin/activate
python -m pip install --upgrade pip
python -m pip install -e "stage-1/01-autonomous-ibvs-uav[dev]" \
                      -e "stage-1/02-helmet-cuas-net-launcher[dev]" \
                      -e "stage-1/03-autonomous-ground-patrol-ugv[dev]" \
                      -e "stage-1/04-passive-rf-perimeter[dev]" \
                      -e "stage-1/05-navigation-integrity-monitor[dev]" \
                      -e "stage-1/06-passive-timing-integrity-monitor[dev]" \
                      -e "stage-1/07-passive-acoustic-bearing-monitor[dev]" \
                      -e "stage-1/08-passive-magnetic-heading-monitor[dev]" \
                      -e "stage-1/09-passive-altitude-integrity-monitor[dev]" \
                      -e "stage-1/10-passive-attitude-integrity-monitor[dev]"
make check
```

Install the full runtime dependency set separately when working on a specific project:

```bash
cd stage-1/01-autonomous-ibvs-uav
python -m pip install -r requirements.txt

cd ../02-helmet-cuas-net-launcher
python -m pip install -r requirements.txt

cd ../04-passive-rf-perimeter
python -m pip install -e ".[dev]"   # stdlib-only runtime/simulation/gateway

cd ../05-navigation-integrity-monitor
python -m pip install -e ".[dev]"   # stdlib-only runtime/simulation, read-only monitor

cd ../06-passive-timing-integrity-monitor
python -m pip install -e ".[dev]"   # stdlib-only runtime/simulation, read-only timing monitor

cd ../07-passive-acoustic-bearing-monitor
python -m pip install -e ".[dev]"   # stdlib-only runtime/simulation, read-only acoustic monitor

cd ../08-passive-magnetic-heading-monitor
python -m pip install -e ".[dev]"   # stdlib-only runtime/simulation, read-only magnetic monitor

cd ../09-passive-altitude-integrity-monitor
python -m pip install -e ".[dev]"   # stdlib-only runtime/simulation, read-only altitude monitor

cd ../10-passive-attitude-integrity-monitor
python -m pip install -e ".[dev]"   # stdlib-only runtime/simulation, read-only attitude monitor
```

## Before opening a pull request

1. Keep changes scoped to one project unless a root-level change is required.
2. Add or update unit and property tests for pure logic (geometry, guidance, state
   machines, trigger gating, freshness checks, bearing fusion, tracking, perimeter
   alerting, navigation filtering, integrity/fault-exclusion, timing offset filtering,
   timing integrity/holdover/fault-exclusion, acoustic TDOA geometry/solver, acoustic
   channel fault exclusion/recovery, bearing integrity limits, magnetic horizontal-field
   geometry/solver, magnetic channel fault exclusion/recovery, heading integrity limits,
   altitude vertical helpers/solver, altitude channel fault exclusion/recovery, altitude
   uncertainty/jump integrity limits, quaternion/Euler attitude conversion, robust
   quaternion-attitude solver, attitude channel geodesic fault exclusion/recovery, and
   attitude uncertainty/jump integrity limits).
3. Run `make check`; this includes Ruff, strict `mypy`, and the 90% coverage gate. Run
   `make format` before committing formatting changes.
4. Update the relevant README, safety checklist, or risk register when behavior or limits
   change.
5. Describe hardware/RF validation separately from software tests. Do not claim a flight,
   launcher, UGV, RF bench, navigation receiver/odometry bench, timing receiver/oscillator
   bench, microphone/acoustic-array/audio bench, magnetometer/magnetic-bench, barometer/
   pressure-sensor/barometric bench, IMU/gyroscope/accelerometer/inertial-sensor bench, or
   field test that was not performed. Fake-socket, navigation simulation, timing simulation,
   acoustic TDOA simulation, magnetic horizontal-field simulation, scalar-altitude
   simulation, and quaternion-attitude simulation tests are not hardware bench evidence.

## Safety rules for hardware changes

- Remove propellers, payloads, and the CO₂ cartridge before powered bench tests.
- Never bypass the Safe/Arm path or replace a placeholder credential with a real one.
- Document servo endpoints, sensor calibration values, and failsafe behavior.
- Treat stale telemetry, missing detections, missing bearings, poor geometry, and lost
  links as unsafe conditions.
- Keep the passive RF project receive-only: do not add transmit, jamming, interception, or
  effector interfaces, and do not connect real antennas/receivers without legal/spectrum
  review.
- Keep the navigation integrity monitor passive/read-only: do not add a GNSS receiver,
  serial/network/hardware adapter, guidance, actuator, or control-command interface, and do
  not generate real GNSS interference. Do not present simulation as receiver or bench
  validation.
- Keep the timing integrity monitor passive/read-only: do not add a PPS/NTP network client,
  serial/oscillator/system-clock-write/hardware adapter, RF capture, actuator, or
  control-command interface, and do not query or manipulate live timing services. Do not
  present simulation as PPS, NTP, receiver, oscillator, or bench validation.
- Keep the acoustic-bearing monitor passive/read-only: do not add audio capture, raw-audio
  persistence/storage, waveform synthesis, microphone/array hardware, network, RF,
  surveillance/targeting, actuator, or control-command interfaces. Do not generate acoustic
  interference, record personal data, or present TDOA simulation as microphone/acoustic
  array/bench validation.
- Keep the magnetic-heading monitor passive/read-only: do not add magnetometer drivers,
  I2C/SPI buses, magnetic-field generation/cancellation, coils/demagnetizers, network, RF,
  anomaly-targeting, surveillance, actuator, or control-command interfaces. Do not generate
  or cancel magnetic fields, target anomalies, or present field-vector simulation as
  magnetometer/calibrated-compass/magnetic-bench validation.
- Keep the altitude-integrity monitor passive/read-only: do not add barometer or
  pressure-sensor drivers, I2C/SPI buses, pressure-to-altitude conversion/temperature
  compensation in this prototype, radar/lidar or GNSS inputs, terrain database,
  flight-controller/autopilot, network, RF, actuator, or control-command interfaces. Do not
  use it as the sole altitude source, interfere with airspace systems, connect it to a
  flight-control loop, or present scalar-altitude simulation as barometer, calibrated-
  altimeter, radar/lidar/GNSS, barometric-bench, or field validation.
- Keep the attitude-integrity monitor passive/read-only: do not add IMU, gyroscope,
  accelerometer, or magnetometer drivers, I2C/SPI buses, raw inertial-sample acquisition,
  gyro integration, bias/scale/misalignment calibration, AHRS fusion, magnetometer/GNSS
  aiding, flight-controller/autopilot, network, RF, actuator, or control-command interfaces.
  Do not use it as the sole attitude source, interfere with airspace systems, connect it to
  an inertial driver or flight-control loop, or present quaternion-attitude simulation as
  IMU, calibrated-AHRS, attitude/navigation, inertial-bench, or field validation.
- Do not include live credentials, private keys, RF/navigation/timing/acoustic/magnetic/
  barometric-altitude/inertial captures, raw audio/pressure/inertial/sensor dumps, location
  data, or personal data in commits.

## Commit style

Use short, imperative commit subjects, for example:

```text
Add IBVS guidance unit tests
Fix ToF freshness gate
Document launcher calibration checklist
```

By contributing, you agree that your contribution is licensed under the repository's MIT
License.
