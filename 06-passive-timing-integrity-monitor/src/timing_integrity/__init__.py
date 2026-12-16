"""Passive timing-integrity and holdover research prototype.

The :mod:`timing_integrity.core` modules are pure Python and do not import hardware,
network, RF, or system-clock adjustment libraries. The project is read-only: it assesses
whether a local timing estimate may be trusted and never writes a clock or drives an
actuator.
"""

from __future__ import annotations

__version__ = "0.13.0"

__all__ = ["__version__"]
