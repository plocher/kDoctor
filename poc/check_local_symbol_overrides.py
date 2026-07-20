#!/usr/bin/env python3
"""Detect and optionally repair schematic-vs-library symbol drift.

This CLI is a thin adapter over `services.symbol_lineage_service`.
It intentionally exposes backend selection to avoid hidden "magic".
"""

from __future__ import annotations

import argparse
from pathlib import Path

from services.symbol_lineage_service import (
    SymbolLineageService,
    SymbolLineageState,
    SymbolUpdateBackend,
)


def _parse_list(value: str | None) -> list[str]:
    if not value:
        return []
    return [x.strip() for x in value.split(",") if x.strip()]


def main() -> int:
    """Run local symbol lineage checks and optional parent-library restore."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--schematic", required=True, help="Path to .kicad_sch")
    parser.add_argument(
        "--sym-lib-table",
        default=str(Path.home() / "Library/Preferences/kicad/10.0/sym-lib-table"),
        help="Path to KiCad sym-lib-table",
    )
    parser.add_argument(
        "--only",
        help="Comma-separated fully qualified symbol names to limit scope (e.g. SPCoast:Conn_DC-POWER)",
    )
    parser.add_argument(
        "--restore",
        help="Comma-separated fully qualified symbol names to restore from library parent",
    )
    parser.add_argument(
        "--backend",
        choices=[backend.value for backend in SymbolUpdateBackend],
        default=SymbolUpdateBackend.SEXP_REPLACE.value,
        help="Update backend implementation to use for restore operations",
    )
    parser.add_argument(
        "--deep",
        action="store_true",
        help="Include structured root-cause deep diff details for drift findings",
    )
    parser.add_argument(
        "--allow-locked-write",
        action="store_true",
        help="Allow writes even if KiCad project lock files are present",
    )
    parser.add_argument("--dry-run", action="store_true", help="Do not write changes")
    args = parser.parse_args()

    service = SymbolLineageService(
        schematic_path=Path(args.schematic),
        sym_lib_table_path=Path(args.sym_lib_table),
    )

    local_names = service.list_local_prefixed_symbols()
    only_list = _parse_list(args.only)
    if only_list:
        local_names = [name for name in local_names if name in only_list]

    records = service.classify_symbols(local_names)
    findings = [record for record in records if record.state != SymbolLineageState.MATCHES_PARENT]

    print(f"checked_prefixed_symbols={len(local_names)}")
    print(f"drift_findings={len(findings)}")
    for record in findings:
        print(f"- {record.fq_name}: {record.reason}")
        if record.pin_diff:
            print(f"  {record.pin_diff}")
        if args.deep and record.state == SymbolLineageState.DRIFTED_LOCAL_COPY:
            deep = service.deep_diff_symbol(record.fq_name)
            print(
                f"  deep: local_pin_count={deep.local_pin_count} "
                f"parent_pin_count={deep.parent_pin_count}"
            )
            if deep.changed_pin_types:
                print(f"  deep.changed_pin_types={deep.changed_pin_types}")
            if deep.missing_parent_pins:
                print(f"  deep.missing_parent_pins={deep.missing_parent_pins}")
            if deep.extra_local_pins:
                print(f"  deep.extra_local_pins={deep.extra_local_pins}")
            if deep.changed_properties:
                print(f"  deep.changed_properties={deep.changed_properties}")

    restore_list = _parse_list(args.restore)
    if restore_list:
        backend = SymbolUpdateBackend(args.backend)
        result = service.restore_link(
            fq_names=restore_list,
            backend=backend,
            dry_run=args.dry_run,
            allow_locked_write=args.allow_locked_write,
        )
        print(f"restore_backend={result.backend.value}")
        for fq_name in result.updated_symbols:
            print(f"restore_prepared={fq_name}")
        if result.dry_run:
            print("[dry-run] restore requested; no schematic write")
        else:
            print(f"wrote={Path(args.schematic)}")

    return 0


if __name__ == "__main__":
    raise SystemExit(main())