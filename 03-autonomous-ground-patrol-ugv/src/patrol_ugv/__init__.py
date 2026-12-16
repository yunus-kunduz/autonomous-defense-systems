"""Autonomous Ground Patrol UGV research core and simulation entry point.

The :mod:`patrol_ugv.core` modules are pure Python and do not import serial, GPIO, GPS, or
motor-driver libraries. This keeps patrol safety logic testable without a vehicle.
"""

from __future__ import annotations

__version__ = "0.14.0"

__all__ = ["__version__"]
