"""Bounded 2D constant-velocity Kalman filter for navigation trust monitoring.

The filter consumes gated GNSS position and odometry velocity measurements. It has no
control output; the integrity monitor only uses its posterior covariance and innovation
statistics to decide whether navigation state may be trusted.
"""

from __future__ import annotations

import math
from dataclasses import dataclass

from .geometry import Vector2, require_finite

Matrix2 = tuple[tuple[float, float], tuple[float, float]]
Matrix4 = tuple[
    tuple[float, float, float, float],
    tuple[float, float, float, float],
    tuple[float, float, float, float],
    tuple[float, float, float, float],
]


class FilterError(RuntimeError):
    """A fail-closed filter error with a stable reason code."""

    def __init__(self, reason: str, detail: str) -> None:
        self.reason = reason
        self.detail = detail
        super().__init__(f"{reason}: {detail}")


def _identity4() -> Matrix4:
    return (
        (1.0, 0.0, 0.0, 0.0),
        (0.0, 1.0, 0.0, 0.0),
        (0.0, 0.0, 1.0, 0.0),
        (0.0, 0.0, 0.0, 1.0),
    )


def _matrix4_from_rows(rows: list[list[float]]) -> Matrix4:
    if len(rows) != 4 or any(len(row) != 4 for row in rows):
        raise ValueError("matrix must be 4x4")
    values = tuple(tuple(float(value) for value in row) for row in rows)
    if any(not math.isfinite(value) for row in values for value in row):
        raise ValueError("matrix values must be finite")
    return (
        (values[0][0], values[0][1], values[0][2], values[0][3]),
        (values[1][0], values[1][1], values[1][2], values[1][3]),
        (values[2][0], values[2][1], values[2][2], values[2][3]),
        (values[3][0], values[3][1], values[3][2], values[3][3]),
    )


def _rows4(matrix: Matrix4) -> list[list[float]]:
    return [list(row) for row in matrix]


def _matmul4(first: Matrix4, second: Matrix4) -> Matrix4:
    rows: list[list[float]] = []
    for row in first:
        rows.append(
            [sum(row[index] * second[index][column] for index in range(4)) for column in range(4)]
        )
    return _matrix4_from_rows(rows)


def _transpose4(matrix: Matrix4) -> Matrix4:
    return _matrix4_from_rows([[matrix[row][column] for row in range(4)] for column in range(4)])


def _symmetrize4(matrix: Matrix4) -> Matrix4:
    rows = _rows4(matrix)
    for row in range(4):
        for column in range(row + 1, 4):
            value = (rows[row][column] + rows[column][row]) / 2.0
            rows[row][column] = value
            rows[column][row] = value
    return _matrix4_from_rows(rows)


def _validate_sigma(sigma: float, name: str) -> float:
    value = require_finite(sigma, name)
    if value <= 0.0:
        raise ValueError(f"{name} must be positive")
    return value


def _inverse2(matrix: Matrix2) -> Matrix2:
    nn, ne = matrix[0]
    en, ee = matrix[1]
    determinant = nn * ee - ne * en
    scale = max(1.0, abs(nn), abs(ne), abs(en), abs(ee))
    if not math.isfinite(determinant) or determinant <= 1e-15 * scale * scale:
        raise FilterError("matrix-singular", "innovation covariance is singular")
    return (
        (ee / determinant, -ne / determinant),
        (-en / determinant, nn / determinant),
    )


@dataclass(frozen=True)
class FilterConfig:
    """Process and initialization noise parameters."""

    accel_noise_sigma_mps2: float = 0.75
    initial_position_sigma_m: float = 2.0
    initial_velocity_sigma_mps: float = 1.5
    max_dt_s: float = 2.0

    def __post_init__(self) -> None:
        accel = _validate_sigma(self.accel_noise_sigma_mps2, "accel_noise_sigma_mps2")
        position = _validate_sigma(self.initial_position_sigma_m, "initial_position_sigma_m")
        velocity = _validate_sigma(self.initial_velocity_sigma_mps, "initial_velocity_sigma_mps")
        max_dt = _validate_sigma(self.max_dt_s, "max_dt_s")
        object.__setattr__(self, "accel_noise_sigma_mps2", accel)
        object.__setattr__(self, "initial_position_sigma_m", position)
        object.__setattr__(self, "initial_velocity_sigma_mps", velocity)
        object.__setattr__(self, "max_dt_s", max_dt)


