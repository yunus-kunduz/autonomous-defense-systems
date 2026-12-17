# ADR-0002 — Civil Relief Cargo Release with Friendly Drop-Zone Verification

- **Status:** Accepted
- **Date:** 2026-12-17
- **Phase:** P1/P2 amendment; implementation begins in P3
- **Owners:** Systems Engineering / Safety / Mission Autonomy

## Context

The civil/industrial aircraft is used for disaster-relief logistics. A relief payload attached under the airframe must be releasable after an earthquake or other emergency. The aircraft must not release cargo unless it recognises the intended **friendly drop zone** and a human operator authorises the action.

This is not a weapon/effector function. The weapon/effector/SMS/LAR/targeting/combat-MUM-T exclusions of [ADR-0001](ADR-0001-product-scope-and-safety-boundary.md) remain unchanged.

## Decision

Add a civil relief cargo-release function with the following mandatory controls:

1. **Friendly drop-zone verification:** release is permitted only when the drop zone matches a pre-briefed site ID/geofence and is confirmed by at least two independent cues:
   - RTK-GNSS position within the configured drop-zone boundary;
   - a visual fiducial/marker or equivalent operator-recognised zone marker with quality/confidence above threshold;
   - operator visual/telemetry confirmation of the zone identity.
   An unknown, ambiguous, mismatched, or low-confidence zone is **not** treated as friendly.
2. **Human-in-the-loop release:** the release requires an authenticated HITL approval with a two-step confirmation and an explicit approval ID. HOTL alone is not sufficient for release. Expiry/denial of the approval inhibits release.
3. **Release envelope and interlocks:** release is permitted only in configured flight phases (initial baseline: hover/low-speed relief delivery), within altitude/speed/wind limits, with cargo lock/mass/CG valid, drop zone clear/occupancy known, geofence valid, datalink/authority valid, and no critical health fault. Any invalid/unknown condition causes a fail-closed inhibit.
4. **Physical/test safety:** a ground/physical safe-arm interlock, release-actuator isolation for ground tests, and test-mode logging are required. No release is permitted on the ground or during a transition/cruise phase unless a future approved configuration explicitly enables it.
5. **Post-release handling:** update mass/CG/energy state immediately after release, reconfigure flight control/envelope limits, and prohibit a second release until the cargo state is reset and a new approval is granted.
6. **No weapon/effector path:** the cargo-release actuator and software path are dedicated to civil relief cargo; they shall not be connected to, reused for, or emulated as a weapon/effector release.

## Consequences

- New requirements `SYS-PLT-004` (revised), `SYS-PLT-006`–`SYS-PLT-009`, `SWR-PLT-003`–`SWR-PLT-006`, and `SAF-019`–`SAF-022` are added to the P1 baseline.
- The architecture gains a cargo-release manager, friendly drop-zone verifier, release safety gate, dedicated actuator output, and HITL approval path.
- The ICD gains `IF-CARGO` signals; no weapon/effector interface is added.
- Release is fail-closed by design. A missing camera/marker, uncertain zone, operator not confirming, invalid mass/CG, or unsafe flight state prevents release rather than guessing.
- P3 simulation will include a hover cargo-release scenario and a friendly-zone release-gate scenario matrix; real release hardware remains unverified until HIL/Iron Bird/field testing with an industry partner.
