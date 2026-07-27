#!/usr/bin/env python3
"""Run and summarize KiCad ERC/DRC JSON reports.

Provenance: the ad-hoc summarizer used throughout the founding session
(2026-07-02/03), consolidated. Groups violations by (type, severity,
excluded), prints active non-library findings verbatim, and flags
exclusion-hygiene problems (uncommented exclusions).

Each item's raw position is annotated with the nearest known RefDes (a
direct distance computation against symbols/footprints extracted from the
same project file) -- this is what makes an ownerless item like a via or
bare track locatable without a RefDes of its own. For `sch` mode only, a
*provisional* worksheet zone reference (e.g. "B4") is also shown; see
services.location_service's module docstring for why that one is labeled
provisional rather than authoritative.

Excluded violations with a non-empty comment are reported separately, in
a "benign/acknowledged" section, rather than being silently folded into
the counts table or mixed in with active findings -- an exclusion with a
rationale is a reviewed, accepted state, not the same thing as an active
finding or an exclusion-hygiene problem.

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
from dataclasses import dataclass
from pathlib import Path

from services.location_service import (
    PositionedRef,
    extract_pcb_refs,
    extract_schematic_refs,
    nearest_ref,
    provisional_zone_reference,
)

MACOS_KICAD_CLI = "/Applications/KiCad/KiCad.app/Contents/MacOS/kicad-cli"


@dataclass
class BenignFinding:
    """An excluded violation with a non-empty rationale comment."""

    label: str
    vtype: str
    description: str
    items: str
    comment: str


def find_kicad_cli(override: str | None) -> str:
    if override:
        return override
    found = shutil.which("kicad-cli")
    if found:
        return found
    if Path(MACOS_KICAD_CLI).exists():
        return MACOS_KICAD_CLI
    sys.exit("kicad-cli not found; pass --kicad-cli")


def _describe_item(
    item: dict, refs: list[PositionedRef] | None = None, show_zone: bool = False
) -> str:
    """Format one violation/unconnected/parity item with its board position.

    kicad-cli's JSON already carries an (x, y) position per item -- surfacing
    it, the nearest known RefDes (for items like vias/tracks with no RefDes
    of their own), and (sch mode only) a provisional zone reference is what
    makes a finding locatable on the sheet/board instead of just named.
    """
    desc = item.get("description", "")
    pos = item.get("pos")
    if not (pos and "x" in pos and "y" in pos):
        return desc
    x, y = pos["x"], pos["y"]
    parts = [f"{desc} @ ({x:.3f}, {y:.3f})"]
    if refs:
        nearest = nearest_ref(x, y, refs)
        if nearest:
            ref, distance = nearest
            parts.append(f"near {ref} ({distance:.2f}mm)")
    if show_zone:
        parts.append(f"provisional zone {provisional_zone_reference(x, y)}")
    return " ".join(parts)


def summarize_violations(
    violations: list[dict],
    label: str,
    refs: list[PositionedRef] | None = None,
    show_zone: bool = False,
    active_prefix: str | None = None,
) -> tuple[Counter, list[BenignFinding]]:
    """Classify a list of kicad-cli finding dicts into counts + benign findings.

    Shared across `violations` and `unconnected_items` -- both carry the same
    shape (`type`, `excluded`, `comment`, `description`, `items`), so the
    same excluded/hygiene/benign handling applies to both. `unconnected_items`
    used to be printed via a separate loop that never checked `excluded` at
    all, which meant an excluded-without-comment unconnected item silently
    produced no HYGIENE signal -- fixed by routing both through here.
    """
    counts: Counter = Counter()
    benign: list[BenignFinding] = []
    prefix = active_prefix if active_prefix is not None else f"ACTIVE {label}"
    for v in violations:
        status = "EXCLUDED" if v.get("excluded") else (v.get("severity") or "?")
        counts[(v["type"], status)] += 1
        items = "; ".join(_describe_item(i, refs, show_zone) for i in v.get("items", []))
        if not v.get("excluded") and v["type"] not in (
            "lib_symbol_issues",
            "lib_symbol_mismatch",
        ):
            print(f"  {prefix}: {v['type']} :: {v.get('description','')} :: {items}")
        if v.get("excluded"):
            comment = (v.get("comment") or "").strip()
            if comment:
                benign.append(
                    BenignFinding(label, v["type"], v.get("description", ""), items, comment)
                )
            else:
                print(f"  HYGIENE: excluded {v['type']} has no comment")
    return counts, benign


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

    # Extract nearby-RefDes candidates from the same file being checked, so
    # ownerless items (vias, bare tracks) can be reported as "near J6"
    # instead of just a raw, unfamiliar coordinate pair.
    file_text = args.file.read_text(encoding="utf-8")
    if args.mode == "sch":
        refs = extract_schematic_refs(file_text)
    else:
        refs = extract_pcb_refs(file_text)
    show_zone = args.mode == "sch"

    d = json.loads(out.read_text())
    counts: Counter = Counter()
    all_benign: list[BenignFinding] = []
    if args.mode == "sch":
        for sheet in d.get("sheets", []):
            sheet_counts, sheet_benign = summarize_violations(
                sheet.get("violations", []), "ERC", refs, show_zone
            )
            counts += sheet_counts
            all_benign.extend(sheet_benign)
    else:
        drc_counts, drc_benign = summarize_violations(d.get("violations", []), "DRC", refs)
        counts += drc_counts
        all_benign.extend(drc_benign)
        unconnected = d.get("unconnected_items", [])
        parity = d.get("schematic_parity", [])
        print(f"unconnected items: {len(unconnected)}")
        unconnected_counts, unconnected_benign = summarize_violations(
            unconnected, "DRC", refs, active_prefix="UNCONNECTED"
        )
        counts += unconnected_counts
        all_benign.extend(unconnected_benign)
        print(f"parity issues: {len(parity)}")
        for v in parity:
            items = " | ".join(_describe_item(i, refs) for i in v.get("items", []))
            print(f"  PARITY: {v['type']} :: {v.get('description','')} :: {items}")

    if all_benign:
        print("--- benign/acknowledged (excluded with rationale) ---")
        for b in all_benign:
            print(f"  {b.label}: {b.vtype} :: {b.description} :: {b.items} :: \"{b.comment}\"")

    print("--- counts by (type, status) ---")
    for (vtype, status), n in sorted(counts.items()):
        print(f"  {vtype:32} {status:10} x{n}")
    print("total:", sum(counts.values()))
    out.unlink(missing_ok=True)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
