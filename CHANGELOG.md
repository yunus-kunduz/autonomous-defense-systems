# Changelog

All notable changes are documented here. The project follows a lightweight semantic
versioning approach: `MAJOR` for incompatible safety/API changes, `MINOR` for new tested
capabilities, `PATCH` for fixes and documentation.

## [0.4.0] — 2026-12-15

### Added

- Stdlib-only runtime layer in both packages:
  - deterministic `FakeClock` and production `SystemClock`;
  - validated `RuntimeConfig` with stable SHA-256 config fingerprints;
  - versioned JSONL event log with run/scenario/code-revision/evidence metadata;
  - heartbeat supervisor that starts `STALE`, becomes `OK` only after a heartbeat, and
    latches `FAULT` until an explicit reset.
- Hypothesis property tests for clamps, rotation distance, projection bounds, payload
  fail-safe behavior, trigger gates, and finite closing-speed estimates.
- Architecture tests that reject hardware/ML imports inside core.
- Fault-injection tests for stale heartbeats, clock rollback, invalid clocks, sticky
  faults, and reset behavior.
- `py.typed` markers and strict `mypy` checks for both packages.
- CI type-check and 90% coverage gates; package builds still run after quality checks.
- CI smoke-installs each built wheel, imports its runtime package, and runs `twine check`.
- Automated suite expanded to 98 tests (47 for Project 01, 51 for Project 02).

### Changed

- Development extras now include `pytest-cov`, `hypothesis`, and `mypy`.
- `make check` now runs Ruff, strict `mypy`, and coverage-gated tests.
- README, architecture, requirements, validation plan, risk register, and roadmap document
  the runtime layer and its Phase 2 integration boundary.

### Safety

- The hardware UAV loop now calls the shared `tracking_command` guidance law instead of
  duplicating unclamped yaw/descent math.
- Non-finite projection values now fall back to the slow scan command instead of producing
  an aggressive guidance command.
- Distance freshness rejects non-finite or backwards timestamps, so a clock rollback cannot
  make stale ToF data look fresh.
- The supervisor rejects a heartbeat timestamp that moves backwards instead of accepting it
  as fresh evidence. An empty fault reason latches `unspecified-fault` instead of raising
  and leaving the supervisor in `OK`.
- Event logs reject non-finite timestamps and data, emit strict JSON (`allow_nan=False`),
  and do not record an event in memory when the sink write fails.
- `RuntimeConfig.from_mapping` rejects unknown keys, wrong types, empty identifiers, and
  `bool` freshness limits; non-unit evidence requires an explicit code revision.
- The supervisor is not yet wired into the live entry points. Existing `try/finally` safe
  paths remain authoritative until Phase 2 adapter integration.
- Event data is explicitly limited to derived metrics and reason strings; no credentials,
  raw video, or personal data.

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
