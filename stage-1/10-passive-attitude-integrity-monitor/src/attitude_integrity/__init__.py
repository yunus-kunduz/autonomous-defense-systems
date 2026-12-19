"""Passive attitude and inertial-channel integrity research prototype.

The :mod:`attitude_integrity.core` modules are pure Python and do not import IMU,
gyroscope/accelerometer, magnetometer, flight-controller, hardware, network, or actuator
libraries. The project is read-only: it consumes local roll/pitch/yaw observations to
assess attitude-channel integrity and never commands a flight control loop.
"""

from __future__ import annotations

__version__ = "0.15.0"

__all__ = ["__version__"]
