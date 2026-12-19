# Stage 1 — Subsystem Research Projects

Stage 1 holds ten independent subsystem projects. Each project is a standalone Python
package with its own source tree, tests, documentation, and CI matrix entry. Numbering
runs from `01` to `10` and is scoped to this stage; Stage 2 restarts at `01`.

## Projects

| Project | Focus |
| :--- | :--- |
| [01 — Autonomous IBVS UAV](01-autonomous-ibvs-uav/) | Image-based visual-servoing terminal guidance with an inert training payload and deterministic mission harness. |
| [02 — Helmet C-UAS Net Launcher](02-helmet-cuas-net-launcher/) | Helmet-mounted counter-UAS detector and compressed-CO₂ net launcher with trigger gating and state-machine safety. |
| [03 — Autonomous Ground Patrol UGV](03-autonomous-ground-patrol-ugv/) | Differential-drive waypoint patrol with obstacle stop, geofence, and battery/tilt/telemetry safety gates. |
| [04 — Passive RF Perimeter](04-passive-rf-perimeter/) | Receive-only bearing-only fusion, robust triangulation, multi-target tracking, and uncertainty-aware perimeter alerts. |
| [05 — Navigation Integrity Monitor](05-navigation-integrity-monitor/) | Read-only GNSS/odometry fusion with innovation gating, fault exclusion, protection levels, and a latched fail-closed state. |
| [06 — Passive Timing Integrity Monitor](06-passive-timing-integrity-monitor/) | Read-only timing-offset monitoring with a bounded clock filter, source exclusion, holdover reporting, and a latched fail-closed state. |
| [07 — Passive Acoustic Bearing Monitor](07-passive-acoustic-bearing-monitor/) | Read-only TDOA bearing solving with robust seeding, channel fault quarantine/recovery, and a latched fail-closed state. |
| [08 — Passive Magnetic Heading Monitor](08-passive-magnetic-heading-monitor/) | Read-only horizontal-field heading solving with multi-channel fault exclusion and a latched fail-closed state. |
| [09 — Passive Altitude Integrity Monitor](09-passive-altitude-integrity-monitor/) | Read-only scalar-altitude solving with jump limits, channel fault exclusion, and a latched fail-closed state. |
| [10 — Passive Attitude Integrity Monitor](10-passive-attitude-integrity-monitor/) | Read-only quaternion-attitude solving with geodesic residuals, fault exclusion, and a latched fail-closed state. |

## Engineering rules

- **Shared philosophy, separate hardware:** the projects share safety and documentation
  conventions but target different platforms; each keeps its own deployment boundary.
- **Read-only monitors stay read-only:** Stages 05–10 are passive monitors with no
  actuator or control output.
- **Evidence over claims:** simulation results are labelled as simulation; no hardware,
  bench, or field validation is claimed unless executed and recorded.
