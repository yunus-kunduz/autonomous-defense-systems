"""Bounded two-state clock-offset filter for timing-integrity monitoring.

The state is ``[offset_s, drift_s_per_s]`` where offset is source-minus-local clock error and
drift is its rate of change. The filter consumes gated offset observations and has no
control, network, hardware, or system-clock interface.
"""

from __future__ import annotations

import math
from dataclasses import dataclass

from .clock_math import require_finite

Matrix2 = tuple[tuple[float, float], tuple[float, float]]


class FilterError(RuntimeError):
    """A fail-closed filter error with a stable reason code."""

    def __init__(self, reason: str, detail: str) -> None:
        self.reason = reason
        self.detail = detail
        super().__init__(f"{reason}: {detail}")


def _matrix2_from_rows(rows: list[list[float]]) -> Matrix2:
    if len(rows) != 2 or any(len(row) != 2 for row in rows):
        raise ValueError("matrix must be 2x2")
    values = tuple(tuple(float(value) for value in row) for row in rows)
    if any(not math.isfinite(value) for row in values for value in row):
        raise ValueError("matrix values must be finite")
    return (
        (values[0][0], values[0][1]),
        (values[1][0], values[1][1]),
    )


def _rows2(matrix: Matrix2) -> list[list[float]]:
    return [list(row) for row in matrix]


def _matmul2(first: Matrix2, second: Matrix2) -> Matrix2:
    rows: list[list[float]] = []
    for row in first:
        rows.append(
            [row[0] * second[0][column] + row[1] * second[1][column] for column in range(2)]
        )
    return _matrix2_from_rows(rows)


def _transpose2(matrix: Matrix2) -> Matrix2:
    return _matrix2_from_rows([[matrix[row][column] for row in range(2)] for column in range(2)])


def _symmetrize2(matrix: Matrix2) -> Matrix2:
    rows = _rows2(matrix)
    value = (rows[0][1] + rows[1][0]) / 2.0
    rows[0][1] = value
    rows[1][0] = value
    return _matrix2_from_rows(rows)


def _validate_sigma(sigma: float, name: str) -> float:
    value = require_finite(sigma, name)
    if value <= 0.0:
        raise ValueError(f"{name} must be positive")
    return value


@dataclass(frozen=True)
class FilterConfig:
    """Clock-model process and initialization noise parameters."""

    drift_process_sigma_s_per_s: float = 0.0005
    initial_offset_sigma_s: float = 0.0005
    initial_drift_sigma_s_per_s: float = 0.0002
    max_dt_s: float = 2.0

    def __post_init__(self) -> None:
        drift_process = _validate_sigma(
            self.drift_process_sigma_s_per_s, "drift_process_sigma_s_per_s"
        )
        offset = _validate_sigma(self.initial_offset_sigma_s, "initial_offset_sigma_s")
        drift = _validate_sigma(self.initial_drift_sigma_s_per_s, "initial_drift_sigma_s_per_s")
        max_dt = _validate_sigma(self.max_dt_s, "max_dt_s")
        object.__setattr__(self, "drift_process_sigma_s_per_s", drift_process)
        object.__setattr__(self, "initial_offset_sigma_s", offset)
        object.__setattr__(self, "initial_drift_sigma_s_per_s", drift)
        object.__setattr__(self, "max_dt_s", max_dt)


@dataclass(frozen=True)
class Innovation:
    """A scalar offset innovation and its Mahalanobis distance."""

    kind: str
    residual_s: float
    variance_s2: float
    mahalanobis_sq: float

    def __post_init__(self) -> None:
        if not self.kind.strip():
            raise ValueError("kind must not be empty")
        require_finite(self.residual_s, "residual_s")
        variance = require_finite(self.variance_s2, "variance_s2")
        mahalanobis = require_finite(self.mahalanobis_sq, "mahalanobis_sq")
        if variance <= 0.0:
            raise ValueError("variance_s2 must be positive")
        if mahalanobis < 0.0:
            raise ValueError("mahalanobis_sq must be non-negative")
        object.__setattr__(self, "variance_s2", variance)
        object.__setattr__(self, "mahalanobis_sq", mahalanobis)


@dataclass(frozen=True)
class FilterState:
    """Immutable timing filter snapshot: offset and frequency drift."""

    timestamp_s: float
    offset_s: float
    drift_s_per_s: float
    covariance: Matrix2

    def __post_init__(self) -> None:
        timestamp = require_finite(self.timestamp_s, "timestamp_s")
        offset = require_finite(self.offset_s, "offset_s")
        drift = require_finite(self.drift_s_per_s, "drift_s_per_s")
        if len(self.covariance) != 2 or any(len(row) != 2 for row in self.covariance):
            raise ValueError("covariance must be 2x2")
        if any(not math.isfinite(value) for row in self.covariance for value in row):
            raise ValueError("covariance values must be finite")
        if any(self.covariance[row][row] < 0.0 for row in range(2)):
            raise ValueError("covariance diagonal must be non-negative")
        object.__setattr__(self, "timestamp_s", timestamp)
        object.__setattr__(self, "offset_s", offset)
        object.__setattr__(self, "drift_s_per_s", drift)

    @property
    def offset_std_s(self) -> float:
        return math.sqrt(self.covariance[0][0])

    @property
    def drift_std_s_per_s(self) -> float:
        return math.sqrt(self.covariance[1][1])


