"""Passive altitude and barometric-channel integrity research prototype.

The :mod:`altitude_integrity.core` modules are pure Python and do not import barometer,
pressure-sensor, flight-controller, hardware, network, or actuator libraries. The project is
read-only: it consumes local scalar altitude observations to assess vertical-channel
integrity and never commands a flight control loop.
"""

from __future__ import annotations

__version__ = "0.15.0"

__all__ = ["__version__"]
