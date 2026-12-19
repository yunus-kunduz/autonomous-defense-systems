# Deterministic scenario fixtures

These CSV files are **synthetic regression fixtures**, not recorded camera, ToF, launcher, or
field data. They were generated analytically to exercise the pure replay and scenario
harnesses:

- `approaching.csv`: a fast, sustained loom with a valid closing range; the trigger should fire.
- `person_walk.csv`: slow growth and slow closure; the trigger must not fire.
- `stale_tof.csv`: the target looms but the range reading becomes stale; the trigger must not fire.

They are released under the repository's MIT license. They contain no personal, sensor, or
field data and must not be presented as bench, launcher, or hardware evidence.
