from __future__ import annotations

import math
from types import SimpleNamespace

import pytest
from acoustic_bearing.adapters import default_microphone_array
from acoustic_bearing.core.geometry import (
    BearingError,
    BearingSolution,
    BearingSolverConfig,
    MicrophoneSpec,
    _ObservationRow,
    _solve_direction,
    angular_difference_deg,
    predict_tdoa_s,
    solve_bearing,
    validate_microphone_array,
)
from acoustic_bearing.core.measurement import TdoaObservation


def _obs(node_id: str, tdoa_s: float, *, uncertainty_s: float = 40.0e-6) -> TdoaObservation:
    return TdoaObservation(
        node_id=node_id,
        reference_id="MIC0",
        timestamp_s=0.0,
        tdoa_s=tdoa_s,
        uncertainty_s=uncertainty_s,
    )


def _bearing_obs(
    bearing_deg: float,
    *,
    microphones: tuple[MicrophoneSpec, ...] | None = None,
    reference_id: str = "MIC0",
    speed: float = 343.0,
    uncertainty_s: float = 40.0e-6,
    timestamp_s: float = 0.0,
) -> list[TdoaObservation]:
    mics = microphones if microphones is not None else default_microphone_array()
    by_id = {mic.node_id: mic for mic in mics}
    reference = by_id[reference_id]
    angle = math.radians(bearing_deg)
    unit_east = math.sin(angle)
    unit_north = math.cos(angle)
    result: list[TdoaObservation] = []
    for mic in mics:
        if mic.node_id == reference_id:
            continue
        tdoa = predict_tdoa_s(reference, mic, unit_east, unit_north, speed)
        result.append(
            TdoaObservation(
                node_id=mic.node_id,
                reference_id=reference_id,
                timestamp_s=timestamp_s,
                tdoa_s=tdoa,
                uncertainty_s=uncertainty_s,
            )
        )
    return result


def test_microphone_spec_normalizes_valid_values() -> None:
    mic = MicrophoneSpec(" MIC1 ", 1, 2.5)
    assert mic.node_id == "MIC1"
    assert mic.east_m == 1.0
    assert mic.north_m == 2.5


@pytest.mark.parametrize(
    ("kwargs", "message"),
    [
        ({"node_id": ""}, "node_id"),
        ({"node_id": "   "}, "node_id"),
        ({"node_id": 3}, "node_id"),
        ({"east_m": math.nan}, "east_m"),
        ({"east_m": math.inf}, "east_m"),
        ({"north_m": -math.inf}, "north_m"),
        ({"north_m": True}, "north_m"),
        ({"east_m": "1"}, "east_m"),
    ],
)
def test_microphone_spec_rejects_invalid_fields(kwargs: dict[str, object], message: str) -> None:
    values: dict[str, object] = {
        "node_id": "MIC1",
        "east_m": 0.0,
        "north_m": 0.0,
        **kwargs,
    }
    with pytest.raises(ValueError, match=message):
        MicrophoneSpec(**values)  # type: ignore[arg-type]


def test_validate_microphone_array_accepts_square_array() -> None:
    array = default_microphone_array()
    assert validate_microphone_array(array, "MIC0") == array


def test_validate_microphone_array_rejects_too_few_microphones() -> None:
    with pytest.raises(ValueError, match="at least three"):
        validate_microphone_array(default_microphone_array()[:2], "MIC0")


def test_validate_microphone_array_rejects_bad_reference_id() -> None:
    with pytest.raises(ValueError, match="reference_id"):
        validate_microphone_array(default_microphone_array(), "  ")
    with pytest.raises(ValueError, match="reference_id"):
        validate_microphone_array(default_microphone_array(), 5)  # type: ignore[arg-type]


def test_validate_microphone_array_rejects_bad_elements_and_duplicates() -> None:
    mics = default_microphone_array()
    with pytest.raises(ValueError, match="MicrophoneSpec"):
        validate_microphone_array([mics[0], "bad", mics[2]], "MIC0")  # type: ignore[list-item]
    duplicate = (mics[0], MicrophoneSpec("MIC0", 3.0, 0.0), mics[2])
    with pytest.raises(ValueError, match="duplicate"):
        validate_microphone_array(duplicate, "MIC0")


def test_validate_microphone_array_rejects_missing_reference() -> None:
    with pytest.raises(ValueError, match="reference microphone not found"):
        validate_microphone_array(default_microphone_array(), "MIC9")


def test_validate_microphone_array_rejects_collinear_aperture() -> None:
    collinear = (
        MicrophoneSpec("MIC0", 0.0, 0.0),
        MicrophoneSpec("MIC1", 1.0, 1.0),
        MicrophoneSpec("MIC2", 2.0, 2.0),
    )
    with pytest.raises(ValueError, match="degenerate"):
        validate_microphone_array(collinear, "MIC0")


