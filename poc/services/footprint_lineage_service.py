"""Service primitives for PCB footprint lineage vs. footprint library masters.

This is a footprint-domain counterpart to `services.symbol_lineage_service`,
but the comparison shape differs meaningfully from the schematic-symbol case:

- Schematics keep a shared `lib_symbols` cache and a symbol reference is
  either untouched or a full local override. PCB footprints have no such
  cache: every placed footprint in a `.kicad_pcb` is *always* a fully
  expanded standalone copy, so "drift" here means "the placed copy's
  geometry no longer matches what the library master currently defines" --
  much closer to a live diff than a provenance check.
- Reference/Value/Datasheet/Description properties on a placed footprint
  are schematic-driven (populated from the symbol at netlist import/update)
  and are *expected* to differ from the library master's placeholder
  values (e.g. "REF**"). They are intentionally excluded from comparison.
- KiCad's `dimension` (and nested `gr_text`) objects store *board-absolute*
  coordinates even when nested inside a footprint block, unlike pads and
  drawing primitives (fp_line/fp_rect/fp_circle/fp_arc/fp_poly), which are
  stored in the footprint's own local, unrotated frame. Comparing
  dimensions naively would falsely flag drift on every placement that
  isn't at the origin. They are intentionally excluded from comparison.
- Only native KiCad `.pretty` libraries (directories of `.kicad_mod`
  files) are supported. Eagle-format footprint libraries (`.lbr`, XML) are
  reported as an unsupported format rather than silently treated as
  "missing" -- prototype scope, not yet implemented.
"""

from __future__ import annotations

import re
from dataclasses import dataclass
from enum import Enum
from pathlib import Path


class FootprintLineageState(str, Enum):
    """Lineage classification for a placed footprint relative to its library master."""

    MATCHES_PARENT = "matches_parent"
    DRIFTED_LOCAL_COPY = "drifted_local_copy"
    UNRESOLVED_LIBRARY = "unresolved_library"
    MISSING_LOCAL_OR_PARENT = "missing_local_or_parent"


@dataclass(frozen=True)
class FootprintLineageRecord:
    """Lineage details for one placed footprint vs. its library master."""

    fq_name: str
    lib_name: str
    footprint_name: str
    state: FootprintLineageState
    reason: str
    diff_summary: str


def _extract_footprint_block(text: str, name: str) -> str | None:
    key = f'(footprint "{name}"'
    start = text.find(key)
    if start < 0:
        return None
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
                return text[start : i + 1]
        i += 1
    return None


def _iter_balanced_blocks(text: str, key: str) -> list[str]:
    """Return every top-level balanced s-expr block starting with `key`.

    Assumes blocks matching `key` never nest inside one another (true for
    pads and drawing primitives within a KiCad footprint block).
    """
    blocks: list[str] = []
    pos = 0
    while True:
        start = text.find(key, pos)
        if start < 0:
            break
        depth = 0
        i = start
        begun = False
        end: int | None = None
        while i < len(text):
            c = text[i]
            if c == "(":
                depth += 1
                begun = True
            elif c == ")":
                depth -= 1
                if begun and depth == 0:
                    end = i + 1
                    break
            i += 1
        if end is None:
            break
        blocks.append(text[start:end])
        pos = end
    return blocks


def _normalize_ws(text: str) -> str:
    return re.sub(r"\s+", "", text)


def _strip_uuids(text: str) -> str:
    return re.sub(r'\(uuid "[^"]*"\)', "", text)


def _strip_pad_instance_fields(text: str) -> str:
    """Strip netlist/placement-only clauses that never appear in a library master pad."""
    text = re.sub(r'\(net(?:\s+\d+)?\s+"[^"]*"\)', "", text)
    text = re.sub(r'\(pinfunction\s+"[^"]*"\)', "", text)
    text = re.sub(r'\(pintype\s+"[^"]*"\)', "", text)
    text = re.sub(r"\(remove_unused_layers\s+\w+\)", "", text)
    return text


_AT_RE = re.compile(r"\(at\s+(-?[\d.]+)\s+(-?[\d.]+)(?:\s+(-?[\d.]+))?\)")


def _extract_placement_angle(block: str) -> float:
    """Return a footprint's own placement rotation from its top-level `(at ...)` clause.

    Relies on the top-level placement `(at x y [angle])` being the first `(at
    ...)` occurrence in the block, ahead of any pad/graphic `(at ...)`, which
    holds for KiCad's canonical field ordering (layer, uuid, at, then
    properties/pads/graphics).
    """
    match = _AT_RE.search(block)
    if not match or not match.group(3):
        return 0.0
    return float(match.group(3))


