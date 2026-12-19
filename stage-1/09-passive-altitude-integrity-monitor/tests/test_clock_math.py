from __future__ import annotations

import math

import pytest
from altitude_integrity.core.clock_math import age_seconds, require_finite


def test_require_finite_converts_numbers() -> None:
    assert require_finite(2, "x") == 2.0
    assert require_finite(-0.5, "x") == -0.5


@pytest.mark.parametrize("value", [True, False, "1", None, [1]])
def test_require_finite_rejects_non_numbers(value: object) -> None:
    with pytest.raises(ValueError, match="finite number"):
        require_finite(value, "x")  # type: ignore[arg-type]


@pytest.mark.parametrize("value", [math.nan, math.inf, -math.inf])
def test_require_finite_rejects_non_finite(value: float) -> None:
    with pytest.raises(ValueError, match="finite"):
        require_finite(value, "x")


def test_age_seconds_returns_non_negative_age() -> None:
    assert age_seconds(5.0, 2.0) == 3.0
    assert age_seconds(2.0, 5.0) == 0.0
    assert age_seconds(2.0, 2.0) == 0.0


def test_age_seconds_validates_inputs() -> None:
    with pytest.raises(ValueError, match="now_s"):
        age_seconds(math.nan, 0.0)
    with pytest.raises(ValueError, match="then_s"):
        age_seconds(0.0, math.inf)
