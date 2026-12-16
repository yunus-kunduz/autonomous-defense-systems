"""Navigation integrity and GNSS fault-exclusion research prototype.

The :mod:`nav_integrity.core` modules are pure Python and do not import hardware, network,
or actuator libraries. The project is read-only: it assesses whether a fused navigation
solution may be trusted after gating and fault exclusion, and never commands a vehicle.
"""

from __future__ import annotations

__version__ = "0.10.0"

__all__ = ["__version__"]
