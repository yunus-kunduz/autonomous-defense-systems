from __future__ import annotations

import json
import math
import socket
from collections import deque

import pytest
from rf_perimeter.network_io import HardwareIOError, UdpSensorGateway, parse_datagram


class FakeSocket:
    def __init__(self, datagrams: list[bytes], *, recv_error: Exception | None = None) -> None:
        self._datagrams: deque[bytes] = deque(datagrams)
        self.recv_error = recv_error
        self.timeout: float | None = None
        self.bound_to: tuple[str, int] | None = None
        self.closed = False
        self.close_error: OSError | None = None
        self.options: list[tuple[int, int, int]] = []

    def setsockopt(self, level: int, option: int, value: int) -> None:
        self.options.append((level, option, value))

    def settimeout(self, value: float | None) -> None:
        self.timeout = value

    def bind(self, address: tuple[str, int]) -> None:
        self.bound_to = address

    def recvfrom(self, bufsize: int) -> tuple[bytes, tuple[str, int]]:
        assert bufsize > 0
        if self.recv_error is not None:
            raise self.recv_error
        if not self._datagrams:
            raise TimeoutError
        return self._datagrams.popleft(), ("127.0.0.1", 9000)

    def close(self) -> None:
        self.closed = True
        if self.close_error is not None:
            raise self.close_error


def _packet(**values: object) -> bytes:
    return json.dumps(values).encode("utf-8")


def test_parse_datagram_accepts_valid_payload_and_defaults() -> None:
    sample = parse_datagram(
        _packet(sensor_id="S1", bearing_rad=0.5, timestamp_s=3.0, sigma_rad=0.02, quality=0.8),
        5.0,
    )
    assert sample.sensor_id == "S1"
    assert sample.bearing_rad == 0.5
    assert sample.timestamp_s == 3.0
    assert sample.sigma_rad == 0.02
    assert sample.quality == 0.8

    defaulted = parse_datagram(_packet(sensor_id="S1", bearing_rad=4.0), 5.0)
    assert defaulted.timestamp_s == 5.0
    assert defaulted.sigma_rad == 0.05
    assert defaulted.quality == 1.0
    assert math.isclose(defaulted.bearing_rad, 4.0 - 2.0 * math.pi, abs_tol=1e-12)


@pytest.mark.parametrize(
    ("payload", "message"),
    [
        (b"", "empty datagram"),
        (b"\xff\xfe", "valid UTF-8"),
        (b"   ", "empty datagram"),
        (b"{bad", "valid JSON"),
        (b"[]", "JSON object"),
        (_packet(sensor_id="S1", bearing_rad=0.1, extra=1), "unknown datagram keys"),
        (_packet(bearing_rad=0.1), "sensor_id"),
        (_packet(sensor_id="", bearing_rad=0.1), "sensor_id"),
        (_packet(sensor_id=4, bearing_rad=0.1), "sensor_id"),
        (_packet(sensor_id="x" * 65, bearing_rad=0.1), "sensor_id"),
        (_packet(sensor_id="S1"), "bearing_rad is required"),
        (_packet(sensor_id="S1", bearing_rad=True), "bearing_rad must be numeric"),
        (_packet(sensor_id="S1", bearing_rad="0.1"), "bearing_rad must be numeric"),
        (_packet(sensor_id="S1", bearing_rad=math.inf), "bearing_rad must be finite"),
        (
            _packet(sensor_id="S1", bearing_rad=0.1, timestamp_s="now"),
            "timestamp_s must be numeric",
        ),
        (_packet(sensor_id="S1", bearing_rad=0.1, sigma_rad=False), "sigma_rad must be numeric"),
        (_packet(sensor_id="S1", bearing_rad=0.1, quality="high"), "quality must be numeric"),
        (_packet(sensor_id="S1", bearing_rad=0.1, sigma_rad=0.0), "sigma_rad must be positive"),
        (_packet(sensor_id="S1", bearing_rad=0.1, quality=0.0), r"quality must be in \(0, 1\]"),
    ],
)
def test_parse_datagram_rejects_malformed_payload(payload: bytes, message: str) -> None:
    with pytest.raises(ValueError, match=message):
        parse_datagram(payload, 5.0)


def test_gateway_constructs_validates_and_scans_deterministically() -> None:
    payloads = [
        _packet(sensor_id="S1", bearing_rad=0.25, timestamp_s=9.8, sigma_rad=0.02),
        b"not-json",
        _packet(sensor_id="S2", bearing_rad=-0.25),
    ]
    sock = FakeSocket(payloads)
    gateway = UdpSensorGateway(
        sock,
        address=("127.0.0.1", 5055),
        max_datagrams_per_scan=10,
        recv_bytes=2048,
        default_sigma_rad=0.04,
    )
    assert gateway.address == ("127.0.0.1", 5055)
    assert gateway.closed is False
    assert gateway.errors == ()

    samples = gateway.scan(10.0)
    assert [sample.sensor_id for sample in samples] == ["S1", "S2"]
    assert samples[1].timestamp_s == 10.0
    assert samples[1].sigma_rad == 0.04
    assert len(gateway.errors) == 1
    assert "valid JSON" in gateway.errors[0]
    errors = gateway.errors
    assert gateway.drain_errors() == errors
    assert gateway.errors == ()
    assert gateway.scan(11.0) == []

    gateway.close()
    gateway.close()
    assert gateway.closed is True
    assert sock.closed is True
    with pytest.raises(HardwareIOError, match="closed"):
        gateway.scan(12.0)


