from __future__ import annotations

from typing import cast

import pytest
from nav_integrity.core.geometry import Vector2, require_finite


def test_require_finite_accepts_ints_and_floats() -> None:
    assert require_finite(3, "value") == 3.0
    assert require_finite(1.25, "value") == 1.25


@pytest.mark.parametrize("value", [True, False, "1.0", None])
def test_require_finite_rejects_non_numeric_values(value: object) -> None:
    with pytest.raises(ValueError, match="must be a finite number"):
        require_finite(cast(float, value), "value")


@pytest.mark.parametrize("value", [float("nan"), float("inf"), float("-inf")])
def test_require_finite_rejects_non_finite_values(value: float) -> None:
    with pytest.raises(ValueError, match="value must be finite"):
        require_finite(value, "value")


def test_vector2_operations_are_planar_and_exact() -> None:
    first = Vector2(3.0, 4.0)
    second = Vector2(-1.0, 2.5)

    assert first + second == Vector2(2.0, 6.5)
    assert first - second == Vector2(4.0, 1.5)
    assert first * 2 == Vector2(6.0, 8.0)
    assert first.norm() == pytest.approx(5.0)
    assert first.distance_to(second) == pytest.approx(4.272001872658765)


def test_vector2_rejects_non_finite_components() -> None:
    with pytest.raises(ValueError, match="north must be finite"):
        Vector2(float("nan"), 0.0)
    with pytest.raises(ValueError, match="east must be finite"):
        Vector2(0.0, float("inf"))


def test_vector2_rejects_non_finite_scale() -> None:
    with pytest.raises(ValueError, match="scalar must be finite"):
        Vector2(1.0, 2.0) * float("nan")
