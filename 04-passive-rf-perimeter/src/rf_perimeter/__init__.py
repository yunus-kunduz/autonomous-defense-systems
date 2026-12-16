"""Passive RF perimeter fusion research core and simulation entry point.

The :mod:`rf_perimeter.core` modules are pure Python and do not import sockets, serial, RF,
or effector libraries. The project is receive-only: it detects and tracks bearing-emitting
targets for situational awareness and never transmits, jams, or intercepts.
"""

from __future__ import annotations

__version__ = "0.13.0"

__all__ = ["__version__"]
