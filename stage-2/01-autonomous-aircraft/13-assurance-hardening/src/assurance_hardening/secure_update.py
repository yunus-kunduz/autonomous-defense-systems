"""Host secure-update envelope construction and fail-closed verification (reference)."""

from __future__ import annotations

import hashlib
import re
from collections.abc import Iterable, Mapping, Sequence
from pathlib import Path, PurePosixPath

from .ed25519 import public_key_from_seed, sign, verify
from .hashing import as_mapping, canonical_json_bytes, file_sha256

UPDATE_ENVELOPE_SCHEMA = "p11.update-envelope.v1"

# RFC 8032 test-vector key used only as a public reference/demo key. It is not a
# secret and must never be used for production signing or secure boot.
REFERENCE_TEST_SEED_HEX = "9d61b19deffd5a60ba844af492ec2cc44449c5697b326919703bac031cae7f60"
REFERENCE_TEST_PUBLIC_KEY_HEX = public_key_from_seed(bytes.fromhex(REFERENCE_TEST_SEED_HEX)).hex()

_HEX64_RE = re.compile(r"^[0-9a-f]{64}$")
_HEX128_RE = re.compile(r"^[0-9a-f]{128}$")
_HEX32_RE = re.compile(r"^[0-9a-f]{64}$")


def _is_safe_relative_name(name: str) -> bool:
    if not name or name.startswith("/") or "\\" in name:
        return False
    path = PurePosixPath(name)
    if path.is_absolute() or any(part in {"", ".", ".."} for part in path.parts):
        return False
    return path.as_posix() == name


def _resolve_under_root(root: Path, relative: str) -> Path | None:
    if not _is_safe_relative_name(relative):
        return None
    resolved_root = root.resolve()
    candidate = (resolved_root / relative).resolve()
    if not candidate.is_relative_to(resolved_root):
        return None
    return candidate


def _signature_message(payload: Mapping[str, object]) -> bytes:
    return canonical_json_bytes(payload)


def build_update_envelope(
    project_root: Path,
    artifact_paths: Sequence[str],
    *,
    release_id: str,
    release_version: int,
    key_id: str,
    seed: bytes,
    generated_utc: str,
) -> dict[str, object]:
    """Build a signed reference update envelope for relative artifact paths."""

    if not release_id:
        raise ValueError("release_id must be non-empty")
    if release_version < 1:
        raise ValueError("release_version must be >= 1")
    if not key_id:
        raise ValueError("key_id must be non-empty")
    if not artifact_paths:
        raise ValueError("at least one artifact is required")

    artifacts: list[dict[str, object]] = []
    seen: set[str] = set()
    for relative in sorted(artifact_paths):
        resolved = _resolve_under_root(project_root, relative)
        if resolved is None:
            raise ValueError(f"unsafe artifact path: {relative}")
        if not resolved.is_file():
            raise FileNotFoundError(f"artifact not found: {relative}")
        if relative in seen:
            raise ValueError(f"duplicate artifact path: {relative}")
        seen.add(relative)
        artifacts.append(
            {
                "name": relative,
                "size": resolved.stat().st_size,
                "sha256": file_sha256(resolved),
            }
        )

    payload: dict[str, object] = {
        "schema": UPDATE_ENVELOPE_SCHEMA,
        "release_id": release_id,
        "release_version": release_version,
        "generated_utc": generated_utc,
        "artifacts": artifacts,
    }
    message = _signature_message(payload)
    signature = sign(seed, message)
    return {
        "payload": payload,
        "payload_sha256": hashlib.sha256(message).hexdigest(),
        "signature": {
            "alg": "Ed25519",
            "key_id": key_id,
            "value_hex": signature.hex(),
        },
    }