class ClockFilter:
    """Pure two-state clock filter with Joseph-form offset updates."""

    def __init__(self, config: FilterConfig | None = None) -> None:
        self._config = config if config is not None else FilterConfig()
        self._x: list[float] | None = None
        self._covariance: Matrix2 | None = None
        self._timestamp_s: float | None = None

    @property
    def config(self) -> FilterConfig:
        return self._config

    @property
    def is_initialized(self) -> bool:
        return self._x is not None

    @property
    def state(self) -> FilterState | None:
        if self._x is None or self._covariance is None or self._timestamp_s is None:
            return None
        return FilterState(
            timestamp_s=self._timestamp_s,
            offset_s=self._x[0],
            drift_s_per_s=self._x[1],
            covariance=self._covariance,
        )

    def reset(self) -> None:
        self._x = None
        self._covariance = None
        self._timestamp_s = None

    def initialize(self, offset_s: float, timestamp_s: float) -> FilterState:
        """Initialize offset from the first trusted reference observation."""

        now = require_finite(timestamp_s, "timestamp_s")
        offset = require_finite(offset_s, "offset_s")
        offset_sigma = self._config.initial_offset_sigma_s
        drift_sigma = self._config.initial_drift_sigma_s_per_s
        self._x = [offset, 0.0]
        self._timestamp_s = now
        self._covariance = _matrix2_from_rows(
            [
                [offset_sigma**2, 0.0],
                [0.0, drift_sigma**2],
            ]
        )
        return self._snapshot()

    def predict(self, timestamp_s: float) -> FilterState:
        """Propagate offset/drift to ``timestamp_s`` with clock process noise."""

        if self._x is None or self._covariance is None or self._timestamp_s is None:
            raise FilterError("not-initialized", "filter has no timing estimate")
        now = require_finite(timestamp_s, "timestamp_s")
        dt = now - self._timestamp_s
        if dt < 0.0:
            raise FilterError("time-backwards", "prediction time moved backwards")
        if dt > self._config.max_dt_s:
            raise FilterError(
                "dt-too-large",
                f"prediction interval {dt:.6f}s exceeds {self._config.max_dt_s:.6f}s",
            )
        if dt == 0.0:
            return self._snapshot()

        transition = _matrix2_from_rows([[1.0, dt], [0.0, 1.0]])
        q = self._config.drift_process_sigma_s_per_s**2
        process = _matrix2_from_rows(
            [
                [q * dt**3 / 3.0, q * dt**2 / 2.0],
                [q * dt**2 / 2.0, q * dt],
            ]
        )
        propagated = _matmul2(
            _matmul2(transition, self._covariance),
            _transpose2(transition),
        )
        rows = _rows2(propagated)
        for row in range(2):
            for column in range(2):
                rows[row][column] += process[row][column]
        self._covariance = _symmetrize2(_matrix2_from_rows(rows))
        self._x[0] += self._x[1] * dt
        self._timestamp_s = now
        return self._snapshot()

    def offset_innovation(self, offset_s: float, sigma_s: float) -> Innovation:
        """Return the innovation for one scalar offset observation."""

        if self._x is None or self._covariance is None:
            raise FilterError("not-initialized", "filter has no timing estimate")
        measurement = require_finite(offset_s, "offset_s")
        sigma = _validate_sigma(sigma_s, "sigma_s")
        residual = measurement - self._x[0]
        variance = self._covariance[0][0] + sigma**2
        if not math.isfinite(variance) or variance <= 0.0:
            raise FilterError("matrix-singular", "innovation variance is invalid")
        mahalanobis = residual * residual / variance
        if not math.isfinite(mahalanobis):
            raise FilterError("numeric-error", "innovation distance is not finite")
        return Innovation(
            kind="offset",
            residual_s=residual,
            variance_s2=variance,
            mahalanobis_sq=max(0.0, mahalanobis),
        )

    def update_offset(self, offset_s: float, sigma_s: float) -> FilterState:
        """Apply a Joseph-form scalar offset update."""

        if self._x is None or self._covariance is None:
            raise FilterError("not-initialized", "filter has no timing estimate")
        measurement = require_finite(offset_s, "offset_s")
        sigma = _validate_sigma(sigma_s, "sigma_s")
        innovation = self.offset_innovation(measurement, sigma)
        p00 = self._covariance[0][0]
        p10 = self._covariance[1][0]
        gain0 = p00 / innovation.variance_s2
        gain1 = p10 / innovation.variance_s2
        self._x[0] += gain0 * innovation.residual_s
        self._x[1] += gain1 * innovation.residual_s

        identity_minus_gain = _rows2(_matrix2_from_rows([[1.0, 0.0], [0.0, 1.0]]))
        identity_minus_gain[0][0] -= gain0
        identity_minus_gain[1][0] -= gain1
        transient = _matmul2(_matrix2_from_rows(identity_minus_gain), self._covariance)
        joseph = _matmul2(transient, _transpose2(_matrix2_from_rows(identity_minus_gain)))
        joseph_rows = _rows2(joseph)
        measurement_noise_factor = sigma**2
        gains = (gain0, gain1)
        for row in range(2):
            for column in range(2):
                joseph_rows[row][column] += measurement_noise_factor * gains[row] * gains[column]
        self._covariance = _symmetrize2(_matrix2_from_rows(joseph_rows))
        if not all(math.isfinite(value) for value in self._x):
            raise FilterError("numeric-error", "filter state is not finite")
        return self._snapshot()

    def _snapshot(self) -> FilterState:
        if self._x is None or self._covariance is None or self._timestamp_s is None:
            raise FilterError("not-initialized", "filter has no timing estimate")
        return FilterState(
            timestamp_s=self._timestamp_s,
            offset_s=self._x[0],
            drift_s_per_s=self._x[1],
            covariance=self._covariance,
        )
