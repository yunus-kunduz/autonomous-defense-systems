"""Pure-Python Ed25519 (RFC 8032) reference sign/verify model.

This module is a host/reference verification model used to exercise the P11
update-envelope pipeline without third-party dependencies. It is not a validated
cryptographic library, is not hardened against side-channel attacks, and must not
be deployed as the target secure-boot/update implementation. Production use
requires a certified crypto library and hardware key storage/secure boot.
"""

from __future__ import annotations

import hashlib

P = 2**255 - 19
L = 2**252 + 27742317777372353535851937790883648493
D = (-121665 * pow(121666, P - 2, P)) % P
SQRT_M1 = pow(2, (P - 1) // 4, P)
B_X = 15112221349535400772501151409588531511454012693041857206046113283949847762202
B_Y = 46316835694926478169428394003475163141307993866256225615783033603165251855960
BASE_POINT = (B_X, B_Y, 1, (B_X * B_Y) % P)


def _sha512(data: bytes) -> bytes:
    return hashlib.sha512(data).digest()


def _inv(value: int) -> int:
    return pow(value, P - 2, P)


def _point_add(
    p1: tuple[int, int, int, int], p2: tuple[int, int, int, int]
) -> tuple[int, int, int, int]:
    x1, y1, z1, t1 = p1
    x2, y2, z2, t2 = p2
    a = ((y1 - x1) * (y2 - x2)) % P
    b = ((y1 + x1) * (y2 + x2)) % P
    c = (t1 * 2 * D * t2) % P
    d = (z1 * 2 * z2) % P
    e = (b - a) % P
    f = (d - c) % P
    g = (d + c) % P
    h = (b + a) % P
    return ((e * f) % P, (g * h) % P, (f * g) % P, (e * h) % P)


def _scalar_mult(scalar: int, point: tuple[int, int, int, int]) -> tuple[int, int, int, int]:
    result = (0, 1, 1, 0)
    addend = point
    while scalar > 0:
        if scalar & 1:
            result = _point_add(result, addend)
        addend = _point_add(addend, addend)
        scalar >>= 1
    return result


def _point_compress(point: tuple[int, int, int, int]) -> bytes:
    x, y, z, _ = point
    z_inv = _inv(z)
    x_affine = (x * z_inv) % P
    y_affine = (y * z_inv) % P
    encoded = bytearray(y_affine.to_bytes(32, "little"))
    encoded[31] |= (x_affine & 1) << 7
    return bytes(encoded)


def _point_decompress(encoded: bytes) -> tuple[int, int, int, int]:
    if len(encoded) != 32:
        raise ValueError("Ed25519 point encoding must be 32 bytes")
    value = int.from_bytes(encoded, "little")
    sign = value >> 255
    y = value & ((1 << 255) - 1)
    if y >= P:
        raise ValueError("Ed25519 point y-coordinate is not canonical")
    y2 = (y * y) % P
    u = (y2 - 1) % P
    v = (D * y2 + 1) % P
    x = (u * pow(v, 3, P) * pow((u * pow(v, 7, P)) % P, (P - 5) // 8, P)) % P
    if (v * x * x) % P != u:
        x = (x * SQRT_M1) % P
    if (v * x * x) % P != u:
        raise ValueError("Ed25519 point is not on the curve")
    if x == 0 and sign == 1:
        raise ValueError("Ed25519 point has invalid zero-x sign bit")
    if (x & 1) != sign:
        x = P - x
    return (x, y, 1, (x * y) % P)


def _clamp_scalar(digest_prefix: bytes) -> int:
    scalar = int.from_bytes(digest_prefix[:32], "little")
    scalar &= (1 << 254) - 8
    scalar |= 1 << 254
    return scalar


def public_key_from_seed(seed: bytes) -> bytes:
    """Derive the 32-byte Ed25519 public key from a 32-byte seed."""

    if len(seed) != 32:
        raise ValueError("Ed25519 seed must be 32 bytes")
    scalar = _clamp_scalar(_sha512(seed))
    return _point_compress(_scalar_mult(scalar, BASE_POINT))


def sign(seed: bytes, message: bytes) -> bytes:
    """Sign a message with an Ed25519 seed (RFC 8032 deterministic signing)."""

    if len(seed) != 32:
        raise ValueError("Ed25519 seed must be 32 bytes")
    digest = _sha512(seed)
    scalar = _clamp_scalar(digest)
    prefix = digest[32:]
    public_key = _point_compress(_scalar_mult(scalar, BASE_POINT))
    nonce = int.from_bytes(_sha512(prefix + message), "little") % L
    r_encoded = _point_compress(_scalar_mult(nonce, BASE_POINT))
    challenge = int.from_bytes(_sha512(r_encoded + public_key + message), "little") % L
    s = (nonce + challenge * scalar) % L
    return r_encoded + s.to_bytes(32, "little")


def verify(public_key: bytes, message: bytes, signature: bytes) -> bool:
    """Verify an Ed25519 signature; return False on any malformed input."""

    if len(public_key) != 32 or len(signature) != 64:
        return False
    try:
        a_point = _point_decompress(public_key)
        r_point = _point_decompress(signature[:32])
    except ValueError:
        return False
    s = int.from_bytes(signature[32:], "little")
    if s >= L:
        return False
    challenge = int.from_bytes(_sha512(signature[:32] + public_key + message), "little") % L
    lhs = _scalar_mult(s, BASE_POINT)
    rhs = _point_add(r_point, _scalar_mult(challenge, a_point))
    return _point_compress(lhs) == _point_compress(rhs)
