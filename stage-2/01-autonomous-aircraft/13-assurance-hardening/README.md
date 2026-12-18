# P11 — Assurance Hardening (Reference Baseline)

Host/reference assurance-hardening package for the Stage 2 / Project 01 unarmed civil
hybrid VTOL aircraft baseline. It closes the P11 traceability audit, emits a deterministic
reference SBOM, verifies host secure-update envelopes against a pure-Python RFC 8032
Ed25519 model, and exercises a P3–P7-to-P8 C host component SIL bridge feasibility harness.

## Elements

- `assurance_hardening.traceability`: parses P1 SYS/SWR/SAF tables, the P1 traceability
  matrix, P9 test cards, and P10 safety-requirement rows; audits parent consistency,
  direct card coverage, inherited SWR verification links, and gaps/issues.
- `assurance_hardening.links`: frozen register of SWR-to-implementation artifact links and
  package-test/evidence verification links for SWRs not directly tagged by P9 cards.
- `assurance_hardening.sbom`: deterministic CycloneDX 1.5-compatible subset JSON with
  first-party P3–P11 source digests and declared third-party dependencies.
- `assurance_hardening.ed25519` / `secure_update`: pure-Python Ed25519 reference sign/verify
  and a fail-closed update envelope verifier (payload digest, trusted/revoked key, signature,
  anti-rollback, safe artifact paths, duplicate-path guard, artifact size/SHA-256).
- `assurance_hardening.sil_bridge` + `csrc/p11_sil_driver.c`: fixed-frame binary bridge that
  links P8 `libfcc_embedded.a`, drives P3 trim and sampled P6 scenario command frames,
  saturation sweeps, and health/watchdog gate cases, and compares every output with a
  Python reference mirror.
- `assurance_hardening.boundary`: P11 AST identifier boundary scan plus consumed P10
  boundary snapshot.

## Commands

From `stage-2/01-autonomous-aircraft/`:

```bash
.venv/bin/pip install --no-deps -e ./13-assurance-hardening
make PYTHON=.venv/bin/python p11-check
.venv/bin/python -m pytest 13-assurance-hardening/tests -q
make PYTHON=.venv/bin/python p11-evidence
```

The evidence generator writes 12 deterministic files under `12-results-and-evidence/p11/`
(`p11_results.md`, `p11_summary.json`, `p11_requirement_traceability.csv`,
`p11_traceability_summary.json`, `p11_sbom.json`, `p11_update_envelope.json`,
`p11_update_verification.json`, `p11_sil_bridge_results.csv`,
`p11_sil_bridge_summary.json`, `p11_boundary_audit.json`, `p11_artifact_index.csv`,
`p11_provenance.json`) and records a 57-entry artifact index and P11 source/input SHA-256.

## Reference results (host, 2026-12-18)

- **Traceability:** 96/96 requirements covered (43/43 SYS, 31/31 SWR, 22/22 SAF, 100%);
  direct P9 card coverage SYS 31/43, SWR 18/31, SAF 22/22; 12 SYS closed via SWR and 13 SWR
  via registered package-test/evidence links; 31/31 SWR implementation links; 0 gaps,
  0 issues, 0 doc/matrix mismatches.
- **SBOM:** deterministic CycloneDX 1.5-compatible subset, 13 components (9 first-party
  P3–P11 packages/sources including P8 `fcc-embedded`, 4 declared third-party dependencies:
  `matplotlib`, `numpy`, `pymavlink`, `scipy`).
- **Secure update:** release v2 over installed v1 accepted with all 7 checks true (format,
  trusted key, signature, payload digest, anti-rollback, artifact list, artifact SHA-256);
  6/6 negative cases rejected (payload tamper, re-signed artifact hash tamper, rollback,
  revoked key, path traversal build guard, duplicate path guard); public RFC 8032
  test-vector key only.
- **SIL bridge:** `HOST_COMPONENT_SIL_FEASIBILITY_ONLY`; 7 scenarios / 137 frames (P3 hover
  and wing trim, 3 sampled P6 scenarios, 4-frame clamp sweep, 4-frame health/watchdog gate),
  137/137 matched, 0 mismatches, max absolute output error 0.0; fixed 48-byte input and
  56-byte output little-endian frames linked against P8 `libfcc_embedded.a`.
- **Boundary audit:** PASS, 0 P11 findings; consumed P10 snapshot PASS; no second
  cargo-release path and no weapon/effector/targeting/engagement interface.
- **Tests:** 13 pytest tests (RFC 8032 vectors, Ed25519 misuse/tamper, envelope tamper/
  rollback/revocation/malformed, build guards, SBOM determinism/structure, traceability
  counts/synthetic gap/doc-matrix/card/column mismatches, SIL bridge zero mismatch/clamp/
  health/non-finite, boundary scan PASS + synthetic violation, evidence consistency,
  stdlib-only imports/metadata). Stdlib-only package, Python >=3.10.

Disposition: `ASSURANCE_HARDENING_REFERENCE_COMPLETE_WITH_EXTERNAL_GAPS`;
`operational_release_authorized=false`, `certification_claimed=false`,
`airworthiness_claimed=false`.

## Scope and limits

P11 is host/reference engineering evidence only. It is not a certification, airworthiness,
operational release, qualified crypto/HSM/secure-boot implementation, certified SBOM tool,
full P3–P7-to-C SIL, target RTOS/IMA execution, HIL, Iron Bird, or flight test. It adds no
cargo-release command path and no weapon/effector/targeting/engagement interface. The 13
HIL/Iron Bird/flight test cards in P9 remain NOT_EXECUTED; traceability closure uses
explicitly labelled registered test/evidence links and via-SWR SYS inheritance, not extra
executed P9 test cards.
