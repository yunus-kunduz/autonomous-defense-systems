"""Passive UDP sensor gateway adapter.

The gateway is receive-only: it binds a local UDP socket, decodes bounded JSON datagrams
from sensor nodes, and never transmits to sensors or effectors. Socket I/O is isolated from
the core package and tested only with fake sockets in this repository.
"""

from __future__ import annotations

import json
import math
from collections.abc import Sequence
from typing import Any, Protocol

from .core.geometry import require_finite
from .core.measurement import BearingSample


class HardwareIOError(RuntimeError):
    """Raised when the UDP transport is unavailable or fails."""


class _SocketLike(Protocol):
    def settimeout(self, value: float | None) -> None: ...

    def bind(self, address: tuple[str, int]) -> None: ...

    def recvfrom(self, bufsize: int) -> tuple[bytes, tuple[str, int]]: ...

    def close(self) -> None: ...


_ALLOWED_KEYS = frozenset({"sensor_id", "bearing_rad", "timestamp_s", "sigma_rad", "quality"})


def _number(data: dict[str, Any], key: str) -> float:
    value = data[key]
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        raise ValueError(f"{key} must be numeric")
    number = float(value)
    if not math.isfinite(number):
        raise ValueError(f"{key} must be finite")
    return number


def parse_datagram(
    data: bytes,
    now_s: float,
    *,
    default_sigma_rad: float = 0.05,
) -> BearingSample:
    """Decode one UTF-8 JSON bearing datagram into a validated sample."""

    now = require_finite(now_s, "now_s")
    if not data:
        raise ValueError("empty datagram")
    try:
        text = data.decode("utf-8").strip()
    except UnicodeDecodeError as exc:
        raise ValueError("datagram is not valid UTF-8") from exc
    if not text:
        raise ValueError("empty datagram")
    try:
        decoded = json.loads(text)
    except json.JSONDecodeError as exc:
        raise ValueError("datagram is not valid JSON") from exc
    if not isinstance(decoded, dict):
        raise ValueError("datagram must be a JSON object")
    unknown = set(decoded) - _ALLOWED_KEYS
    if unknown:
        raise ValueError(f"unknown datagram keys: {sorted(unknown)}")
    sensor_id = decoded.get("sensor_id")
    if not isinstance(sensor_id, str) or not sensor_id.strip() or len(sensor_id) > 64:
        raise ValueError("sensor_id must be a non-empty string of at most 64 characters")
    if "bearing_rad" not in decoded:
        raise ValueError("bearing_rad is required")
    bearing = _number(decoded, "bearing_rad")
    if "timestamp_s" in decoded:
        timestamp = _number(decoded, "timestamp_s")
    else:
        timestamp = now
    if "sigma_rad" in decoded:
        sigma = _number(decoded, "sigma_rad")
    else:
        sigma = default_sigma_rad
    if "quality" in decoded:
        quality = _number(decoded, "quality")
    else:
        quality = 1.0
    return BearingSample(
        sensor_id=sensor_id,
        bearing_rad=bearing,
        timestamp_s=timestamp,
        sigma_rad=sigma,
        quality=quality,
    )


class UdpSensorGateway:
    """Receive-only UDP adapter implementing the scenario sensor-feed interface."""

    def __init__(
        self,
        socket_obj: _SocketLike,
        *,
        address: tuple[str, int],
        max_datagrams_per_scan: int = 64,
        recv_bytes: int = 4096,
        default_sigma_rad: float = 0.05,
    ) -> None:
        if (
            isinstance(max_datagrams_per_scan, bool)
            or not isinstance(max_datagrams_per_scan, int)
            or max_datagrams_per_scan < 1
        ):
            raise ValueError("max_datagrams_per_scan must be an integer >= 1")
        if (
            isinstance(recv_bytes, bool)
            or not isinstance(recv_bytes, int)
            or not 512 <= recv_bytes <= 65535
        ):
            raise ValueError("recv_bytes must be in [512, 65535]")
        sigma = require_finite(default_sigma_rad, "default_sigma_rad")
        if sigma <= 0.0:
            raise ValueError("default_sigma_rad must be positive")
        self._socket = socket_obj
        self._address = address
        self._max_datagrams = max_datagrams_per_scan
        self._recv_bytes = recv_bytes
        self._default_sigma_rad = sigma
        self._errors: list[str] = []
        self._closed = False

    @classmethod
    def open(
        cls,
        host: str,
        port: int,
        *,
        timeout_s: float = 0.05,
        max_datagrams_per_scan: int = 64,
        recv_bytes: int = 4096,
        default_sigma_rad: float = 0.05,
    ) -> UdpSensorGateway:
        """Bind a local UDP socket for passive sensor reports."""

        if not host.strip():
            raise ValueError("host must not be empty")
        if isinstance(port, bool) or not isinstance(port, int) or not 1 <= port <= 65535:
            raise ValueError("port must be in [1, 65535]")
        timeout = require_finite(timeout_s, "timeout_s")
        if timeout < 0.0:
            raise ValueError("timeout_s must be non-negative")

        import socket

        sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        try:
            sock.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
            sock.settimeout(timeout)
            sock.bind((host, port))
        except OSError as exc:
            sock.close()
            raise HardwareIOError(f"failed to bind UDP gateway on {host}:{port}: {exc}") from exc
        return cls(
            sock,
            address=(host, port),
            max_datagrams_per_scan=max_datagrams_per_scan,
            recv_bytes=recv_bytes,
            default_sigma_rad=default_sigma_rad,
        )

    @property
    def address(self) -> tuple[str, int]:
        return self._address

    @property
    def closed(self) -> bool:
        return self._closed

    @property
    def errors(self) -> tuple[str, ...]:
        """Malformed datagrams observed since the last ``drain_errors`` call."""

        return tuple(self._errors)

    def drain_errors(self) -> tuple[str, ...]:
        errors = tuple(self._errors)
        self._errors.clear()
        return errors

    def scan(self, now_s: float) -> Sequence[BearingSample]:
        """Drain up to the configured datagram budget and decode valid samples."""

        if self._closed:
            raise HardwareIOError("UDP gateway is closed")
        try:
            now = require_finite(now_s, "now_s")
        except ValueError as exc:
            raise HardwareIOError(f"invalid scan time: {exc}") from exc
        samples: list[BearingSample] = []
        for _ in range(self._max_datagrams):
            try:
                data, _address = self._socket.recvfrom(self._recv_bytes)
            except (TimeoutError, BlockingIOError):
                break
            except OSError as exc:
                raise HardwareIOError(f"UDP receive failed: {exc}") from exc
            try:
                sample = parse_datagram(
                    bytes(data),
                    now,
                    default_sigma_rad=self._default_sigma_rad,
                )
            except ValueError as exc:
                self._errors.append(str(exc))
                continue
            samples.append(sample)
        return samples

    def close(self) -> None:
        """Close the receive socket once."""

        if self._closed:
            return
        self._closed = True
        try:
            self._socket.close()
        except OSError as exc:
            raise HardwareIOError(f"UDP close failed: {exc}") from exc

    def __enter__(self) -> UdpSensorGateway:
        return self

    def __exit__(
        self,
        exc_type: type[BaseException] | None,
        exc: BaseException | None,
        traceback: object | None,
    ) -> None:
        del exc_type, exc, traceback
        self.close()
