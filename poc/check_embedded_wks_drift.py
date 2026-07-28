#!/usr/bin/env python3
"""Detect drift between an embedded .kicad_wks worksheet and its canonical source.

This CLI is a thin adapter over `services.embedded_wks_service`. Prototype
scope: checks one named embedded file against one canonical source path,
inferred from the SPCoast/MRCS worksheet convention (see
docs/FIELD-NOTES.md, "Only known companies get worksheet/paper
conventions checked") unless overridden with --canonical.
"""

from __future__ import annotations

import argparse
from pathlib import Path

from services.embedded_wks_service import EmbeddedWksService, EmbeddedWksState

_KNOWN_CANONICAL_PATHS = {
    "spcoast": Path.home() / "Dropbox/KiCad/SPCoast.kicad_wks",
    "mrcs": Path.home() / "Dropbox/KiCad/SPCoast_KiCad_Library/templates/MRCS/MRCS.kicad_wks",
}


def main() -> int:
    """Compare one embedded worksheet against its canonical source file."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--project-file",
        required=True,
        help="Path to a .kicad_sch or .kicad_pcb containing (embedded_files ...)",
    )
    parser.add_argument(
        "--embedded-name",
        required=True,
        help="Embedded file name to check, e.g. SPCoast.kicad_wks",
    )
    parser.add_argument(
        "--canonical",
        help=(
            "Path to the canonical source .kicad_wks. Defaults to a known "
            "company template inferred from --embedded-name's stem."
        ),
    )
    args = parser.parse_args()

    if args.canonical:
        canonical_path = Path(args.canonical)
    else:
        stem = Path(args.embedded_name).stem.lower()
        canonical_path = _KNOWN_CANONICAL_PATHS.get(stem)
        if canonical_path is None:
            parser.error(
                f"no known canonical path for '{args.embedded_name}'; pass --canonical explicitly"
            )

    service = EmbeddedWksService(project_file_path=Path(args.project_file))
    record = service.check(args.embedded_name, canonical_path)

    print(f"embedded_file={record.file_name}")
    print(f"canonical_source={canonical_path}")
    print(f"state={record.state.value}")
    print(f"reason={record.reason}")
    if record.canonical_under_version_control is not None:
        print(f"canonical_under_version_control={record.canonical_under_version_control}")
        if not record.canonical_under_version_control:
            print(
                "INFORMATIONAL: canonical worksheet source is not under version control "
                "-- no history/rollback if it's edited or lost. Detection only; "
                "moving it into git is out of scope for this checker."
            )
    if record.diff_summary:
        print("--- diff (embedded vs canonical) ---")
        print(record.diff_summary)

    return 0 if record.state == EmbeddedWksState.MATCHES_CANONICAL else 1


if __name__ == "__main__":
    raise SystemExit(main())
