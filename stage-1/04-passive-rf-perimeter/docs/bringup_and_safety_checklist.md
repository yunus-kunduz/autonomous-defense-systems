# Passive RF Perimeter Fusion Bring-up and Safety Checklist

This checklist is for **receive-only** integration of the passive RF perimeter prototype.
It is not a substitute for legal/spectrum review or a qualified safety review. The Python
repository contains no RF front end, antenna, sensor-node firmware, transmitter, jamming, or
effector code and has not been validated on physical RF hardware.

## Before connecting anything

- [ ] Obtain local legal/spectrum review for passive reception in the intended band and
      location. Do not intercept communications or collect personal data.
- [ ] Confirm every radio device is receive-only and that no transmit-capable radio,
      jammer, launcher, or effector can be commanded by this software.
- [ ] Use an isolated, authorized sensor network or localhost for UDP testing.
- [ ] Keep sensor-node positions documented in the local registry; never accept positions
      from incoming datagrams.
- [ ] Verify the UDP gateway binds only to the intended local interface and port.
- [ ] Keep credentials and network secrets out of command lines, logs, and committed files.

## Simulation and software checks

- [ ] Run `python3 src/sim_perimeter.py --steps 80` and confirm `final_state: "COMPLETE"`,
      confirmed tracks, and an alert transition with the summary note present.
- [ ] Run `--stale-measurements` and `--future-measurements`; both must reject all reports
      and produce no tracks or alerts.
- [ ] Silence enough sensors to break triangulation; confirm no tracks or alerts appear.
- [ ] Confirm JSONL events contain one object per line, a valid `code_revision`, and
      `evidence_level: "sim"` for simulation.
- [ ] Record the summary path, event-log path, seed, noise level, and code revision. Do not
      label simulation output as bench or field evidence.

## Sensor-node bench checks (when hardware becomes available)

- [ ] Measure sensor positions in one local tangent-plane frame and verify the north/east
      coordinate convention and compass bearing zero/rotation direction.
- [ ] Perform a known-bearing calibration with a non-transmitting reference source or
      shielded/authorized test emitter in accordance with local rules; record bias and
      uncertainty per node.
- [ ] Verify each node reports a realistic `sigma_rad` and quality value; test rejection
      above the configured maximum sigma and below minimum quality.
- [ ] Verify host receive timestamps, freshness limits, clock monotonicity, and behavior
      under node clock skew. The current design does not provide cross-node clock
      synchronization.
- [ ] Exercise packet loss, duplicate packets, reordered packets, malformed JSON, oversized
      datagrams, and future-dated/garbage timestamps; confirm drop/error events and no
      false alert.
- [ ] Verify receive timeout/budget behavior and that no track is created from fewer than
      two distinct sensors.
- [ ] Verify bind failure, socket closure, and network-loss paths return the documented
      nonzero codes and close the socket/event sink.
- [ ] Confirm no send/transmit call exists in the gateway process and that the operating
      system firewall blocks any unexpected outbound traffic.
- [ ] Review the lack of datagram authentication/replay protection before using anything
      beyond an isolated lab network.

## Perimeter and evidence boundary

- [ ] Validate zone radii, uncertainty margin, confirmation hits, and clear hysteresis
      against the intended site layout using logged synthetic or authorized bench inputs.
- [ ] Confirm tentative, coasting, and high-uncertainty tracks never raise alerts.
- [ ] Confirm stale/faulted supervisor ends the run as `DEGRADED` without new alerts.
- [ ] Record observed results only after they happen; a fake-socket test is not RF bench
      evidence, and no field deployment is claimed by this repository.
- [ ] Stop immediately on unexpected RF hardware behavior, unintended transmission,
      interference, or legal ambiguity.
