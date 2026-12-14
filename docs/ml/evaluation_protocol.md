# Model and Replay Evaluation Protocol

## 1. Purpose

Provide a reproducible way to evaluate detection and trigger behavior without claiming
performance that has not been measured. This protocol is a baseline, not evidence of field
readiness.

## 2. Dataset card

Record for every evaluation set:

- source and license;
- collection date and location category (not precise sensitive coordinates);
- camera, lens, resolution, frame rate, exposure mode;
- target types, approach speeds, backgrounds, lighting;
- negative classes (people, vehicles, birds, stationary drones);
- annotation method and inter-rater checks;
- known gaps (rain, glare, occlusion, vibration).

Do not commit personal data or identifiable images without consent.

## 3. Detection metrics

- Precision, recall, and F1 at the deployed confidence threshold.
- False positives per minute on negative clips.
- Miss rate during the final 1.5 s before simulated impact.
- Bounding-box center error and area error versus annotation.
- Latency from frame capture to decision output (p50/p95).

Report the threshold and model version with every metric. A model name without weights,
preprocessing, and threshold is not reproducible.

## 4. Trigger metrics

For each replay clip, compute:

- first frame where the contour/ROI gate passes;
- looming ratio and window occupancy;
- ToF freshness ratio;
- closing speed and TTC at the decision frame;
- trigger decision and reason string;
- false-trigger count on negative clips;
- time margin between trigger and the configured TTC limit.

Acceptance for a release candidate:

- zero triggers on the negative set (people, stationary drones, camera shake, stale ToF);
- no trigger before the freshness/range/speed/TTC gates pass;
- documented miss cases, not hidden by aggregate accuracy.

## 5. Replay harness expectations

The pure core accepts synthetic sequences without a camera. The implemented harness feeds
`(timestamp, area)` and `(timestamp, distance)` sequences into:

- `LoomingTracker.update(area)`
- `DistanceTracker.update(distance, timestamp)`
- `evaluate_trigger(...)`

Use `helmet-cuas-replay replay.csv` for a CSV sequence. This allows regression tests for
the exact gate logic independent of OpenCV.

## 6. Model governance

- Pin the model file/version used for a result.
- Keep training data and weights out of git unless the license and size allow it.
- Record evaluation commands and environment versions.
- Re-evaluate after any model, camera, resolution, or threshold change.
- Never describe a SITL or desktop replay result as a field-validation result.
