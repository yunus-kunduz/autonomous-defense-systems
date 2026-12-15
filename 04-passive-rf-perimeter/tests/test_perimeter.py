from __future__ import annotations

import math

import pytest
from rf_perimeter.core import (
    AlertLevel,
    Covariance2D,
    PerimeterConfig,
    Point2D,
    TrackSnapshot,
    TrackState,
    evaluate_perimeter,
    higher_alert,
)


def _track(
    *,
    position: Point2D = Point2D(0.0, 0.0),
    state: TrackState = TrackState.CONFIRMED,
    misses: int = 0,
    sigma_m: float = 0.1,
    confirmed_once: bool = True,
) -> TrackSnapshot:
    variance = sigma_m * sigma_m
    return TrackSnapshot(
        track_id="T0001",
        state=state,
        position=position,
        velocity_north_mps=0.0,
        velocity_east_mps=0.0,
        covariance=Covariance2D(variance, 0.0, variance),
        hits=3,
        misses=misses,
        confirmed_once=confirmed_once,
        first_seen_s=0.0,
        last_update_s=1.0,
        sensor_ids=("A", "B"),
        last_rms_residual_rad=0.0,
    )


def test_perimeter_config_validation() -> None:
    config = PerimeterConfig()
    assert config.alert_radius_m < config.warning_radius_m
    with pytest.raises(ValueError):
        PerimeterConfig(alert_radius_m=0.0)
    with pytest.raises(ValueError):
        PerimeterConfig(warning_radius_m=0.0)
    with pytest.raises(ValueError):
        PerimeterConfig(alert_radius_m=20.0, warning_radius_m=20.0)
    with pytest.raises(ValueError):
        PerimeterConfig(alert_radius_m=25.0, warning_radius_m=20.0)
    with pytest.raises(ValueError):
        PerimeterConfig(uncertainty_margin_sigmas=-0.1)
    with pytest.raises(ValueError):
        PerimeterConfig(max_position_sigma_m=0.0)
    with pytest.raises(ValueError):
        PerimeterConfig(clear_hysteresis_m=-0.1)
    with pytest.raises(ValueError):
        PerimeterConfig(alert_radius_m=math.inf)


def test_higher_alert_orders_levels() -> None:
    assert higher_alert(AlertLevel.UNKNOWN, AlertLevel.CLEAR) is AlertLevel.UNKNOWN
    assert higher_alert(AlertLevel.CLEAR, AlertLevel.WARNING) is AlertLevel.WARNING
    assert higher_alert(AlertLevel.ALERT, AlertLevel.WARNING) is AlertLevel.ALERT
    assert higher_alert(AlertLevel.WARNING, AlertLevel.ALERT) is AlertLevel.ALERT


def test_unknown_for_unconfirmed_stale_or_uncertain_track() -> None:
    assert evaluate_perimeter(_track(state=TrackState.TENTATIVE)).level is AlertLevel.UNKNOWN
    assert (
        evaluate_perimeter(_track(state=TrackState.CONFIRMED, confirmed_once=False)).reason
        == "track-not-confirmed"
    )
    coasting = evaluate_perimeter(_track(state=TrackState.COASTING, misses=1))
    assert coasting.level is AlertLevel.UNKNOWN
    assert coasting.reason == "track-coasting"
    assert evaluate_perimeter(_track(misses=1)).reason == "track-coasting"
    uncertain = evaluate_perimeter(_track(sigma_m=5.0))
    assert uncertain.level is AlertLevel.UNKNOWN
    assert uncertain.reason == "uncertainty-too-large"


def test_alert_warning_and_clear_use_uncertainty_margin() -> None:
    config = PerimeterConfig(
        alert_radius_m=10.0, warning_radius_m=20.0, uncertainty_margin_sigmas=2.0
    )
    inside_alert = evaluate_perimeter(_track(position=Point2D(8.0, 0.0), sigma_m=0.5), config)
    assert inside_alert.level is AlertLevel.ALERT
    assert inside_alert.reason == "inside-alert-zone"
    assert inside_alert.distance_m == pytest.approx(8.0)
    assert inside_alert.uncertainty_margin_m == pytest.approx(1.0)

    edge_of_alert = evaluate_perimeter(_track(position=Point2D(9.5, 0.0), sigma_m=0.5), config)
    assert edge_of_alert.level is AlertLevel.WARNING

    warning_ring = evaluate_perimeter(_track(position=Point2D(19.5, 0.0), sigma_m=0.5), config)
    assert warning_ring.level is AlertLevel.WARNING
    assert warning_ring.reason == "inside-warning-zone"

    clear = evaluate_perimeter(_track(position=Point2D(25.0, 0.0), sigma_m=0.2), config)
    assert clear.level is AlertLevel.CLEAR
    assert clear.reason == "outside-warning-zone"


def test_clear_hysteresis_holds_previous_level_without_delaying_escalation() -> None:
    config = PerimeterConfig(
        alert_radius_m=10.0,
        warning_radius_m=20.0,
        uncertainty_margin_sigmas=2.0,
        clear_hysteresis_m=1.5,
    )
    just_outside_alert = _track(position=Point2D(10.5, 0.0), sigma_m=0.1)
    assert evaluate_perimeter(just_outside_alert, config).level is AlertLevel.WARNING
    assert (
        evaluate_perimeter(
            just_outside_alert,
            config,
            previous_level=AlertLevel.ALERT,
        ).level
        is AlertLevel.ALERT
    )
    assert (
        evaluate_perimeter(
            _track(position=Point2D(12.0, 0.0), sigma_m=0.1),
            config,
            previous_level=AlertLevel.ALERT,
        ).level
        is AlertLevel.WARNING
    )

    just_outside_warning = _track(position=Point2D(21.0, 0.0), sigma_m=0.1)
    assert evaluate_perimeter(just_outside_warning, config).level is AlertLevel.CLEAR
    assert (
        evaluate_perimeter(
            just_outside_warning,
            config,
            previous_level=AlertLevel.WARNING,
        ).level
        is AlertLevel.WARNING
    )
    assert (
        evaluate_perimeter(
            just_outside_warning,
            config,
            previous_level=AlertLevel.ALERT,
        ).level
        is AlertLevel.WARNING
    )
    # Escalation from CLEAR to ALERT is immediate.
    assert evaluate_perimeter(_track(position=Point2D(5.0, 0.0)), config).level is AlertLevel.ALERT
