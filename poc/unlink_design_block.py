#!/usr/bin/env python3
"""Unlink a placed design-block group from its library, in place.

Removes a `(group ...)` block's KiCad Design Block linkage without touching
member geometry: the entire `(group "<name>" (uuid ...) (lib_id ...)
(members ...))` block is deleted from the schematic. Member symbols/wires
are defined elsewhere in the file by their own UUIDs and are left
completely untouched -- this only removes the group wrapper, so KiCad no
longer treats the placed content as a design-block instance (or as a group
at all; no residual plain group is left behind, matching Step-05's
decision that there's no value in re-grouping afterward).

Provenance: built from empirical evidence of KiCad 10's own Ungroup
operation (Step-05 pathfinding, 2026-07-24) -- diffed a human-performed
GUI Ungroup (removing cpNode-IOX-broken's "Power Supply" design block)
against its pre-change file to confirm the exact transformation before
writing this fixer. That diff also surfaced an unrelated, incidental
KiCad behavior: a pre-existing duplicate `IOX_Plugin_Footprint` group
(byte-identical uuid/lib_id/members) got silently collapsed and
renumbered by KiCad's own save path. This tool deliberately does not
replicate that kind of incidental bookkeeping fixup -- it only removes
the one group block it's told to target.

Usage:
  python3 unlink_design_block.py <schematic.kicad_sch> --uuid <group-uuid> [--dry-run]
  python3 unlink_design_block.py <schematic.kicad_sch> --name "Power Supply" [--dry-run]
"""
from __future__ import annotations

import argparse
import re
import sys
from dataclasses import dataclass
from pathlib import Path


@dataclass(frozen=True)
class GroupBlock:
    """Location and metadata for one `(group ...)` block found in a schematic."""

    name: str
    uuid: str
    lib_id: str
    member_uuids: tuple[str, ...]
    start: int
    end: int  # exclusive


def find_group_blocks(text: str) -> list[GroupBlock]:
    """Find every top-level `(group ...)` block in a schematic's raw text.

    Returns each block's name, uuid, lib_id, member UUIDs, and character
    offsets (for later removal). Does not modify ``text``.
    """
    blocks: list[GroupBlock] = []
    search_start = 0
    while True:
        idx = text.find('(group "', search_start)
        if idx < 0:
            break
        end = _matching_paren_end(text, idx)
        blocks.append(_parse_group_block(text[idx:end], idx, end))
        search_start = end
    return blocks


def _matching_paren_end(text: str, start: int) -> int:
    """Return the exclusive end offset of the balanced-paren expression at ``start``."""
    depth = 0
    i = start
    begun = False
    while i < len(text):
        c = text[i]
        if c == "(":
            depth += 1
            begun = True
        elif c == ")":
            depth -= 1
            if begun and depth == 0:
                return i + 1
        i += 1
    raise ValueError(f"unbalanced parens starting at offset {start}")


def _parse_group_block(block_text: str, start: int, end: int) -> GroupBlock:
    """Parse name/uuid/lib_id/member UUIDs out of one `(group ...)` block's text."""
    name_m = re.search(r'\(group "([^"]*)"', block_text)
    uuid_m = re.search(r'\(uuid "([^"]*)"', block_text)
    lib_id_m = re.search(r'\(lib_id "([^"]*)"', block_text)
    members: tuple[str, ...] = ()
    if "(members" in block_text:
        members_text = block_text.split("(members", 1)[1]
        members = tuple(re.findall(r'"([0-9a-fA-F-]{36})"', members_text))
    return GroupBlock(
        name=name_m.group(1) if name_m else "",
        uuid=uuid_m.group(1) if uuid_m else "",
        lib_id=lib_id_m.group(1) if lib_id_m else "",
        member_uuids=members,
        start=start,
        end=end,
    )


def unlink_group(text: str, target: GroupBlock) -> str:
    """Remove one `(group ...)` block's text span, leaving members untouched.

    Trims exactly one preceding newline+indent run so the removal doesn't
    leave a blank line behind in the surrounding file.
    """
    start = target.start
    line_start = text.rfind("\n", 0, start)
    prefix_ws = text[line_start + 1 : start]
    if prefix_ws.strip() == "":
        start = line_start + 1
    return text[:start] + text[target.end :]


def _find_project_lock_files(schematic_path: Path) -> list[Path]:
    """Return existing KiCad project lock files for this schematic's project dir."""
    project_dir = schematic_path.parent
    return [p for p in project_dir.glob("~*.kicad_pro.lck") if p.exists()]


def _assert_not_locked(schematic_path: Path) -> None:
    """Raise if the project appears open in KiCad (lock file present)."""
    locks = _find_project_lock_files(schematic_path)
    if locks:
        joined = ", ".join(str(p) for p in locks)
        raise RuntimeError(
            "project appears locked by KiCad; refusing to write while lock files exist: "
            f"{joined}"
        )


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("schematic", type=Path)
    ap.add_argument("--uuid", default=None, help="Target group's uuid (preferred, unambiguous)")
    ap.add_argument("--name", default=None, help="Target group's name (errors if ambiguous)")
    ap.add_argument("--dry-run", action="store_true", help="Show what would change, don't write")
    ap.add_argument("--output", type=Path, default=None, help="Write result here instead of in place")
    args = ap.parse_args()

    if not args.uuid and not args.name:
        sys.exit("must pass --uuid or --name")

    text = args.schematic.read_text()
    blocks = find_group_blocks(text)

    matches = [b for b in blocks if b.uuid == args.uuid] if args.uuid else [
        b for b in blocks if b.name == args.name
    ]

    if not matches:
        sys.exit(f"no matching group found (uuid={args.uuid!r} name={args.name!r})")
    if len(matches) > 1:
        sys.exit(
            f"{len(matches)} groups match name={args.name!r}; re-run with --uuid to disambiguate: "
            + ", ".join(f"{b.name}:{b.uuid}" for b in matches)
        )

    target = matches[0]
    print(
        f"Target: group {target.name!r} uuid={target.uuid} lib_id={target.lib_id!r} "
        f"({len(target.member_uuids)} members)"
    )

    # Sanity check: every member uuid should still exist elsewhere in the file
    # as a bare definition -- we're removing the group wrapper, not the content.
    remainder = text[: target.start] + text[target.end :]
    missing = [m for m in target.member_uuids if f'"{m}"' not in remainder]
    if missing:
        sys.exit(
            f"refusing to unlink: {len(missing)} member uuid(s) not found elsewhere in "
            "file (would be data loss, not just an unlink): " + ", ".join(missing[:5])
        )

    if args.dry_run:
        print("Dry run: would remove group block, leaving all member content in place.")
        return 0

    _assert_not_locked(args.schematic)
    new_text = unlink_group(text, target)
    out_path = args.output or args.schematic
    out_path.write_text(new_text)
    print(
        f"Removed group {target.name!r} ({target.uuid}); {len(target.member_uuids)} "
        f"member symbols left untouched. Wrote {out_path}."
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
