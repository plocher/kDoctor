"""Shared helpers for locating ERC/DRC findings: nearest-reference lookup
and a provisional worksheet zone-reference grid lookup.

Nearest-reference lookup is a straightforward Euclidean-distance nearest
neighbor among placed schematic symbols or PCB footprints, extracted
directly from the project file -- no approximation involved.

Zone-reference lookup is NOT the same confidence level. See
docs/FIELD-NOTES.md, "Report schematic locations via the worksheet zone
grid, not raw coordinates": the grid formula used here (page dimension
divided by zone count) was reverse-engineered from two known reference
points, not from KiCad's own source or documentation. Every zone
reference this module returns must be presented to a human as
provisional, not authoritative -- callers should label it as such
rather than implying it was computed the way KiCad itself computes it.
"""

from __future__ import annotations

import math
import re
from dataclasses import dataclass


@dataclass(frozen=True)
class PositionedRef:
    """A placed schematic symbol or PCB footprint's reference designator and position."""

    ref: str
    x: float
    y: float


def _scan_balanced_block(text: str, start: int) -> int | None:
    """Return the end index (exclusive) of the balanced s-expr block starting at `start`."""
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
    return None


def _iter_balanced_blocks(text: str, key: str) -> list[str]:
    """Return every top-level balanced s-expr block starting with literal `key`."""
    blocks: list[str] = []
    pos = 0
    while True:
        start = text.find(key, pos)
        if start < 0:
            break
        end = _scan_balanced_block(text, start)
        if end is None:
            break
        blocks.append(text[start:end])
        pos = end
    return blocks


def _iter_balanced_blocks_by_pattern(text: str, start_pattern: re.Pattern[str]) -> list[str]:
    """Return every top-level balanced s-expr block whose opening matches `start_pattern`.

    Needed for tags like `(symbol` where the next character may be a space
    or a newline depending on context (e.g. KiCad writes a placed schematic
    symbol instance as `(symbol\\n\\t(lib_id ...)`, not `(symbol (lib_id ...)`),
    so a literal substring key would silently match zero blocks.
    """
    blocks: list[str] = []
    pos = 0
    while True:
        match = start_pattern.search(text, pos)
        if match is None:
            break
        start = match.start()
        end = _scan_balanced_block(text, start)
        if end is None:
            break
        blocks.append(text[start:end])
        pos = end
    return blocks


def _strip_balanced_block(text: str, key: str) -> str:
    """Remove the first top-level balanced s-expr block starting with `key`, if present."""
    start = text.find(key)
    if start < 0:
        return text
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
                return text[:start] + text[i + 1 :]
        i += 1
    return text


def extract_schematic_refs(sch_text: str) -> list[PositionedRef]:
    """Extract (RefDes, x, y) for every placed symbol instance in a .kicad_sch.

    Strips the `lib_symbols` cache section first -- its nested `(symbol
    ...)` blocks are library definitions, not placed instances, and would
    otherwise be misread as extra (usually placeholder-refdes) components.

    Limitation: positions are read as-is from each symbol's own `(at x y)`,
    which is correct for a flat single-sheet schematic but does not apply
    any hierarchical-sheet offset for nested sheets.
    """
    body = _strip_balanced_block(sch_text, "(lib_symbols")
    refs: list[PositionedRef] = []
    for block in _iter_balanced_blocks_by_pattern(body, re.compile(r"\(symbol\s")):
        at_match = re.search(r"\(at\s+(-?[\d.]+)\s+(-?[\d.]+)", block)
        ref_match = re.search(r'\(property\s+"Reference"\s+"([^"]+)"', block)
        if at_match and ref_match:
            refs.append(
                PositionedRef(ref_match.group(1), float(at_match.group(1)), float(at_match.group(2)))
            )
    return refs


def extract_pcb_refs(pcb_text: str) -> list[PositionedRef]:
    """Extract (RefDes, x, y) for every placed footprint in a .kicad_pcb."""
    refs: list[PositionedRef] = []
    for block in _iter_balanced_blocks(pcb_text, '(footprint "'):
        at_match = re.search(r"\(at\s+(-?[\d.]+)\s+(-?[\d.]+)", block)
        ref_match = re.search(r'\(property\s+"Reference"\s+"([^"]+)"', block)
        if at_match and ref_match:
            refs.append(
                PositionedRef(ref_match.group(1), float(at_match.group(1)), float(at_match.group(2)))
            )
    return refs


def nearest_ref(x: float, y: float, refs: list[PositionedRef]) -> tuple[str, float] | None:
    """Return (ref, distance_mm) of the closest known reference to (x, y)."""
    best: tuple[str, float] | None = None
    for ref in refs:
        distance = math.hypot(ref.x - x, ref.y - y)
        if best is None or distance < best[1]:
            best = (ref.ref, distance)
    return best


# US Letter, landscape orientation, in mm -- this project's paper convention
# (see docs/FIELD-NOTES.md, "Only known companies get worksheet/paper
# conventions checked": paper size must be USLetter).
USLETTER_LANDSCAPE_WIDTH_MM = 279.4
USLETTER_LANDSCAPE_HEIGHT_MM = 215.9

# Reverse-engineered from two known reference points; NOT confirmed
# against KiCad's own algorithm. See module docstring.
DEFAULT_ZONE_COLUMNS = 5
DEFAULT_ZONE_ROWS = 4


def provisional_zone_reference(
    x_mm: float,
    y_mm: float,
    page_width_mm: float = USLETTER_LANDSCAPE_WIDTH_MM,
    page_height_mm: float = USLETTER_LANDSCAPE_HEIGHT_MM,
    columns: int = DEFAULT_ZONE_COLUMNS,
    rows: int = DEFAULT_ZONE_ROWS,
) -> str:
    """Return a provisional worksheet zone reference like 'B4' for a page position.

    UNVERIFIED against KiCad's own source/documented algorithm -- fit only
    to two human-provided reference points. Callers must present this as
    provisional, not authoritative (see module docstring).
    """
    col_width = page_width_mm / columns
    row_height = page_height_mm / rows
    col_index = min(max(int(x_mm // col_width), 0), columns - 1)
    row_index = min(max(int(y_mm // row_height), 0), rows - 1)
    return f"{chr(ord('A') + row_index)}{col_index + 1}"
