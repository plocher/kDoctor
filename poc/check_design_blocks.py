#!/usr/bin/env python3
"""Audit a KiCad project's design-block usage for Spike-1.

Checks (see docs/plans/step03-design-block-checks.md for full rationale):
- Registration hygiene for blocks the schematic actually references
  (`design_block_metadata_missing`, `design_block_naming_convention`).
- Broken block references: a group's `lib_id` that resolves to nothing
  registered on disk (`design_block_reference_broken`).
- Instance drift: a placed group's content diverged from its canonical
  block (`design_block_instance_drift`).

This CLI is a thin adapter over `services.design_block_service`.
"""

from __future__ import annotations

import argparse
from pathlib import Path

from services.design_block_service import DesignBlockService, Finding

DEFAULT_DESIGN_BLOCK_LIB_TABLE = Path.home() / "Library/Preferences/kicad/10.0/design-block-lib-table"


def main() -> int:
    """Run design-block checks against one or more project schematics."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--schematic",
        required=True,
        action="append",
        help="Path to a .kicad_sch file to audit (repeatable)",
    )
    parser.add_argument(
        "--design-block-lib-table",
        default=str(DEFAULT_DESIGN_BLOCK_LIB_TABLE),
        help="Path to KiCad's design_block_lib_table",
    )
    args = parser.parse_args()

    all_findings: list[Finding] = []
    for schematic_arg in args.schematic:
        schematic_path = Path(schematic_arg)
        service = DesignBlockService(
            schematic_path=schematic_path,
            design_block_lib_table_path=Path(args.design_block_lib_table),
        )
        groups = service.find_linked_groups()
        print(f"schematic={schematic_path}")
        print(f"linked_groups={len(groups)}")
        for group in groups:
            print(f"- {group.name}: lib_id={group.lib_id} members={len(group.member_uuids)}")

        findings = (
            service.check_broken_references()
            + service.check_referenced_block_hygiene()
            + service.check_instance_drift()
        )
        all_findings.extend(findings)

    print(f"findings={len(all_findings)}")
    for finding in all_findings:
        print(f"- [{finding.code}] {finding.message}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
