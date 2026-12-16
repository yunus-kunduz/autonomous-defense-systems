"""Helmet-mounted C-UAS safety core.

The :mod:`helmet_cuas.core` modules are pure Python and do not import OpenCV, NumPy,
Adafruit, or GPIO libraries. This keeps the trigger logic testable without a Raspberry Pi.
"""

from __future__ import annotations

__version__ = "0.10.0"

__all__ = ["__version__"]
