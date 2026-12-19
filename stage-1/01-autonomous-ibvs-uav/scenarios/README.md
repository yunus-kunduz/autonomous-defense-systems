# Deterministic scenario fixtures

These CSV files are **synthetic regression fixtures**, not recorded flight data. They were
generated analytically to exercise the pure replay and scenario harnesses:

- `approach_center.csv`: far target, then a visible low target, then a terminal sample.
- `offset_target.csv`: target remains outside the usable image area.
- `telemetry_loss.csv`: the source stops before a terminal condition.

They are released under the repository's MIT license. They contain no personal, sensor, or
field data and must not be presented as flight, bench, or hardware evidence.
