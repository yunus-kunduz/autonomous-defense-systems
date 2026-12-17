"""Cross-check GNU Octave/MATLAB-compatible P6 reference numbers against Python."""

from __future__ import annotations

import json
import math
from pathlib import Path

import numpy as np
import pytest
from numpy.typing import NDArray

from gnc_fms import (
    DAAConfig,
    DAAManager,
    EnergyConfig,
    EnergyManager,
    EnvelopeProtector,
    LandingConfig,
    LandingManager,
    LandingSiteStatus,
    NavSolution,
    SituationalPicture,
    TrafficIntruder,
    leg_errors,
)

PROJECT_ROOT = Path(__file__).resolve().parents[2]
OCTAVE_JSON = PROJECT_ROOT / "12-results-and-evidence" / "p6" / "p6_octave_results.json"


def _vec(values: tuple[float, float, float]) -> NDArray[np.float64]:
    return np.array(values, dtype=np.float64)


def _nav(
    position: tuple[float, float, float],
    velocity: tuple[float, float, float] = (0.0, 0.0, 0.0),
) -> NavSolution:
    return NavSolution(
        position_ned_m=_vec(position),
        velocity_ned_mps=_vec(velocity),
        heading_rad=0.0,
        mode="TRUTH",
        position_uncertainty_m=0.1,
        confidence=0.99,
        valid=True,
    )


def test_octave_matlab_reference_matches_python_models() -> None:
    assert OCTAVE_JSON.exists(), "Run 06-guidance-navigation-control/matlab/run_p6_octave.m"
    reference = json.loads(OCTAVE_JSON.read_text(encoding="utf-8"))

    along, cross = leg_errors(
        _vec((120.0, 100.0, 0.0)),
        _vec((0.0, 0.0, 0.0)),
        _vec((300.0, 400.0, 0.0)),
    )
    assert reference["leg_length_m"] == pytest.approx(500.0, rel=1e-12)
    assert reference["along_track_m"] == pytest.approx(along, rel=1e-12)
    assert reference["cross_track_m"] == pytest.approx(cross, rel=1e-12)

    correction = math.atan2(0.02 * 20.0, 20.0)
    assert reference["guidance_correction_rad"] == pytest.approx(correction, rel=1e-12)
    assert reference["guidance_course_rad"] == pytest.approx(-correction, rel=1e-12)
    assert reference["guidance_heading_error_rad"] == pytest.approx(-correction, rel=1e-12)

    envelope = EnvelopeProtector().limit(_nav((0.0, 0.0, -60.0)), 200.0, 45.0, 4.0 * math.pi)
    assert reference["envelope_limited_altitude_m"] == pytest.approx(
        envelope.limited_altitude_m, rel=1e-12
    )
    assert reference["envelope_limited_speed_mps"] == pytest.approx(
        envelope.limited_speed_mps, rel=1e-12
    )
    assert reference["envelope_limited_heading_rad"] == pytest.approx(
        envelope.limited_heading_rad, abs=1e-12
    )
    assert bool(reference["envelope_altitude_limited_flag"]) is True
    assert bool(reference["envelope_speed_limited_flag"]) is True

    energy = EnergyManager(EnergyConfig()).update(
        250.0,
        _vec((0.0, 0.0, -60.0)),
        _vec((0.0, 0.0, -60.0)),
        np.zeros(3, dtype=np.float64),
        60.0,
    )
    assert reference["energy_reserve_wh"] == pytest.approx(240.0, rel=1e-12)
    assert reference["energy_usable_wh"] == pytest.approx(10.0, rel=1e-12)
    assert reference["energy_density_factor"] == pytest.approx(energy.density_factor, rel=1e-12)
    assert reference["energy_range_m"] == pytest.approx(energy.range_m, rel=1e-12)
    assert reference["energy_margin_m"] == pytest.approx(energy.range_m, abs=1e-9)
    assert bool(reference["energy_rtb_flag"]) is True
    assert bool(reference["energy_reserve_low_flag"]) is False

    ownship = _nav((0.0, 0.0, -60.0), (20.0, 0.0, 0.0))
    intruder = TrafficIntruder(
        track_id="OCTAVE-T1",
        position_ned_m=_vec((100.0, 0.0, -60.0)),
        velocity_ned_mps=_vec((-20.0, 0.0, 0.0)),
    )
    daa = DAAManager(DAAConfig()).update(SituationalPicture(ownship=ownship, intruders=(intruder,)))
    assert reference["daa_t_cpa_s"] == pytest.approx(daa.cpa_time_s, rel=1e-12)
    assert reference["daa_cpa_horizontal_m"] == pytest.approx(0.0, abs=1e-12)
    assert reference["daa_cpa_vertical_m"] == pytest.approx(0.0, abs=1e-12)
    assert reference["daa_separation_m"] == pytest.approx(daa.min_separation_m, abs=1e-12)
    assert bool(reference["daa_warning_flag"]) is True
    assert reference["daa_recommended_heading_rad"] == pytest.approx(
        daa.recommended_heading_rad, rel=1e-12
    )
    assert reference["daa_recommended_altitude_m"] == pytest.approx(
        daa.recommended_altitude_m, rel=1e-12
    )
    resolution_reference = np.asarray(reference["daa_resolution_ned_m"], dtype=np.float64)
    np.testing.assert_allclose(daa.resolution_vector_ned, resolution_reference, rtol=1e-12)

    site = LandingSiteStatus(
        site_id="OCTAVE-PAD",
        friendly=True,
        rtk_ok=True,
        marker_ok=True,
        occupancy_clear=True,
        obstacle_clear=True,
        wind_ok=True,
        gust_ok=True,
        operator_confirmed=True,
        confidence=0.95,
    )
    landing = LandingManager(LandingConfig()).update(
        _nav((10.0, 33.0, -20.0)),
        site,
        time_s=1.0,
        wind_speed_mps=2.0,
        gust_mps=1.0,
    )
    assert reference["landing_along_track_m"] == pytest.approx(-50.0, rel=1e-12)
    assert reference["landing_lateral_m"] == pytest.approx(landing.lateral_deviation_m, rel=1e-12)
    assert reference["landing_desired_altitude_m"] == pytest.approx(
        landing.desired_altitude_m, rel=1e-12
    )
    assert reference["landing_glide_deviation_m"] == pytest.approx(
        landing.glide_slope_deviation_m, rel=1e-12
    )

    protector = EnvelopeProtector()
    ok, flags = protector.transition_corridor(60.0, 20.0, 0.8)
    low_ok, low_flags = protector.transition_corridor(60.0, 8.0, 0.8)
    high_ok, high_flags = protector.transition_corridor(60.0, 35.0, 0.8)
    assert ok is True and flags == ()
    assert low_ok is False and "TRANSITION_AIRSPEED_LOW" in low_flags
    assert high_ok is False and "TRANSITION_AIRSPEED_HIGH" in high_flags
    assert bool(reference["transition_corridor_ok"]) is True
    assert bool(reference["transition_corridor_low_flag"]) is True
    assert bool(reference["transition_corridor_high_flag"]) is True