@dataclass(frozen=True)
class Innovation:
    """A measurement innovation and its two-dimensional covariance."""

    kind: str
    residual: Vector2
    covariance: Matrix2
    mahalanobis_sq: float

    def __post_init__(self) -> None:
        if not self.kind.strip():
            raise ValueError("kind must not be empty")
        value = require_finite(self.mahalanobis_sq, "mahalanobis_sq")
        if value < 0.0:
            raise ValueError("mahalanobis_sq must be non-negative")
        object.__setattr__(self, "mahalanobis_sq", value)


@dataclass(frozen=True)
class FilterState:
    """Immutable filter snapshot in north/east position and velocity."""

    timestamp_s: float
    position: Vector2
    velocity: Vector2
    covariance: Matrix4

    def __post_init__(self) -> None:
        timestamp = require_finite(self.timestamp_s, "timestamp_s")
        object.__setattr__(self, "timestamp_s", timestamp)
        if len(self.covariance) != 4 or any(len(row) != 4 for row in self.covariance):
            raise ValueError("covariance must be 4x4")
        if any(not math.isfinite(value) for row in self.covariance for value in row):
            raise ValueError("covariance values must be finite")
        if any(self.covariance[row][row] < 0.0 for row in range(4)):
            raise ValueError("covariance diagonal must be non-negative")

    @property
    def position_std_m(self) -> float:
        return max(
            math.sqrt(self.covariance[0][0]),
            math.sqrt(self.covariance[1][1]),
        )

    @property
    def velocity_std_mps(self) -> float:
        return max(
            math.sqrt(self.covariance[2][2]),
            math.sqrt(self.covariance[3][3]),
        )


