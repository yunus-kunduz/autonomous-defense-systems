# Route, Site and Geofence Planner

- **Baseline:** P7 (2026-12-18), revision P7-RevA
- **Status:** Host-simulation reference only; not executed on target hardware or in the field
- **Related:** [P7 README](../README.md), [Scenario matrix](../simulation/scenario_matrix_and_limitations.md), [`mission_parameters.json`](../data/mission_parameters.json), [`planner_route.csv`](../data/planner_route.csv)

## 1. Scope and authority boundary

The planner converts an operator-selected site list into an ordered route (home → sites → home), validates geofence, no-go zones, site spacing and energy feasibility, and produces a machine-readable plan for the P7 scenario reference. It consumes the P6 site positions and the P4 energy budget; it has **no direct release authority** and cannot command actuators or the payload gate. A valid plan only permits the mission state machine (`SM-MA-001`) to proceed to the next site; every placement still requires the P5 single placement gate and the HITL/HOTL approval path in [Authority and operator HMI](../operator/authority_and_hmi.md). The planner refuses to start a mission on geofence violation, spacing violation or energy infeasibility, and it never bypasses P6 fail-closed site verification.

## 2. Inputs and planning rules

| Input | Value | Source |
| :--- | :--- | :--- |
| World | 20 m × 20 m, home (2, 2) | `mission_parameters.json` |
| Geofence | x 1–19 m, y 1–19 m | `mission_parameters.json` |
| No-go zones | Z1 x 7–9 m / y 6–8 m; Z2 x 12.5–14.5 m / y 9.5–11.5 m | `mission_parameters.json` |
| Nominal sites | S1 (4,3), S2 (6,5), S3 (10,4), S4 (14,5), S5 (16,8), S6 (15,12), S7 (11,15), S8 (5,14) | `mission_parameters.json` |
| Site spacing | minimum 1.0 m, maximum 10.0 m between consecutive sites | `mission_parameters.json` |
| Replan grid | 0.25 m resolution, 0.3 m obstacle inflation, 4-connected A* | `mission_parameters.json` |
| Speed/power | 0.3333 m/s walking, 36 W walking, 45 W placement for 8 s per site | P3/P4 baseline |
| Budget | 43.29 Wh mission-available; reserve floor 13.32 Wh | P4 baseline |

Route length is the sum of straight legs between waypoints in the ordered site list. Mission energy is walking energy `36 W × (route_length / 0.3333 m/s) / 3600` plus placement energy `45 W × 8 s / 3600 × site_count`. A plan is energy-feasible when total energy is ≤ the supplied budget. For the short low-energy scenario the planner drops sites from the end of the ordered list until the remaining route is feasible; if no non-empty site set fits, the mission is denied with `ENERGY_INFEASIBLE`. No-go avoidance checks segment/axis-aligned-rectangle intersection; the A* replanner uses 4-connected grid cells outside the inflated no-go zones and inside the geofence.

## 3. Scenario results

| Scenario | Seed | Input | Result | Status |
| :--- | ---: | :--- | :--- | :--- |
| `PL1_nominal_route_plan` | 701 | 8 sites, 43.29 Wh budget | **44.491 m**, **2.134863 Wh** (walk 1.334863 Wh + placement 0.8 Wh), spacing 2.828–6.083 m, geofence/no-go clear | PASS |
| `PL2_nogo_replan` | 702 | Raw home→S6 (15,12) | Direct 16.401 m crosses no-go; A* replan **(2,2)→(2,12)→(15,12) 23.000 m**, clear of inflated no-go and inside geofence | PASS |
| `PL3_geofence_reject` | 703 | Proposed point (20.5, 10) | Outside geofence 1–19 m → `REJECTED` / `GEOFENCE_VIOLATION`, mission not started | PASS |
| `PL4_site_spacing_reject` | 704 | Sites (4,3) and (4.5,3.3) | Spacing **0.583 m** < 1.0 m → `REJECTED` / `SPACING_VIOLATION`, mission not started | PASS |
| `PL5_low_energy_skip_replan` | 705 | 1.6 Wh budget | Full 2.134863 Wh > 1.6 Wh; replan keeps S1–S5 (5 sites), **32.148 m**, **1.464536 Wh**, skips S6/S7/S8, returns home | PASS |
| `PL6_energy_infeasible_deny` | 706 | 0.05 Wh budget | No non-empty site set feasible → `REJECTED` / `ENERGY_INFEASIBLE`, mission not started | PASS |

The nominal route waypoint table is recorded in [`planner_route.csv`](../data/planner_route.csv): HOME (2,2) → S1 (2.236 m cumulative) → S2 (5.064 m) → S3 (9.188 m) → S4 (13.311 m) → S5 (16.916 m) → S6 (21.039 m) → S7 (26.039 m) → S8 (32.122 m) → HOME (44.491 m). The last S8→HOME leg is 12.369 m and is not a site-to-site spacing check. Every waypoint is inside the geofence and every segment is clear of both no-go zones.

## 4. Integration and limitations

The planner output feeds the mission/authority state machine and the operator HMI route/map display (see [Authority and operator HMI](../operator/authority_and_hmi.md)). It does not replace P6 terrain-adaptive gait or perception: slopes, obstacles, dynamic people and localization loss are handled by P6 and P7 failsafe logic, not by the geometric planner. The reference is a 2-D grid/straight-leg model with no actuator dynamics, terrain cost, path smoothing, time-window constraints, multi-robot deconfliction or uncertainty-aware obstacle inflation. It is **host-simulation reference only**, not a field route planner; no target execution, physics engine, radio link test or field trial was performed. **No bench or field evidence exists.** Energy is a deterministic P4 allocation (walking 36 W, placement 45 W) rather than measured consumption, and the energy replan heuristic drops sites from the end rather than solving an optimal subset.
