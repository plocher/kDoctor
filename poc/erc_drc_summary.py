#!/usr/bin/env python3
"""Run and summarize KiCad ERC/DRC JSON reports.

Provenance: the ad-hoc summarizer used throughout the founding session
(2026-07-02/03), consolidated. Groups violations by (type, severity,
excluded), prints active non-library findings verbatim, and flags
exclusion-hygiene problems (uncommented exclusions).

Requires kicad-cli (KiCad 9/10). macOS default path is probed; use
--kicad-cli to override.

Usage:
  python3 erc_drc_summary.py sch  path/to/project.kicad_sch
  python3 erc_drc_summary.py drc  path/to/project.kicad_pcb [--parity]
"""
from __future__ import annotations

import argparse
import json
import shutil
import subprocess
import sys
import tempfile
from collections import Counter
from pathlib import Path

MACOS_KICAD_CLI = "/Applications/KiCad/KiCad.app/Contents/MacOS/kicad-cli"


def find_kicad_cli(override: str | None) -> str:
    if override:
        return override
    found = shutil.which("kicad-cli")
    if found:
        return found
    if Path(MACOS_KICAD_CLI).exists():
        return MACOS_KICAD_CLI
    sys.exit("kicad-cli not found; pass --kicad-cli")


def _describe_item(item: dict) -> str:
    """Format one violation/unconnected/parity item with its board position.

    kicad-cli's JSON already carries an (x, y) position per item -- surfacing
    it (and, where present in the description, the owning RefDes) is what
    makes a finding locatable on the board instead of just named.
    """
    desc = item.get("description", "")
    pos = item.get("pos")
    if pos and "x" in pos and "y" in pos:
        return f"{desc} @ ({pos['x']:.3f}, {pos['y']:.3f})"
    return desc


def summarize_violations(violations: list[dict], label: str) -> Counter:
    counts: Counter = Counter()
    for v in violations:
        status = "EXCLUDED" if v.get("excluded") else (v.get("severity") or "?")
        counts[(v["type"], status)] += 1
        if not v.get("excluded") and v["type"] not in (
            "lib_symbol_issues",
            "lib_symbol_mismatch",
        ):
            items = "; ".join(_describe_item(i) for i in v.get("items", []))
            print(f"  ACTIVE {label}: {v['type']} :: {v.get('description','')} :: {items}")
        if v.get("excluded") and not (v.get("comment") or "").strip():
            print(f"  HYGIENE: excluded {v['type']} has no comment")
    return counts


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("mode", choices=("sch", "drc"))
    ap.add_argument("file", type=Path)
    ap.add_argument("--parity", action="store_true", help="DRC: include schematic parity")
    ap.add_argument("--kicad-cli", default=None)
    args = ap.parse_args()

    cli = find_kicad_cli(args.kicad_cli)
    out = Path(tempfile.mkstemp(suffix=".json")[1])
    if args.mode == "sch":
        cmd = [cli, "sch", "erc", "--output", str(out), "--format", "json",
               "--severity-all", str(args.file)]
    else:
        cmd = [cli, "pcb", "drc", "--output", str(out), "--format", "json",
               "--severity-all", str(args.file)]
        if args.parity:
            cmd.insert(-1, "--schematic-parity")
    subprocess.run(cmd, check=True, capture_output=True, text=True)

    d = json.loads(out.read_text())
    counts: Counter = Counter()
    if args.mode == "sch":
        for sheet in d.get("sheets", []):
            counts += summarize_violations(sheet.get("violations", []), "ERC")
    else:
        counts += summarize_violations(d.get("violations", []), "DRC")
        unconnected = d.get("unconnected_items", [])
        parity = d.get("schematic_parity", [])
        print(f"unconnected items: {len(unconnected)}")
        for v in unconnected:
            items = " | ".join(_describe_item(i) for i in v.get("items", []))
            print(f"  UNCONNECTED: {v.get('description','')} :: {items}")
        print(f"parity issues: {len(parity)}")
        for v in parity:
            items = " | ".join(_describe_item(i) for i in v.get("items", []))
            print(f"  PARITY: {v['type']} :: {v.get('description','')} :: {items}")

    print("--- counts by (type, status) ---")
    for (vtype, status), n in sorted(counts.items()):
        print(f"  {vtype:32} {status:10} x{n}")
    print("total:", sum(counts.values()))
    out.unlink(missing_ok=True)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
