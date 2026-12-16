# Security Policy

## Supported versions

This repository is a research prototype. Security fixes are applied to the `main` branch;
no long-term support branch is currently maintained.

## Reporting a vulnerability

Please do not open a public issue for a vulnerability that could enable unsafe actuation,
credential exposure, remote control of hardware, unintended RF transmission/interference,
alert suppression/spoofing in the passive RF prototype, navigation integrity state
corruption/false-trust/misleading untrusted navigation estimates, timing integrity
state corruption/false-lock/misleading holdover or untrusted timing estimates, acoustic
bearing integrity state corruption/false-trust/misleading bearing estimates or raw-audio
exposure, magnetic-heading integrity state corruption/false-trust/misleading heading
estimates or unintended magnetometer/field-generation interface exposure, altitude-
integrity state corruption/false-trust/misleading altitude estimates or unintended
barometer/pressure-sensor/flight-controller interface exposure, or attitude-integrity
state corruption/false-trust/misleading attitude estimates or unintended IMU/gyroscope/
accelerometer/magnetometer/flight-controller interface exposure.

Report privately to the repository owner through GitHub's private vulnerability reporting
or the contact listed in `CITATION.cff`. Include:

- the affected project and file;
- steps to reproduce;
- whether hardware, credentials, or safety limits are involved;
- any suggested mitigation.

You should receive an acknowledgement within a reasonable period. Please allow time for a
fix and coordinated disclosure.

## Credential handling

- Use placeholder values in committed configuration.
- Keep real Wi-Fi, Thinger.io, SinricPro, OTA, MAVLink, barometric/altitude,
  inertial/attitude, and sensor-network credentials in local environment files that are
  excluded by `.gitignore`.
- Rotate any credential that has ever been committed, even if the commit was later
  rewritten.
- Do not paste secrets into issues, pull requests, screenshots, or logs.

## Safety-relevant reports

A bug that can cause unintended payload arming, launcher discharge, motor spin-up, RF
transmission/interference, missed or spoofed perimeter alerts, corrupted navigation
integrity/fault-exclusion/protection-level reporting, corrupted timing
integrity/fault-exclusion/holdover reporting, magnetic-heading integrity/fault-exclusion
reporting, altitude-integrity/fault-exclusion reporting, attitude-integrity/fault-exclusion
reporting, or loss of failsafe behavior is
treated as safety-critical. Stop hardware/RF/timing/acoustic/magnetic/barometric/inertial
testing and use the Safe/Arm, receive-only, passive navigation, passive timing, passive
acoustic, passive magnetic, passive altitude, or passive attitude bring-up procedures in the
relevant project README until the issue is resolved. The passive RF UDP gateway does
not yet provide datagram authentication/replay protection and must only be used on an
isolated, authorized network. The navigation integrity monitor has no hardware/network
interface and must never be used as the sole navigation source or connected to a control
loop. The timing integrity monitor has no hardware/network/system-clock-write interface and
must never be used to steer an oscillator or system clock; do not query or manipulate live
timing services. The acoustic-bearing monitor has no audio-capture/raw-audio/network/control
interface and must never be used for surveillance/targeting or connected to a capture
pipeline, effector, or control loop; do not record raw audio or personal data or generate
acoustic interference. The magnetic-heading monitor has no magnetometer-driver/I2C/SPI,
field-generation/cancellation, network, or control interface and must never be connected to
a magnetometer/field generator, effector, or control loop; do not generate or cancel magnetic
fields, target magnetic anomalies, or retain location/personal data. The altitude-integrity
monitor has no barometer/pressure-sensor driver, I2C/SPI, radar/lidar/GNSS/terrain,
pressure-conversion, flight-controller, network, or control interface and must never be used
as the sole altitude source or connected to barometer hardware, a flight controller/
autopilot, an effector, or a control loop; do not interfere with airspace systems or retain
raw pressure/temperature data or location/trajectory labels. The attitude-integrity monitor
has no IMU/gyroscope/accelerometer/magnetometer driver, I2C/SPI, raw inertial acquisition,
calibration/AHRS fusion, flight-controller, network, or control interface and must never be
used as the sole attitude source or connected to inertial hardware, a flight controller/
autopilot, an effector, or a control loop; do not interfere with airspace systems or retain
raw inertial data or location/trajectory labels.