def test_predict_tdoa_sign_and_validation() -> None:
    ref = MicrophoneSpec("MIC0", 0.0, 0.0)
    east = MicrophoneSpec("MIC1", 0.5, 0.0)
    north = MicrophoneSpec("MIC2", 0.0, 0.5)
    assert predict_tdoa_s(ref, east, 1.0, 0.0, 343.0) == pytest.approx(-0.5 / 343.0)
    assert predict_tdoa_s(ref, north, 0.0, 1.0, 343.0) == pytest.approx(-0.5 / 343.0)
    assert predict_tdoa_s(ref, east, -1.0, 0.0, 343.0) == pytest.approx(0.5 / 343.0)
    with pytest.raises(ValueError, match="speed"):
        predict_tdoa_s(ref, east, 1.0, 0.0, 0.0)
    with pytest.raises(ValueError, match="unit_east"):
        predict_tdoa_s(ref, east, math.nan, 0.0, 343.0)


@pytest.mark.parametrize(
    ("first", "second", "expected"),
    [
        (0.0, 0.0, 0.0),
        (10.0, 350.0, 20.0),
        (350.0, 10.0, 20.0),
        (0.0, 180.0, 180.0),
        (359.0, 1.0, 2.0),
        (720.5, 0.5, 0.0),
    ],
)
def test_angular_difference_wraps(first: float, second: float, expected: float) -> None:
    assert angular_difference_deg(first, second) == pytest.approx(expected)


def test_angular_difference_rejects_invalid_values() -> None:
    with pytest.raises(ValueError, match="first_deg"):
        angular_difference_deg(math.inf, 0.0)


def test_bearing_solver_config_validates_and_normalizes() -> None:
    config = BearingSolverConfig(
        speed_of_sound_m_per_s=340,
        max_tdoa_residual_s=0.001,
        huber_delta=1.5,
        min_inliers=3,
        min_information_eigenvalue=1e-6,
        max_iterations=3,
    )
    assert config.speed_of_sound_m_per_s == 340.0
    assert config.max_tdoa_residual_s == 0.001
    assert config.huber_delta == 1.5
    assert config.min_inliers == 3
    assert config.min_information_eigenvalue == 1e-6
    assert config.max_iterations == 3


@pytest.mark.parametrize(
    ("kwargs", "message"),
    [
        ({"speed_of_sound_m_per_s": 0.0}, "speed"),
        ({"speed_of_sound_m_per_s": math.inf}, "speed"),
        ({"max_tdoa_residual_s": 0.0}, "max_tdoa_residual_s"),
        ({"max_tdoa_residual_s": math.nan}, "max_tdoa_residual_s"),
        ({"huber_delta": 0.0}, "huber_delta"),
        ({"huber_delta": math.inf}, "huber_delta"),
        ({"min_inliers": 1}, "min_inliers"),
        ({"min_inliers": True}, "min_inliers"),
        ({"min_inliers": 2.0}, "min_inliers"),
        ({"min_information_eigenvalue": 0.0}, "min_information_eigenvalue"),
        ({"min_information_eigenvalue": math.nan}, "min_information_eigenvalue"),
        ({"max_iterations": 0}, "max_iterations"),
        ({"max_iterations": False}, "max_iterations"),
        ({"max_iterations": 2.0}, "max_iterations"),
    ],
)
def test_bearing_solver_config_rejects_invalid_values(
    kwargs: dict[str, object], message: str
) -> None:
    with pytest.raises(ValueError, match=message):
        BearingSolverConfig(**kwargs)  # type: ignore[arg-type]


def test_bearing_solution_validates_normalizes_and_accepts_valid() -> None:
    solution = BearingSolution(
        bearing_deg=45,
        bearing_std_deg=1.5,
        residual_rms_s=0.0,
        inlier_count=3,
        total_count=3,
        unit_east=math.sqrt(0.5),
        unit_north=math.sqrt(0.5),
    )
    assert solution.bearing_deg == 45.0
    assert solution.bearing_std_deg == 1.5
    assert solution.residual_rms_s == 0.0
    for kwargs, message in (
        ({"bearing_deg": 360.0}, "bearing_deg"),
        ({"bearing_deg": -1.0}, "bearing_deg"),
        ({"bearing_deg": math.nan}, "bearing_deg"),
        ({"bearing_std_deg": -0.1}, "bearing_std_deg"),
        ({"residual_rms_s": -0.1}, "residual_rms_s"),
        ({"unit_east": 0.0, "unit_north": 0.0}, "unit"),
        ({"inlier_count": True}, "inlier_count"),
        ({"total_count": True}, "total_count"),
        ({"inlier_count": 4}, "inlier_count"),
        ({"inlier_count": -1}, "inlier"),
        ({"total_count": 0}, "invalid"),
    ):
        values: dict[str, object] = {
            "bearing_deg": 45.0,
            "bearing_std_deg": 1.0,
            "residual_rms_s": 0.0,
            "inlier_count": 3,
            "total_count": 3,
            "unit_east": math.sqrt(0.5),
            "unit_north": math.sqrt(0.5),
            **kwargs,
        }
        with pytest.raises(ValueError, match=message):
            BearingSolution(**values)  # type: ignore[arg-type]


