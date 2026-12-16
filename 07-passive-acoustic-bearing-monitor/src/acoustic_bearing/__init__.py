"""Passive acoustic-bearing and microphone-channel integrity research prototype.

The :mod:`acoustic_bearing.core` modules are pure Python and do not import audio-capture,
hardware, network, RF, or actuator libraries. The project is read-only: it consumes local
TDOA scalars to estimate and assess a planar bearing and never records audio or drives an
effector.
"""

from __future__ import annotations

__version__ = "0.13.0"

__all__ = ["__version__"]
