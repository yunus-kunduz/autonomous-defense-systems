"""Deterministic reference SBOM generation (CycloneDX 1.5-compatible subset)."""

from __future__ import annotations

import hashlib
import re
import uuid
from dataclasses import dataclass
from pathlib import Path

from .hashing import PHASE_DIRS, canonical_json_bytes, phase_source_digests

_DEP_NAME_RE = re.compile(r"^\s*([A-Za-z0-9][A-Za-z0-9_.-]*)")
_QUOTED_RE = re.compile(r'"([^"\n]+)"')


@dataclass(frozen=True)
class PackageMetadata:
    name: str
    version: str
    description: str
    dependencies: tuple[tuple[str, str], ...]


def _project_string(text: str, key: str) -> str:
    match = re.search(rf'^{key}\s*=\s*"([^"]+)"\s*$', text, flags=re.MULTILINE)
    if match is None:
        raise ValueError(f"pyproject missing {key}")
    return match.group(1)


def _declared_dependencies(text: str) -> list[tuple[str, str]]:
    match = re.search(r"^dependencies\s*=\s*\[(.*?)\]", text, flags=re.MULTILINE | re.DOTALL)
    if match is None:
        return []
    dependencies: list[tuple[str, str]] = []
    for raw in _QUOTED_RE.findall(match.group(1)):
        spec = raw.strip()
        name_match = _DEP_NAME_RE.match(spec)
        if name_match is None:
            raise ValueError(f"invalid dependency spec: {spec}")
        name = name_match.group(1)
        constraint = spec[len(name_match.group(0)) :].strip()
        dependencies.append((name, constraint or "*"))
    return dependencies


def read_package_metadata(project_root: Path, phase_dir: str) -> PackageMetadata:
    """Read package metadata, with a fixed descriptor for the P8 C11 library."""

    pyproject = project_root / phase_dir / "pyproject.toml"
    if not pyproject.is_file():
        if phase_dir == "08-embedded-software":
            return PackageMetadata(
                name="fcc-embedded",
                version="0.1.0",
                description=(
                    "P8 C11 static flight-software baseline library "
                    "(no Python package metadata; hash covers C sources/headers)"
                ),
                dependencies=(),
            )
        raise FileNotFoundError(f"missing pyproject.toml for {phase_dir}")
    text = pyproject.read_text(encoding="utf-8")
    return PackageMetadata(
        name=_project_string(text, "name"),
        version=_project_string(text, "version"),
        description=_project_string(text, "description"),
        dependencies=tuple(_declared_dependencies(text)),
    )


def build_sbom(project_root: Path) -> dict[str, object]:
    """Build a deterministic SBOM of first-party packages and declared dependencies."""

    digests = phase_source_digests(project_root)
    local_components: list[dict[str, object]] = []
    dependency_constraints: dict[str, set[str]] = {}
    dependency_declared_by: dict[str, set[str]] = {}
    local_dep_refs: dict[str, list[str]] = {}

    for phase, dirname in PHASE_DIRS:
        meta = read_package_metadata(project_root, dirname)
        name = meta.name
        version = meta.version
        description = meta.description
        bom_ref = f"pkg:pypi/{name}@{version}"
        phase_digest = digests[phase]
        local_components.append(
            {
                "type": "application",
                "bom-ref": bom_ref,
                "name": name,
                "version": version,
                "description": description,
                "purl": bom_ref,
                "hashes": [{"alg": "SHA-256", "content": phase_digest["digest_sha256"]}],
                "properties": [
                    {"name": "hybrid-vtol:phase", "value": phase},
                    {"name": "hybrid-vtol:directory", "value": dirname},
                    {"name": "hybrid-vtol:source-files", "value": str(phase_digest["file_count"])},
                ],
            }
        )
        refs: list[str] = []
        for dep_name, dep_constraint in meta.dependencies:
            dep_ref = f"pkg:pypi/{dep_name.lower()}"
            refs.append(dep_ref)
            dependency_constraints.setdefault(dep_name.lower(), set()).add(dep_constraint)
            dependency_declared_by.setdefault(dep_name.lower(), set()).add(name)
        local_dep_refs[bom_ref] = sorted(set(refs))

    third_party_components: list[dict[str, object]] = []
    for dep_key in sorted(dependency_constraints):
        third_party_components.append(
            {
                "type": "library",
                "bom-ref": f"pkg:pypi/{dep_key}",
                "name": dep_key,
                "purl": f"pkg:pypi/{dep_key}",
                "properties": [
                    {
                        "name": "hybrid-vtol:version-constraint",
                        "value": " || ".join(sorted(dependency_constraints[dep_key])),
                    },
                    {
                        "name": "hybrid-vtol:declared-by",
                        "value": ", ".join(sorted(dependency_declared_by[dep_key])),
                    },
                ],
            }
        )

    components = local_components + third_party_components
    root_ref = "pkg:generic/hybrid-vtol-aircraft@0.1.0"
    all_refs = [str(item["bom-ref"]) for item in components]
    dependencies: list[dict[str, object]] = [
        {"ref": root_ref, "dependsOn": sorted(all_refs)},
    ]
    for component in local_components:
        bom_ref = str(component["bom-ref"])
        dependencies.append({"ref": bom_ref, "dependsOn": local_dep_refs[bom_ref]})

    content_for_serial = {
        "components": components,
        "dependencies": dependencies,
        "root": root_ref,
    }
    serial_digest = hashlib.sha256(canonical_json_bytes(content_for_serial)).hexdigest()
    serial = f"urn:uuid:{uuid.uuid5(uuid.NAMESPACE_URL, serial_digest)}"

    return {
        "bomFormat": "CycloneDX",
        "specVersion": "1.5",
        "serialNumber": serial,
        "version": 1,
        "metadata": {
            "profile": (
                "reference CycloneDX 1.5 subset generated by P11 stdlib tooling; "
                "not produced by a certified/compliant SBOM tool and not a vulnerability assessment"
            ),
            "component": {
                "type": "application",
                "bom-ref": root_ref,
                "name": "hybrid-vtol-aircraft",
                "version": "0.1.0",
                "purl": root_ref,
            },
            "tools": {
                "components": [
                    {
                        "type": "application",
                        "name": "p11_assurance_hardening_sbom_generator",
                        "version": "0.1.0",
                    }
                ]
            },
        },
        "components": components,
        "dependencies": dependencies,
    }


def sbom_digest(sbom: dict[str, object]) -> str:
    """Return the SHA-256 digest of the canonical SBOM JSON."""

    return hashlib.sha256(canonical_json_bytes(sbom)).hexdigest()
