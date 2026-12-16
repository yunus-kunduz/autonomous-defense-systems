"""Passive magnetic-heading and magnetometer-channel integrity research prototype.

The :mod:`magnetic_heading.core` modules are pure Python and do not import magnetometer, hardware,
network, RF, magnetic-field-generation, or actuator libraries. The project is read-only: it
consumes local horizontal magnetic-field vector scalars to estimate and assess heading and
never drives a coil, generates a field, or commands a control loop.
"""

from __future__ import annotations

__version__ = "0.13.0"

__all__ = ["__version__"]
