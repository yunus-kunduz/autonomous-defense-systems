#!/usr/bin/env python3
"""Regenerate the MAVLink v2 Python dialect from the project XML definition."""

from __future__ import annotations

from pathlib import Path

from pymavlink.generator import mavgen  # type: ignore[import-untyped]

PROJECT_ROOT = Path(__file__).resolve().parents[2]
XML_PATH = PROJECT_ROOT / "02-architecture" / "standards" / "mavlink" / "hybrid_vtol.xml"
OUT_PATH = (
    PROJECT_ROOT
    / "05-estimation-and-sensor-fusion"
    / "src"
    / "estimation_fusion"
    / "mavlink_dialect.py"
)
HEADER = "# mypy: ignore-errors\n# ruff: noqa\n"


def main() -> None:
    opts = mavgen.Opts(str(OUT_PATH), wire_protocol="2.0", language="Python", validate=True)
    mavgen.mavgen(opts, [str(XML_PATH)])
    content = OUT_PATH.read_text(encoding="utf-8")
    if not content.startswith(HEADER):
        OUT_PATH.write_text(HEADER + content, encoding="utf-8")
    print(
        f"Generated {OUT_PATH.relative_to(PROJECT_ROOT)} from {XML_PATH.relative_to(PROJECT_ROOT)}"
    )


if __name__ == "__main__":
    main()