def test_gateway_scan_budget_timeout_blocking_and_errors() -> None:
    payloads = [_packet(sensor_id=f"S{index}", bearing_rad=0.1) for index in range(4)]
    sock = FakeSocket(payloads)
    gateway = UdpSensorGateway(sock, address=("127.0.0.1", 5055), max_datagrams_per_scan=2)
    assert len(gateway.scan(1.0)) == 2
    assert len(gateway.scan(2.0)) == 2

    blocking = FakeSocket([], recv_error=BlockingIOError())
    gateway = UdpSensorGateway(blocking, address=("127.0.0.1", 5055))
    assert gateway.scan(1.0) == []

    failing = FakeSocket([], recv_error=OSError("down"))
    gateway = UdpSensorGateway(failing, address=("127.0.0.1", 5055))
    with pytest.raises(HardwareIOError, match="receive failed"):
        gateway.scan(1.0)

    gateway = UdpSensorGateway(FakeSocket([]), address=("127.0.0.1", 5055))
    with pytest.raises(HardwareIOError, match="invalid scan time"):
        gateway.scan(math.nan)

    with pytest.raises(ValueError):
        UdpSensorGateway(FakeSocket([]), address=("127.0.0.1", 5055), max_datagrams_per_scan=0)
    with pytest.raises(ValueError):
        UdpSensorGateway(FakeSocket([]), address=("127.0.0.1", 5055), max_datagrams_per_scan=True)  # type: ignore[arg-type]
    with pytest.raises(ValueError):
        UdpSensorGateway(FakeSocket([]), address=("127.0.0.1", 5055), recv_bytes=511)
    with pytest.raises(ValueError):
        UdpSensorGateway(FakeSocket([]), address=("127.0.0.1", 5055), recv_bytes=65536)
    with pytest.raises(ValueError):
        UdpSensorGateway(FakeSocket([]), address=("127.0.0.1", 5055), recv_bytes=True)  # type: ignore[arg-type]
    with pytest.raises(ValueError):
        UdpSensorGateway(FakeSocket([]), address=("127.0.0.1", 5055), default_sigma_rad=0.0)


def test_gateway_close_failure_and_context_manager() -> None:
    sock = FakeSocket([])
    sock.close_error = OSError("close-failed")
    gateway = UdpSensorGateway(sock, address=("127.0.0.1", 5055))
    with pytest.raises(HardwareIOError, match="close failed"):
        gateway.close()
    assert gateway.closed is True

    sock = FakeSocket([])
    with UdpSensorGateway(sock, address=("127.0.0.1", 5055)) as managed:
        assert managed.closed is False
    assert managed.closed is True
    assert sock.closed is True


def test_gateway_open_binds_socket_and_maps_bind_failure(monkeypatch: pytest.MonkeyPatch) -> None:
    fake = FakeSocket([])

    def fake_socket(*args: object, **kwargs: object) -> FakeSocket:
        del args, kwargs
        return fake

    monkeypatch.setattr(socket, "socket", fake_socket)
    gateway = UdpSensorGateway.open("127.0.0.1", 5055, timeout_s=0.25, default_sigma_rad=0.02)
    assert gateway.address == ("127.0.0.1", 5055)
    assert fake.bound_to == ("127.0.0.1", 5055)
    assert fake.timeout == 0.25
    assert fake.options == [(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)]
    gateway.close()

    bad = FakeSocket([])

    def fail_bind(address: tuple[str, int]) -> None:
        del address
        raise OSError("address-in-use")

    bad.bind = fail_bind  # type: ignore[method-assign]
    monkeypatch.setattr(socket, "socket", lambda *args, **kwargs: bad)
    with pytest.raises(HardwareIOError, match="failed to bind"):
        UdpSensorGateway.open("127.0.0.1", 5055)
    assert bad.closed is True


def test_gateway_open_validates_configuration() -> None:
    with pytest.raises(ValueError):
        UdpSensorGateway.open("", 5055)
    with pytest.raises(ValueError):
        UdpSensorGateway.open("127.0.0.1", 0)
    with pytest.raises(ValueError):
        UdpSensorGateway.open("127.0.0.1", 70000)
    with pytest.raises(ValueError):
        UdpSensorGateway.open("127.0.0.1", True)  # type: ignore[arg-type]
    with pytest.raises(ValueError):
        UdpSensorGateway.open("127.0.0.1", 5055, timeout_s=-0.1)
    with pytest.raises(ValueError):
        UdpSensorGateway.open("127.0.0.1", 5055, timeout_s=math.inf)
