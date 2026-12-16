"""Autonomous IBVS UAV core package.

The :mod:`ibvs_uav.core` modules are deliberately free of MAVLink, OpenCV, NumPy, and
hardware imports so that guidance and safety logic can be tested on any machine.
"""

from __future__ import annotations

__version__ = "0.11.0"

__all__ = ["__version__"]