@pytest.mark.parametrize("bearing_deg", [0.0, 35.25, 90.0, 180.0, 270.0, 359.5])
def test_solve_bearing_exact_far_field_observations(bearing_deg: float) -> None:
    solution = solve_bearing(_bearing_obs(bearing_deg), default_microphone_array(), "MIC0")
    assert solution.bearing_deg == pytest.approx(bearing_deg, abs=1.0e-6)
    assert solution.bearing_std_deg == pytest.approx(1.4, abs=0.5)
    assert solution.residual_rms_s == pytest.approx(0.0, abs=1.0e-12)
    assert solution.inlier_count == 3
    assert solution.total_count == 3
    assert solution.unit_east**2 + solution.unit_north**2 == pytest.approx(1.0)


def test_solve_bearing_rejects_degenerate_array() -> None:
    collinear = (
        MicrophoneSpec("MIC0", 0.0, 0.0),
        MicrophoneSpec("MIC1", 1.0, 0.0),
        MicrophoneSpec("MIC2", 2.0, 0.0),
    )
    with pytest.raises(ValueError, match="degenerate"):
        solve_bearing(_bearing_obs(10.0, microphones=collinear), collinear, "MIC0")


def test_solve_bearing_insufficient_observations() -> None:
    with pytest.raises(BearingError) as exc_info:
        solve_bearing([], default_microphone_array(), "MIC0")
    assert exc_info.value.reason == "insufficient-observations"


def test_solve_bearing_robustly_rejects_single_large_channel_outlier() -> None:
    observations = _bearing_obs(35.0)
    corrupted = list(observations)
    corrupted[1] = _obs("MIC2", observations[1].tdoa_s + 0.003)
    solution = solve_bearing(corrupted, default_microphone_array(), "MIC0")
    assert solution.bearing_deg == pytest.approx(35.0, abs=0.01)
    assert solution.inlier_count == 2
    assert solution.total_count == 3
    assert solution.residual_rms_s == pytest.approx(0.0, abs=1.0e-12)


def test_solve_bearing_std_scales_with_inverse_direction_norm() -> None:
    # Exact observations solve to the unit direction (|v| = 1), but scaling every
    # TDOA by 0.98 keeps the Huber weights at one and solves to |v| = 0.98. The
    # delta-method bearing variance carries a 1/|v|^2 factor, so the reported std
    # must grow by 1/0.98 rather than stay identical to the |v| = 1 case.
    scale = 0.98
    reference = solve_bearing(_bearing_obs(35.0), default_microphone_array(), "MIC0")
    scaled_observations = [
        TdoaObservation(
            observation.node_id,
            observation.reference_id,
            observation.timestamp_s,
            scale * observation.tdoa_s,
            observation.uncertainty_s,
        )
        for observation in _bearing_obs(35.0)
    ]
    scaled = solve_bearing(scaled_observations, default_microphone_array(), "MIC0")
    assert scaled.bearing_deg == pytest.approx(reference.bearing_deg, abs=1.0e-6)
    assert scaled.bearing_std_deg == pytest.approx(reference.bearing_std_deg / scale, rel=1.0e-6)


def test_solve_bearing_supports_custom_configuration() -> None:
    config = BearingSolverConfig(
        speed_of_sound_m_per_s=343.0,
        max_tdoa_residual_s=0.001,
        huber_delta=1.0,
        min_inliers=2,
        max_iterations=1,
    )
    solution = solve_bearing(_bearing_obs(123.0)[:2], default_microphone_array(), "MIC0", config)
    assert solution.bearing_deg == pytest.approx(123.0, abs=0.01)
    assert solution.inlier_count == 2