def _normalize_pad_angle(pad_block: str, placement_angle: float) -> str:
    """Undo a footprint's placement rotation baked into a pad's own angle field.

    KiCad composes a placed footprint's overall rotation into each pad's
    `(at x y angle)` angle component (leaving x/y in the footprint's local
    frame untouched), so a pad's raw angle is not directly comparable to its
    library master's angle unless the placement rotation is subtracted back
    out first. Drawing primitives (fp_line/fp_rect/etc.) do not exhibit this
    -- their start/end points stay in the local frame with no baked-in
    rotation -- so this normalization is pad-specific.
    """

    def repl(match: re.Match[str]) -> str:
        angle_str = match.group(3)
        pad_angle = float(angle_str) if angle_str else 0.0
        normalized = (pad_angle - placement_angle) % 360
        if abs(normalized - round(normalized)) < 1e-9:
            normalized = round(normalized)
        if normalized == 0:
            return f"(at {match.group(1)} {match.group(2)})"
        return f"(at {match.group(1)} {match.group(2)} {normalized})"

    return _AT_RE.sub(repl, pad_block, count=1)


def _normalized_pad_signatures(block: str, placement_angle: float = 0.0) -> list[str]:
    signatures = []
    for pad_block in _iter_balanced_blocks(block, "(pad "):
        cleaned = _strip_pad_instance_fields(_strip_uuids(pad_block))
        cleaned = _normalize_pad_angle(cleaned, placement_angle)
        signatures.append(_normalize_ws(cleaned))
    return sorted(signatures)


_GRAPHIC_KEYS = ("(fp_line", "(fp_rect", "(fp_circle", "(fp_arc", "(fp_poly")


def _normalize_fill_synonyms(text: str) -> str:
    """Normalize KiCad fill-keyword synonyms that mean the same thing.

    KiCad has written `(fill none)` and `(fill no)` for "no fill" across
    different versions/import paths -- textually different, functionally
    identical (KiCad itself treats them as equivalent; DRC's own
    `lib_footprint_mismatch` does not flag this difference). Comparing the
    raw text naively produces a false drift finding for this class of
    difference alone.
    """
    return re.sub(r"\(fill\s+none\)", "(fill no)", text)


def _normalized_graphic_signatures(block: str) -> list[str]:
    """Signatures for footprint-local-frame drawing primitives.

    Deliberately excludes `dimension`/`gr_text` -- see module docstring.
    """
    signatures: list[str] = []
    for key in _GRAPHIC_KEYS:
        for graphic_block in _iter_balanced_blocks(block, key):
            cleaned = _normalize_fill_synonyms(_strip_uuids(graphic_block))
            signatures.append(_normalize_ws(cleaned))
    return sorted(signatures)


def _extract_top_attr(block: str) -> frozenset[str]:
    match = re.search(r"\(attr\s+([^)]*)\)", block)
    if not match:
        return frozenset()
    return frozenset(match.group(1).split())


def _expand_kicad_variables(uri: str) -> str:
    """Expand KiCad environment variables in a URI string (KiCad 10 defaults)."""
    import os

    kicad_defaults = {
        "KICAD10_SYMBOL_DIR": "/Applications/KiCad/KiCad.app/Contents/SharedSupport/symbols",
        "KICAD10_FOOTPRINT_DIR": "/Applications/KiCad/KiCad.app/Contents/SharedSupport/footprints",
        "KICAD10_3DMODEL_DIR": "/Applications/KiCad/KiCad.app/Contents/SharedSupport/3dmodels",
        "KICAD10_TEMPLATE_DIR": "/Applications/KiCad/KiCad.app/Contents/SharedSupport/template",
    }
    result = uri
    for var_name, default_value in kicad_defaults.items():
        var_pattern = f"${{{var_name}}}"
        if var_pattern in result:
            resolved = os.environ.get(var_name, default_value)
            result = result.replace(var_pattern, resolved)
    return result


def _parse_fp_lib_table(
    path: Path, _visited: set[Path] | None = None
) -> dict[str, tuple[str, Path]]:
    """Parse a KiCad fp-lib-table, recursively following nested Table entries.

    Returns a mapping of library name -> (lib_type, resolved_path). For
    `type="KiCad"` entries, `resolved_path` is the `.pretty` *directory*
    (one file per footprint, unlike sym-lib-table's single-file libraries).
    """
    if _visited is None:
        _visited = set()
    resolved_path = path.resolve()
    if resolved_path in _visited:
        return {}
    _visited.add(resolved_path)
    if not path.exists():
        return {}

    text = path.read_text(encoding="utf-8")
    out: dict[str, tuple[str, Path]] = {}
    for match in re.finditer(
        r'\(lib \(name "([^"]+)"\) \(type "([^"]+)"\) \(uri "([^"]+)"\)', text
    ):
        lib_name, lib_type, lib_uri = match.group(1), match.group(2), match.group(3)
        expanded_uri = _expand_kicad_variables(lib_uri)
        lib_path = Path(expanded_uri)
        if not lib_path.is_absolute():
            lib_path = (path.parent / lib_path).resolve()
        if lib_type == "Table":
            out.update(_parse_fp_lib_table(lib_path, _visited))
        else:
            out[lib_name] = (lib_type, lib_path)
    return out


def _iter_placed_fq_footprints(pcb_text: str) -> list[str]:
    names = re.findall(r'\(footprint "([^"]+:[^"]+)"', pcb_text)
    seen: set[str] = set()
    ordered: list[str] = []
    for name in names:
        if name in seen:
            continue
        seen.add(name)
        ordered.append(name)
    return ordered