def verify_update_envelope(
    envelope: Mapping[str, object],
    project_root: Path,
    *,
    trusted_public_keys: Mapping[str, str],
    current_version: int,
    revoked_key_ids: Iterable[str] = (),
) -> dict[str, object]:
    """Verify an update envelope fail-closed against policy, version, and artifacts."""

    checks: dict[str, bool] = {
        "format": False,
        "payload_digest": False,
        "trusted_key": False,
        "signature": False,
        "anti_rollback": False,
        "artifact_list": False,
        "artifacts": False,
    }
    errors: list[str] = []
    key_id = ""
    release_version: int | None = None
    artifact_count = 0

    try:
        payload_raw = envelope.get("payload")
        payload = as_mapping(payload_raw)
        signature_raw = envelope.get("signature")
        signature = as_mapping(signature_raw)
        if payload is None or signature is None:
            raise ValueError("envelope must contain payload and signature objects")

        schema = payload.get("schema")
        release_id = payload.get("release_id")
        version_raw = payload.get("release_version")
        generated_utc = payload.get("generated_utc")
        artifacts_raw = payload.get("artifacts")
        alg = signature.get("alg")
        key_id_raw = signature.get("key_id")
        value_hex_raw = signature.get("value_hex")
        payload_sha_raw = envelope.get("payload_sha256")

        if not isinstance(schema, str) or schema != UPDATE_ENVELOPE_SCHEMA:
            errors.append(f"unexpected schema: {schema!r}")
        if not isinstance(release_id, str) or not release_id:
            errors.append("release_id must be a non-empty string")
        if isinstance(version_raw, bool) or not isinstance(version_raw, int):
            errors.append("release_version must be an integer")
        else:
            release_version = version_raw
        if not isinstance(generated_utc, str) or not generated_utc:
            errors.append("generated_utc must be a non-empty string")
        if not isinstance(artifacts_raw, list):
            errors.append("artifacts must be a list")
        if alg != "Ed25519":
            errors.append(f"unsupported signature algorithm: {alg!r}")
        if not isinstance(key_id_raw, str) or not key_id_raw:
            errors.append("signature.key_id must be a non-empty string")
        else:
            key_id = key_id_raw
        if not isinstance(value_hex_raw, str) or not _HEX128_RE.fullmatch(value_hex_raw):
            errors.append("signature.value_hex must be 128 lowercase hex characters")
        if not isinstance(payload_sha_raw, str) or not _HEX64_RE.fullmatch(payload_sha_raw):
            errors.append("payload_sha256 must be 64 lowercase hex characters")

        format_ok = not errors and isinstance(artifacts_raw, list)
        checks["format"] = format_ok
        if format_ok:
            assert isinstance(artifacts_raw, list)
            assert isinstance(value_hex_raw, str)
            assert isinstance(payload_sha_raw, str)

            message = _signature_message(payload)
            actual_payload_sha = hashlib.sha256(message).hexdigest()
            checks["payload_digest"] = actual_payload_sha == payload_sha_raw
            if not checks["payload_digest"]:
                errors.append("payload_sha256 does not match canonical payload")

            revoked = set(revoked_key_ids)
            public_hex = trusted_public_keys.get(key_id)
            trusted_ok = (
                public_hex is not None
                and bool(_HEX32_RE.fullmatch(public_hex))
                and key_id not in revoked
            )
            checks["trusted_key"] = trusted_ok
            if public_hex is None:
                errors.append(f"unknown signing key_id: {key_id}")
            elif key_id in revoked:
                errors.append(f"revoked signing key_id: {key_id}")
            elif not _HEX32_RE.fullmatch(public_hex):
                errors.append("trusted public key is not 32-byte hex")

            if trusted_ok and public_hex is not None:
                checks["signature"] = verify(
                    bytes.fromhex(public_hex), message, bytes.fromhex(value_hex_raw)
                )
                if not checks["signature"]:
                    errors.append("Ed25519 signature verification failed")

            checks["anti_rollback"] = (
                release_version is not None
                and release_version >= 1
                and release_version > current_version
            )
            if not checks["anti_rollback"]:
                errors.append(
                    f"rollback rejected: candidate version {release_version} "
                    f"must be greater than installed version {current_version}"
                )

            artifacts: list[dict[str, object]] = []
            names: set[str] = set()
            list_errors: list[str] = []
            for index, item_raw in enumerate(artifacts_raw):
                item = as_mapping(item_raw)
                if item is None:
                    list_errors.append(f"artifact[{index}] is not an object")
                    continue
                name = item.get("name")
                digest = item.get("sha256")
                size = item.get("size")
                if not isinstance(name, str) or not _is_safe_relative_name(name):
                    list_errors.append(f"artifact[{index}] has unsafe or missing name")
                    continue
                if not isinstance(digest, str) or not _HEX64_RE.fullmatch(digest):
                    list_errors.append(f"artifact {name} has invalid sha256")
                    continue
                if isinstance(size, bool) or not isinstance(size, int) or size < 0:
                    list_errors.append(f"artifact {name} has invalid size")
                    continue
                if name in names:
                    list_errors.append(f"duplicate artifact name: {name}")
                    continue
                names.add(name)
                artifacts.append({"name": name, "sha256": digest, "size": size})

            checks["artifact_list"] = bool(artifacts_raw) and not list_errors
            errors.extend(list_errors)
            if not artifacts_raw:
                errors.append("artifact list must not be empty")
            artifact_count = len(artifacts)

            artifact_ok = checks["artifact_list"]
            if artifact_ok:
                assert isinstance(artifacts, list)
                for item in artifacts:
                    name = str(item["name"])
                    resolved = _resolve_under_root(project_root, name)
                    if resolved is None or not resolved.is_file():
                        artifact_ok = False
                        errors.append(f"artifact missing or outside root: {name}")
                        continue
                    if resolved.stat().st_size != item["size"]:
                        artifact_ok = False
                        errors.append(f"artifact size mismatch: {name}")
                    if file_sha256(resolved) != item["sha256"]:
                        artifact_ok = False
                        errors.append(f"artifact sha256 mismatch: {name}")
            checks["artifacts"] = artifact_ok
    except (TypeError, ValueError, KeyError, AttributeError) as exc:
        errors.append(f"malformed envelope: {exc}")

    valid = all(checks.values()) and not errors
    return {
        "valid": valid,
        "checks": checks,
        "errors": errors,
        "key_id": key_id,
        "release_version": release_version,
        "artifact_count": artifact_count,
    }
