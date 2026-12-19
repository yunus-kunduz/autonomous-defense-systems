# Patrol UGV Bring-up and Safety Checklist

This checklist is for bench bring-up of the ground patrol prototype. It is not a
substitute for a qualified safety review. The Python repository contains no motor-controller
firmware and has not been validated on a physical vehicle.

## Before power

- [ ] Raise the drive wheels so no wheel can contact the ground or move the chassis.
- [ ] Use a fused bench supply or fused battery pack with an accessible emergency stop.
- [ ] Confirm the emergency stop cuts motor power independently of the host software.
- [ ] Confirm the motor driver and microcontroller have a watchdog that stops motors if
      serial commands stop arriving. Do not rely on the Python host for this.
- [ ] Inspect wiring polarity, common ground, and connector retention.
- [ ] Keep people, loose cables, and tools clear of the wheels and mechanism.

## Motor and wheel checks

- [ ] Verify motor direction with a low speed limit and wheels raised.
- [ ] Verify the `M,<left_mm_s>,<right_mm_s>` sign convention matches wheel direction.
- [ ] Verify the `S` command stops both motors and that host loss stops both motors.
- [ ] Verify a malformed or missing telemetry frame produces a stop on the next control
      cycle and within the firmware watchdog timeout.
- [ ] Verify maximum commanded speed is clamped to the configured limit.

## Sensor and safety checks

- [ ] Verify the pose yaw convention (north = +X, east = +Y; yaw is a compass heading,
      clockwise positive) and that body angular velocity is counter-clockwise positive
      (positive = left turn = decreasing yaw) on both the host and the microcontroller.
      Check that a positive angular command turns the vehicle left.
- [ ] Verify battery voltage scaling and the low-battery threshold of 11.1 V for a 3S pack
      (adjust the constant for the actual pack chemistry).
- [ ] Verify tilt magnitude sign/scale and the 0.5 rad stop threshold.
- [ ] Verify the forward range sensor reports metres and stops motion at the configured
      0.8 m stop distance, only clearing beyond 1.2 m.
- [ ] Verify missing, stale, and future-dated range samples stop motion.
- [ ] Verify the geofence boundary matches the physical test area before any outdoor run.
- [ ] Verify a stale heartbeat/supervisor and a step-limit exit both leave the vehicle
      stopped.

## Controlled low-speed test

- [ ] Start with wheels raised and a hand on the emergency stop.
- [ ] Lower the drive wheels only in a clear area with a tether or spotter.
- [ ] Run the shortest route at low speed and record the summary and JSONL event log.
- [ ] Confirm the vehicle returns home and enters `IDLE`, or stops safely with the recorded
      reason; do not disable any gate to make a run pass.
- [ ] Stop immediately on unexpected motion, direction reversal, sensor disagreement, or
      loss of communication.

## Evidence boundary

A successful simulation run is `SIM` evidence. A powered bench run is `BENCH` evidence only
after the observed behavior, wiring, and stop paths match the recorded log. No outdoor or
field operation is validated by this repository.