@pytest.mark.parametrize(
    ("mutate", "message"),
    [
        (lambda obs: SimpleNamespace(**{**vars(obs), "node_id": "NOPE"}), "invalid-observation"),
        (lambda obs: SimpleNamespace(**{**vars(obs), "node_id": "MIC0"}), "invalid-observation"),
        (lambda obs: SimpleNamespace(**{**vars(obs), "node_id": 7}), "invalid-observation"),
        (
            lambda obs: SimpleNamespace(**{**vars(obs), "reference_id": "MIC9"}),
            "invalid-observation",
        ),
        (lambda obs: SimpleNamespace(**{**vars(obs), "tdoa_s": "0.0"}), "invalid-observation"),
        (lambda obs: SimpleNamespace(**{**vars(obs), "tdoa_s": True}), "invalid-observation"),
        (
            lambda obs: SimpleNamespace(**{**vars(obs), "uncertainty_s": "bad"}),
            "invalid-observation",
        ),
        (
            lambda obs: SimpleNamespace(**{**vars(obs), "uncertainty_s": True}),
            "invalid-observation",
        ),
        (lambda obs: SimpleNamespace(**{**vars(obs), "uncertainty_s": 0.0}), "invalid-observation"),
        (lambda obs: SimpleNamespace(**{**vars(obs), "tdoa_s": math.inf}), "invalid-observation"),
        (lambda obs: object(), "invalid-observation"),
    ],
)
def test_solve_bearing_rejects_invalid_observations(mutate: object, message: str) -> None:
    base = _obs("MIC1", 0.0)
    malformed = mutate(base) if callable(mutate) else mutate
    with pytest.raises(BearingError) as exc_info:
        solve_bearing([malformed, _obs("MIC3", 0.0)], default_microphone_array(), "MIC0")
    assert exc_info.value.reason == "invalid-observation"
    assert message == "invalid-observation"


def test_solve_bearing_rejects_duplicate_nodes() -> None:
    observation = _obs("MIC1", 0.0)
    with pytest.raises(BearingError, match="duplicate") as exc_info:
        solve_bearing([observation, observation], default_microphone_array(), "MIC0")
    assert exc_info.value.reason == "invalid-observation"


def test_solve_bearing_degenerate_geometry_for_collinear_active_channels() -> None:
    array = (
        MicrophoneSpec("MIC0", 0.0, 0.0),
        MicrophoneSpec("MIC1", 1.0, 0.0),
        MicrophoneSpec("MIC2", 2.0, 0.0),
        MicrophoneSpec("MIC3", 0.0, 1.0),
    )
    with pytest.raises(BearingError) as exc_info:
        solve_bearing([_obs("MIC1", 0.001), _obs("MIC2", 0.002)], array, "MIC0")
    assert exc_info.value.reason == "degenerate-geometry"


def test_solve_bearing_degenerate_solution_for_inconsistent_large_tdoa() -> None:
    with pytest.raises(BearingError) as exc_info:
        solve_bearing([_obs("MIC1", 0.01), _obs("MIC3", 0.01)], default_microphone_array(), "MIC0")
    assert exc_info.value.reason == "degenerate-solution"


def test_solve_bearing_insufficient_inliers() -> None:
    observations = _bearing_obs(35.0)
    corrupted = [observations[0], observations[1], _obs("MIC3", observations[2].tdoa_s + 0.002)]
    config = BearingSolverConfig(min_inliers=3, max_tdoa_residual_s=0.0001)
    with pytest.raises(BearingError) as exc_info:
        solve_bearing(corrupted, default_microphone_array(), "MIC0", config)
    assert exc_info.value.reason == "insufficient-inliers"


def test_solve_bearing_threshold_eigenvalue_can_force_degenerate_geometry() -> None:
    config = BearingSolverConfig(min_information_eigenvalue=1.0e12)
    with pytest.raises(BearingError) as exc_info:
        solve_bearing(_bearing_obs(20.0), default_microphone_array(), "MIC0", config)
    assert exc_info.value.reason == "degenerate-geometry"


def test_solve_direction_detects_numeric_errors() -> None:
    row = _ObservationRow(0.0, 1.0e-308, 1.0, 0.0)
    with pytest.raises(BearingError) as exc_info:
        _solve_direction([row], [1.0], 1.0e-8)
    assert exc_info.value.reason == "numeric-error"
    zero_sigma = _ObservationRow(0.0, 0.0, 1.0, 0.0)
    with pytest.raises(BearingError) as exc_info:
        _solve_direction([zero_sigma], [1.0], 1.0e-8)
    assert exc_info.value.reason == "numeric-error"
    huge = _ObservationRow(1.0e308, 1.0, 1.0e308, 0.0)
    with pytest.raises(BearingError) as exc_info:
        _solve_direction([huge], [1.0], 1.0e-8)
    assert exc_info.value.reason == "numeric-error"
