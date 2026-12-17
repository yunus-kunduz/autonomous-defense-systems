"""Read-only adapters from P6 FMS/landing/transition status into P7 views."""

from __future__ import annotations

import math
from typing import cast

from .models import P6StatusView


def _attr(obj: object, name: str) -> object | None:
    if obj is None:
        return None
    return cast(object | None, getattr(obj, name, None))


def _as_bool(value: object, default: bool = False) -> bool:
    if value is None:
        return default
    if isinstance(value, bool):
        return value
    return bool(value)


def _as_str(value: object, default: str = "") -> str:
    if value is None:
        return default
    return str(value)


def _as_float(value: object, default: float) -> float:
    if value is None:
        return default
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        raise TypeError("Expected numeric value")
    parsed = float(value)
    if not math.isfinite(parsed):
        raise ValueError("Expected finite value")
    return parsed


def p6_status_view(command: object | None) -> P6StatusView:
    """Convert a P6 FmsCommand-like object to a read-only P6StatusView.

    Missing/invalid P6 status is fail-closed: the returned view has valid=False so the
    P7 supervisor enters a safe hold and reports the invalid input. No cargo-release
    command is read, stored, or produced.
    """

    if command is None:
        return P6StatusView(
            valid=False,
            action="INVALID",
            priority="SAFETY",
            flags=("P6_STATUS_MISSING",),
        )
    try:
        if not hasattr(command, "valid") or not hasattr(command, "action"):
            raise ValueError("P6 command does not expose valid/action")
        valid = _as_bool(_attr(command, "valid"))
        action = _as_str(_attr(command, "action"), "INVALID")
        priority = _as_str(_attr(command, "priority"), "SAFETY")
        envelope = _attr(command, "envelope")
        energy = _attr(command, "energy")
        geofence = _attr(command, "geofence")
        daa = _attr(command, "daa")
        transition = _attr(command, "transition")
        landing = _attr(command, "landing")
        flags_obj = _attr(command, "flags")
        flags: tuple[str, ...] = ()
        if isinstance(flags_obj, (list, tuple)):
            flags = tuple(str(item) for item in flags_obj)
        daa_min = _attr(daa, "min_separation_m")
        daa_min_value = None if daa_min is None else _as_float(daa_min, 0.0)
        landing_decision = _as_str(_attr(landing, "decision"), "NONE") if landing else "NONE"
        go_around = _as_bool(_attr(landing, "go_around")) if landing else False
        divert = _as_bool(_attr(landing, "divert")) if landing else False
        if landing_decision == "GO_AROUND":
            go_around = True
        if landing_decision == "DIVERT":
            divert = True
        return P6StatusView(
            valid=valid,
            action=action,
            priority=priority,
            envelope_active=_as_bool(_attr(envelope, "active")),
            energy_status=_as_str(_attr(energy, "status"), "UNKNOWN"),
            energy_action=_as_str(_attr(energy, "action"), "NONE"),
            energy_margin_m=_as_float(_attr(energy, "margin_m"), 0.0),
            geofence_status=_as_str(_attr(geofence, "status"), "INSIDE"),
            daa_alert=_as_str(_attr(daa, "alert"), "CLEAR"),
            daa_action=_as_str(_attr(daa, "action"), "NONE"),
            daa_min_separation_m=daa_min_value,
            transition_state=_as_str(_attr(transition, "state"), "HOVER"),
            transition_abort=_as_bool(_attr(transition, "abort")),
            landing_decision=landing_decision,
            landing_precision_lock=_as_bool(_attr(landing, "precision_lock")),
            landing_go_around=go_around,
            landing_divert=divert,
            replan_required=_as_bool(_attr(command, "replan_required")),
            flags=flags,
        )
    except (TypeError, ValueError):
        return P6StatusView(
            valid=False,
            action="INVALID",
            priority="SAFETY",
            flags=("P6_STATUS_ADAPTER_ERROR",),
        )