class FootprintLineageService:
    """Analyze placed PCB footprints against their footprint-library masters."""

    def __init__(self, pcb_path: Path, fp_lib_table_path: Path) -> None:
        self.pcb_path = pcb_path
        self.fp_lib_table_path = fp_lib_table_path

    def list_placed_fq_footprints(self) -> list[str]:
        """Return unique placed footprints named in `Lib:Name` form."""
        pcb_text = self.pcb_path.read_text(encoding="utf-8")
        return _iter_placed_fq_footprints(pcb_text)

    def classify_footprint(self, fq_name: str) -> FootprintLineageRecord:
        """Classify one placed footprint against its library master, with evidence."""
        lib_name, footprint_name = fq_name.split(":", 1)
        lib_map = _parse_fp_lib_table(self.fp_lib_table_path)
        entry = lib_map.get(lib_name)
        if entry is None:
            return FootprintLineageRecord(
                fq_name=fq_name,
                lib_name=lib_name,
                footprint_name=footprint_name,
                state=FootprintLineageState.UNRESOLVED_LIBRARY,
                reason=f"library '{lib_name}' not resolvable from fp-lib-table",
                diff_summary="",
            )

        lib_type, lib_path = entry
        if lib_type != "KiCad":
            return FootprintLineageRecord(
                fq_name=fq_name,
                lib_name=lib_name,
                footprint_name=footprint_name,
                state=FootprintLineageState.UNRESOLVED_LIBRARY,
                reason=(
                    f"library '{lib_name}' uses unsupported format '{lib_type}' "
                    "(only native KiCad .pretty libraries are supported)"
                ),
                diff_summary="",
            )
        if not lib_path.is_dir():
            return FootprintLineageRecord(
                fq_name=fq_name,
                lib_name=lib_name,
                footprint_name=footprint_name,
                state=FootprintLineageState.UNRESOLVED_LIBRARY,
                reason=f"library '{lib_name}' path is not a .pretty directory: {lib_path}",
                diff_summary="",
            )

        master_file = lib_path / f"{footprint_name}.kicad_mod"
        if not master_file.exists():
            return FootprintLineageRecord(
                fq_name=fq_name,
                lib_name=lib_name,
                footprint_name=footprint_name,
                state=FootprintLineageState.MISSING_LOCAL_OR_PARENT,
                reason=f"footprint file not found in library: {master_file}",
                diff_summary="",
            )

        pcb_text = self.pcb_path.read_text(encoding="utf-8")
        placed_block = _extract_footprint_block(pcb_text, fq_name)
        master_text = master_file.read_text(encoding="utf-8")
        master_block = _extract_footprint_block(master_text, footprint_name)
        if placed_block is None or master_block is None:
            return FootprintLineageRecord(
                fq_name=fq_name,
                lib_name=lib_name,
                footprint_name=footprint_name,
                state=FootprintLineageState.MISSING_LOCAL_OR_PARENT,
                reason="footprint block missing in pcb or library",
                diff_summary="",
            )

        placement_angle = _extract_placement_angle(placed_block)
        placed_pads = _normalized_pad_signatures(placed_block, placement_angle)
        master_pads = _normalized_pad_signatures(master_block)
        placed_graphics = _normalized_graphic_signatures(placed_block)
        master_graphics = _normalized_graphic_signatures(master_block)
        placed_attrs = _extract_top_attr(placed_block)
        master_attrs = _extract_top_attr(master_block)

        diffs: list[str] = []
        if placed_pads != master_pads:
            diffs.append(f"pads differ (pcb={len(placed_pads)}, library={len(master_pads)})")
        if placed_graphics != master_graphics:
            diffs.append(
                f"graphics differ (pcb={len(placed_graphics)}, library={len(master_graphics)})"
            )
        only_on_pcb = sorted(placed_attrs - master_attrs)
        only_in_library = sorted(master_attrs - placed_attrs)
        if only_on_pcb or only_in_library:
            diffs.append(
                f"attrs differ (only_on_pcb={only_on_pcb}, only_in_library={only_in_library})"
            )

        if not diffs:
            return FootprintLineageRecord(
                fq_name=fq_name,
                lib_name=lib_name,
                footprint_name=footprint_name,
                state=FootprintLineageState.MATCHES_PARENT,
                reason="placed footprint matches library master (pads, graphics, attrs)",
                diff_summary="",
            )

        return FootprintLineageRecord(
            fq_name=fq_name,
            lib_name=lib_name,
            footprint_name=footprint_name,
            state=FootprintLineageState.DRIFTED_LOCAL_COPY,
            reason="placed footprint differs from library master",
            diff_summary="; ".join(diffs),
        )

    def classify_footprints(self, fq_names: list[str]) -> list[FootprintLineageRecord]:
        """Classify multiple placed footprints and return one record per footprint."""
        return [self.classify_footprint(name) for name in fq_names]
