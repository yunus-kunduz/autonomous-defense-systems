# Roadmap

The goal is a professional, testable research baseline before adding features. Each phase
ends with a green CI run and updated documentation.

## Phase 0 — Baseline and hygiene (complete)

- MIT license, citation metadata, GitHub Pages, v0.1.0 pre-release.
- Documentation and credential cleanup.
- Repository-wide README, security policy, contribution guide.

## Phase 1 — Architecture and quality gates (this change)

- [x] Pure core packages for both projects.
- [x] Unit tests for geometry, guidance, payload policy, mission/launcher state, looming,
      distance freshness, and trigger evaluation.
- [x] CI matrix, lint/format checks, package build, pre-commit hooks.
- [x] Requirements, architecture, validation, risk, ADR, and evaluation protocol docs.
- [x] README links and documented limitations.

## Phase 1.5 — Runtime, coverage, and fault injection (this change)

- [x] Strict `mypy` checks for both core packages.
- [x] 90% coverage floor with branch coverage.
- [x] Hypothesis property tests for bounds and fail-safe invariants.
- [x] Versioned JSONL runtime events and stable config fingerprints.
- [x] Deterministic fake clock and heartbeat/stale-data supervisor.
- [x] Fault-injection and architecture tests (no hardware imports in core).
- [x] CI type-check and coverage gates.

## Phase 2 — Replay and SITL integration

- [x] Pure replay harnesses for both projects.
- [x] Replay tests for positive, negative, stale, and missing-target sequences.
- [x] CLI entry points and CSV formats documented.
- [ ] Record a small, licensed negative/positive replay set.
- [ ] Add SITL scenario scripts with deterministic seeds and logged metrics.
- [ ] Wire the supervisor and event log into the live entry points.
- [ ] Add safety-critical branch coverage and mutation-testing targets.
- [ ] Extract MAVLink/camera/servo adapters behind small interfaces.

## Phase 3 — Hardware-in-the-loop and safety review

- [ ] Bench fixture for servo pulse measurement and ToF calibration.
- [ ] HIL test for payload SAFE/ARMED output and launcher fire-once behavior.
- [ ] FMEA review with hardware, mechanical, and power failure modes.
- [ ] Independent review of the CO₂ launcher and inert payload enclosure.

## Phase 4 — Data, model, and field readiness

- [ ] Dataset card, model card, and reproducible evaluation report.
- [ ] Field-test protocol with legal/airspace review and abort criteria.
- [ ] Versioned release notes with evidence level for every claim.

## Non-goals

- Live pyrotechnics or explosive payloads.
- Autonomous operation against people.
- Bypassing the physical Safe/Arm switch.
- Claims of certified or operational capability.
