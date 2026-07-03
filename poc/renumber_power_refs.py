#!/usr/bin/env python3
"""Renumber power-symbol references in a .kicad_sch into unified series.

Provenance: written and verified in the founding session (2026-07-03)
against cpNode-Xiao-68x90 — 23 symbols found, 22 renamed; verification
showed exactly 2 changed lines per symbol, zero duplicate refs, ERC
unchanged, netlist byte-identical.

Behavior:
  - Groups instance refs by alpha prefix (#PWR, #3V, ...) — the #FLG
    series and any prefix can be included via --prefixes.
  - Sorts each series by symbol position, X then Y (mimics KiCad
    Annotate's default "sort by X position").
  - Renames to KiCad-native zero-prefix style: #PWR01 .. #PWR010 ...
  - Single-pass mapped replacement over exact quoted tokens, so
    overlapping old/new names (e.g. #PWR1 -> #PWR05 while #PWR05
    exists) cannot cascade.
  - Digit-less cache templates ("#PWR" in lib_symbols) are untouched.
  - Updates BOTH per-instance locations: (property "Reference" ...)
    and the (instances ... (reference ...)) block, because the same
    quoted token appears in each.

PRECONDITION: the project must be CLOSED in KiCad (GUI holds the file
in memory and will overwrite on save).

Verify afterwards (see docs/CONTEXT.md workflow):
  - diff vs baseline: exactly 2 lines per renamed symbol
  - grep duplicates: none
  - kicad-cli sch erc: violation count unchanged
  - netlist nets+components sections: byte-identical

Usage:
  python3 renumber_power_refs.py [--dry-run] [--prefixes '#PWR,#3V'] file.kicad_sch
"""
from __future__ import annotations

import argparse
import re
import sys
from pathlib import Path


def collect_records(text: str, prefixes: tuple[str, ...]) -> list[tuple[str, float, float]]:
    """Return (ref, x, y) for every instance symbol whose Reference matches a prefix."""
    pat = re.compile(
        r'\(property "Reference" "(' + "|".join(re.escape(p) for p in prefixes) + r')(\d+)"'
    )
    records: list[tuple[str, float, float]] = []
    # Top-level instance symbols serialize as "\n\t(symbol\n" followed by
    # lib_id and (at x y ...) at two tabs; cache entries differ and are skipped
    # because they carry no leading two-tab (at ...) in the same shape.
    for chunk in text.split("\n\t(symbol\n")[1:]:
        m_at = re.search(r"^\t\t\(at ([-\d.]+) ([-\d.]+)", chunk, re.M)
        m_ref = pat.search(chunk)
        if m_at and m_ref:
            records.append(
                (m_ref.group(1) + m_ref.group(2), float(m_at.group(1)), float(m_at.group(2)))
            )
    return records


def build_mapping(
    records: list[tuple[str, float, float]], prefixes: tuple[str, ...]
) -> dict[str, str]:
    mapping: dict[str, str] = {}
    for prefix in prefixes:
        series = sorted(
            (r for r in records if r[0].startswith(prefix)), key=lambda r: (r[1], r[2])
        )
        for i, (old, _x, _y) in enumerate(series, 1):
            new = f"{prefix}0{i}"  # KiCad-native: literal '0' + ordinal
            if old != new:
                mapping[old] = new
    return mapping


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("schematic", type=Path)
    ap.add_argument("--prefixes", default="#PWR,#3V", help="comma-separated ref prefixes")
    ap.add_argument("--dry-run", action="store_true", help="print mapping, write nothing")
    args = ap.parse_args()

    prefixes = tuple(p.strip() for p in args.prefixes.split(",") if p.strip())
    text = args.schematic.read_text()

    records = collect_records(text, prefixes)
    refs = [r[0] for r in records]
    if len(refs) != len(set(refs)):
        dupes = sorted({r for r in refs if refs.count(r) > 1})
        print(f"ERROR: duplicate source refs {dupes}; fix duplicates first", file=sys.stderr)
        return 2

    mapping = build_mapping(records, prefixes)
    print(f"symbols found: {len(records)}  renamed: {len(mapping)}")
    for old, new in sorted(mapping.items()):
        print(f"  {old:10} -> {new}")

    if args.dry_run or not mapping:
        return 0

    token = re.compile(r'"(' + "|".join(re.escape(p) for p in prefixes) + r')(\d+)"')
    new_text = token.sub(
        lambda m: '"' + mapping.get(m.group(1) + m.group(2), m.group(1) + m.group(2)) + '"',
        text,
    )
    args.schematic.write_text(new_text)
    print(f"wrote {args.schematic}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
