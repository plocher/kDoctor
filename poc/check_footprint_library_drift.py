#!/usr/bin/env python3
"""Detect PCB placed-footprint drift against footprint-library masters.

This CLI is a thin adapter over `services.footprint_lineage_service`. It is
a prototype (read-only, no repair backend yet) mirroring the shape of
`check_local_symbol_overrides.py` on the schematic side.
"""

from __future__ import annotations

import argparse
from pathlib import Path

from services.footprint_lineage_service import (
    FootprintLineageService,
    FootprintLineageState,
)


def _parse_list(value: str | None) -> list[str]:
    if not value:
        return []
    return [x.strip() for x in value.split(",") if x.strip()]


def main() -> int:
    """Run placed-footprint-vs-library-master lineage checks."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--pcb", required=True, help="Path to .kicad_pcb")
    parser.add_argument(
        "--fp-lib-table",
        default=str(Path.home() / "Library/Preferences/kicad/10.0/fp-lib-table"),
        help="Path to KiCad fp-lib-table",
    )
    parser.add_argument(
        "--only",
        help="Comma-separated fully qualified footprint names to limit scope (e.g. SPCoast:Board_068x110)",
    )
    args = parser.parse_args()

    service = FootprintLineageService(
        pcb_path=Path(args.pcb),
        fp_lib_table_path=Path(args.fp_lib_table),
    )

    fq_names = service.list_placed_fq_footprints()
    only_list = _parse_list(args.only)
    if only_list:
        fq_names = [name for name in fq_names if name in only_list]

    records = service.classify_footprints(fq_names)
    findings = [r for r in records if r.state != FootprintLineageState.MATCHES_PARENT]

    print(f"checked_placed_footprints={len(fq_names)}")
    print(f"drift_findings={len(findings)}")
    for record in findings:
        print(f"- {record.fq_name} [{record.state.value}]: {record.reason}")
        if record.diff_summary:
            print(f"  {record.diff_summary}")

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