class NavigationFilter:
    """Pure 4-state Kalman filter with Joseph-form measurement updates."""

    def __init__(self, config: FilterConfig | None = None) -> None:
        self._config = config if config is not None else FilterConfig()
        self._x: list[float] | None = None
        self._covariance: Matrix4 | None = None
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
            position=Vector2(self._x[0], self._x[1]),
            velocity=Vector2(self._x[2], self._x[3]),
            covariance=self._covariance,
        )

    def reset(self) -> None:
        self._x = None
        self._covariance = None
        self._timestamp_s = None

    def initialize(
        self,
        position: Vector2,
        timestamp_s: float,
        velocity: Vector2 | None = None,
    ) -> FilterState:
        """Initialize the filter from a trusted absolute position sample."""

        now = require_finite(timestamp_s, "timestamp_s")
        velocity = velocity if velocity is not None else Vector2(0.0, 0.0)
        position_sigma = self._config.initial_position_sigma_m
        velocity_sigma = self._config.initial_velocity_sigma_mps
        self._x = [position.north, position.east, velocity.north, velocity.east]
        self._timestamp_s = now
        self._covariance = _matrix4_from_rows(
            [
                [position_sigma**2, 0.0, 0.0, 0.0],
                [0.0, position_sigma**2, 0.0, 0.0],
                [0.0, 0.0, velocity_sigma**2, 0.0],
                [0.0, 0.0, 0.0, velocity_sigma**2],
            ]
        )
        return self._snapshot()

    def predict(self, timestamp_s: float) -> FilterState:
        """Propagate the state to ``timestamp_s`` with constant-velocity process noise."""

        if self._x is None or self._covariance is None or self._timestamp_s is None:
            raise FilterError("not-initialized", "filter has no initial position")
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

        transition = _matrix4_from_rows(
            [
                [1.0, 0.0, dt, 0.0],
                [0.0, 1.0, 0.0, dt],
                [0.0, 0.0, 1.0, 0.0],
                [0.0, 0.0, 0.0, 1.0],
            ]
        )
        q = self._config.accel_noise_sigma_mps2**2
        process = _matrix4_from_rows(
            [
                [q * dt**3 / 3.0, 0.0, q * dt**2 / 2.0, 0.0],
                [0.0, q * dt**3 / 3.0, 0.0, q * dt**2 / 2.0],
                [q * dt**2 / 2.0, 0.0, q * dt, 0.0],
                [0.0, q * dt**2 / 2.0, 0.0, q * dt],
            ]
        )
        propagated = _matmul4(
            _matmul4(transition, self._covariance),
            _transpose4(transition),
        )
        rows = _rows4(propagated)
        for row in range(4):
            for column in range(4):
                rows[row][column] += process[row][column]
        self._covariance = _symmetrize4(_matrix4_from_rows(rows))
        self._x[0] += self._x[2] * dt
        self._x[1] += self._x[3] * dt
        self._timestamp_s = now
        return self._snapshot()

    def position_innovation(self, position: Vector2, sigma_m: float) -> Innovation:
        return self._innovation((0, 1), position, _validate_sigma(sigma_m, "sigma_m"), "position")

    def velocity_innovation(self, velocity: Vector2, sigma_mps: float) -> Innovation:
        return self._innovation(
            (2, 3),
            velocity,
            _validate_sigma(sigma_mps, "sigma_mps"),
            "velocity",
        )

    def update_position(self, position: Vector2, sigma_m: float) -> FilterState:
        return self._update((0, 1), position, _validate_sigma(sigma_m, "sigma_m"))

    def update_velocity(self, velocity: Vector2, sigma_mps: float) -> FilterState:
        return self._update((2, 3), velocity, _validate_sigma(sigma_mps, "sigma_mps"))

    def _innovation(
        self,
        indices: tuple[int, int],
        measurement: Vector2,
        sigma: float,
        kind: str,
    ) -> Innovation:
        if self._x is None or self._covariance is None:
            raise FilterError("not-initialized", "filter has no initial position")
        first, second = indices
        residual = Vector2(
            measurement.north - self._x[first],
            measurement.east - self._x[second],
        )
        covariance: Matrix2 = (
            (
                self._covariance[first][first] + sigma**2,
                self._covariance[first][second],
            ),
            (
                self._covariance[second][first],
                self._covariance[second][second] + sigma**2,
            ),
        )
        inverse = _inverse2(covariance)
        mahalanobis = residual.north * (
            inverse[0][0] * residual.north + inverse[0][1] * residual.east
        ) + residual.east * (inverse[1][0] * residual.north + inverse[1][1] * residual.east)
        if not math.isfinite(mahalanobis) or mahalanobis < -1e-9:
            raise FilterError("matrix-singular", "innovation distance is not finite")
        return Innovation(
            kind=kind,
            residual=residual,
            covariance=covariance,
            mahalanobis_sq=max(0.0, mahalanobis),
        )

    def _update(
        self,
        indices: tuple[int, int],
        measurement: Vector2,
        sigma: float,
    ) -> FilterState:
        if self._x is None or self._covariance is None:
            raise FilterError("not-initialized", "filter has no initial position")
        innovation = self._innovation(indices, measurement, sigma, "state")
        first, second = indices
        inverse = _inverse2(innovation.covariance)
        covariance = _rows4(self._covariance)
        gain: list[list[float]] = []
        for row in range(4):
            ph_t_north = covariance[row][first]
            ph_t_east = covariance[row][second]
            gain.append(
                [
                    ph_t_north * inverse[0][0] + ph_t_east * inverse[1][0],
                    ph_t_north * inverse[0][1] + ph_t_east * inverse[1][1],
                ]
            )
        residual = innovation.residual
        for row in range(4):
            self._x[row] += gain[row][0] * residual.north + gain[row][1] * residual.east

        identity_minus_gain = _rows4(_identity4())
        for row in range(4):
            identity_minus_gain[row][first] -= gain[row][0]
            identity_minus_gain[row][second] -= gain[row][1]
        transient = _matmul4(
            _matrix4_from_rows(identity_minus_gain),
            self._covariance,
        )
        joseph = _matmul4(transient, _transpose4(_matrix4_from_rows(identity_minus_gain)))
        joseph_rows = _rows4(joseph)
        for row in range(4):
            for column in range(4):
                measurement_noise = sigma**2 * (
                    gain[row][0] * gain[column][0] + gain[row][1] * gain[column][1]
                )
                joseph_rows[row][column] += measurement_noise
        self._covariance = _symmetrize4(_matrix4_from_rows(joseph_rows))
        if not all(math.isfinite(value) for value in self._x):
            raise FilterError("matrix-singular", "filter state is not finite")
        return self._snapshot()

    def _snapshot(self) -> FilterState:
        if self._x is None or self._covariance is None or self._timestamp_s is None:
            raise FilterError("not-initialized", "filter has no initial position")
        return FilterState(
            timestamp_s=self._timestamp_s,
            position=Vector2(self._x[0], self._x[1]),
            velocity=Vector2(self._x[2], self._x[3]),
            covariance=self._covariance,
        )
