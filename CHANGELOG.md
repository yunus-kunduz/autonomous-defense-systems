# Changelog

All notable changes are documented here. The project follows a lightweight semantic
versioning approach: `MAJOR` for incompatible safety/API changes, `MINOR` for new tested
capabilities, `PATCH` for fixes and documentation.

## [0.3.0] — 2026-12-14

### Added

- Pure replay harnesses for both projects:
  - `ibvs-replay` replays NED/yaw telemetry through geometry, guidance, and payload policy.
  - `helmet-cuas-replay` replays timestamped area/distance sequences through looming,
    freshness, and trigger gates.
- Replay tests for approaching, slow, stale, missing-target, and CSV-loading paths.
- FMEA with UAV and launcher failure modes, RPN scoring, barriers, and verification.
- CLI entry points for both replay harnesses.

### Changed

- The detector replay path now mirrors the live missing-target behavior: no new distance
  sample is accepted while the target is absent.
- Documentation links include the replay harnesses and FMEA.

## [0.2.0] — 2026-12-14

### Added

- Pure `ibvs_uav.core` package with geometry, guidance, mission state, and payload policy.
- Pure `helmet_cuas.core` package with looming, distance/freshness, trigger, and launcher
  state logic.
- Unit-test suites for safety gates, projections, clamps, and state transitions.
- CI matrix for Python 3.10–3.12, lint/format checks, and package builds.
- Pre-commit hooks, Makefile, issue/PR templates, contributing/security/conduct docs.
- Requirements, architecture, validation plan, risk register, ADR, hardware calibration,
  and ML evaluation protocol.
- `ROADMAP.md` and explicit evidence levels for simulation/bench/field claims.

### Changed

- SITL and hardware entry points now use the shared geometry/guidance/payload core.
- Helmet detector now uses the shared looming, distance, trigger, and launcher-state core.
- Root README documents the package layout, quality gates, and limitations.

### Fixed

- Payload policy treats invalid altitude as `SAFE`.
- Missing target clears looming history and resets the distance tracker.
- Stale ToF readings block triggering and zero the closing-speed estimate.
- Launcher fire-once behavior is explicit in a state machine.

## [0.1.0] — 2026-12-14

- Initial public research baseline: IBVS UAV SITL/hardware scripts and helmet C-UAS
  detector, documentation, MIT license, citation metadata, GitHub Pages, and pre-release.
