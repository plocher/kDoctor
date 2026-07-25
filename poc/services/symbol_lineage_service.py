"""Service primitives for schematic symbol lineage and parent-library updates.

This module defines an explicit API surface for:
- identifying symbol lineage relationships (schematic-vs-parent state)
- producing drift findings with evidence
- applying parent-library updates through named backends

Operational definition used here:
- A symbol is in drift state when schematic embedded content differs from
  current parent library content (`sym != lib`) for any reason.
- Drift is state-based (present comparison), not provenance-based.

Current backend support:
- `sexpr_replace`: deterministic schematic S-expression block replacement.
  This is a fallback backend when KiCad API/CLI operations are unavailable.
"""

from __future__ import annotations

import re
from dataclasses import dataclass
from enum import Enum
from pathlib import Path


class SymbolUpdateBackend(str, Enum):
    """Available implementation backends for symbol update operations."""

    SEXP_REPLACE = "sexpr_replace"


class SymbolLineageState(str, Enum):
    """Lineage classification for a schematic symbol relative to its parent library symbol."""

    MATCHES_PARENT = "matches_parent"
    DRIFTED_LOCAL_COPY = "drifted_local_copy"
    UNRESOLVED_LIBRARY = "unresolved_library"
    MISSING_LOCAL_OR_PARENT = "missing_local_or_parent"


@dataclass(frozen=True)
class SymbolLineageRecord:
    """Lineage details for a symbol reference in schematic `lib_symbols`."""

    fq_name: str
    lib_name: str
    symbol_name: str
    state: SymbolLineageState
    reason: str
    pin_diff: str


@dataclass(frozen=True)
class SymbolUpdateResult:
    """Result object for a requested symbol update operation."""

    backend: SymbolUpdateBackend
    requested_symbols: list[str]
    updated_symbols: list[str]
    dry_run: bool


@dataclass(frozen=True)
class SymbolDeepDiff:
    """Structured deep diff details between local symbol copy and parent symbol."""

    fq_name: str
    local_pin_count: int
    parent_pin_count: int
    changed_pin_types: list[str]
    missing_parent_pins: list[str]
    extra_local_pins: list[str]
    changed_properties: list[str]


def _extract_named_symbol_block(text: str, symbol_name: str) -> str | None:
    key = f'(symbol "{symbol_name}"'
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


def _extract_lib_symbols_section(sch_text: str) -> str | None:
    key = "(lib_symbols"
    start = sch_text.find(key)
    if start < 0:
        return None
    depth = 0
    i = start
    begun = False
    while i < len(sch_text):
        c = sch_text[i]
        if c == "(":
            depth += 1
            begun = True
        elif c == ")":
            depth -= 1
            if begun and depth == 0:
                return sch_text[start : i + 1]
        i += 1
    return None


def _normalize_ws(text: str) -> str:
    return re.sub(r"\s+", "", text)


def _extract_pin_kinds(block: str) -> list[tuple[str, str]]:
    out: list[tuple[str, str]] = []
    for match in re.finditer(
        r'\(pin\s+([^\s]+)\s+line\s*\n\s*\(at [^\n]+\)\s*\n(?:.*?\n)*?\s*\(number "([^"]+)"',
        block,
        re.MULTILINE,
    ):
        out.append((match.group(2), match.group(1)))
    return out


def _resolve_extends_block(lib_text: str, block: str, _visited: set[str] | None = None) -> str:
    """Resolve a KiCad `(extends "Base")` reference for pin/graphic purposes.

    A symbol using `extends` carries no pins or graphics of its own -- it
    only overrides properties (Value, Footprint, Description, etc.) and
    inherits everything else from the named base symbol, which must live in
    the same library file. Without following this, pin extraction on the
    derived symbol silently sees an empty properties-only block and reports
    zero pins, which reads as "library symbol is broken" rather than what it
    actually is: an unresolved inheritance reference. Follows chained
    `extends` (rare in practice) with a cycle guard.
    """
    match = re.search(r'\(extends "([^"]+)"\)', block)
    if not match:
        return block
    base_name = match.group(1)
    if _visited is None:
        _visited = set()
    if base_name in _visited:
        return block  # circular extends chain; bail out with what we have
    _visited.add(base_name)
    base_block = _extract_named_symbol_block(lib_text, base_name)
    if base_block is None:
        return block  # base symbol not found in this library; nothing to resolve
    return _resolve_extends_block(lib_text, base_block, _visited)


def _has_extends(block: str) -> bool:
    """Return True if a symbol block declares `(extends "Base")`.

    A schematic's embedded `lib_symbols` copy is always a fully expanded,
    standalone symbol (schematics do not support `extends`), while the
    library master for an `extends`-derived symbol is a short properties-only
    stub. Raw whole-block text comparison between those two forms can never
    match, even when there is no real drift, so callers must branch to a
    pins+properties comparison instead when this returns True.
    """
    return re.search(r'\(extends "[^"]+"\)', block) is not None


def _find_project_lock_files_for_schematic(schematic_path: Path) -> list[Path]:
    """Return probable KiCad project lock files relevant to a schematic path."""
    project_dir = schematic_path.parent
    stem = schematic_path.stem

    candidates: list[Path] = [
        project_dir / f"~{stem}.kicad_pro.lck",
        project_dir / f"~{stem}.pro.lck",
    ]

    # Also include any lock files in the same directory to be conservative.
    candidates.extend(project_dir.glob("~*.kicad_pro.lck"))
    candidates.extend(project_dir.glob("~*.pro.lck"))

    # De-dup while preserving order.
    seen: set[Path] = set()
    ordered: list[Path] = []
    for candidate in candidates:
        if candidate in seen:
            continue
        seen.add(candidate)
        ordered.append(candidate)
    return ordered


def _assert_project_not_locked(schematic_path: Path) -> None:
    lock_files = [path for path in _find_project_lock_files_for_schematic(schematic_path) if path.exists()]
    if lock_files:
        joined = ", ".join(str(path) for path in lock_files)
        raise RuntimeError(
            "project appears locked by KiCad; refusing schematic write while lock files exist: "
            f"{joined}"
        )


def _extract_properties(block: str) -> dict[str, str]:
    """Extract symbol property name/value pairs from a symbol block."""
    props: dict[str, str] = {}
    for match in re.finditer(r'\(property "([^"]+)" "([^"]*)"', block):
        props[match.group(1)] = match.group(2)
    return props


def _expand_kicad_variables(uri: str) -> str:
    """Expand KiCad environment variables in a URI string.
    
    Handles ${VAR_NAME} syntax. Known KiCad 10 variables:
    - KICAD10_SYMBOL_DIR: default symbol library location
    - KICAD10_FOOTPRINT_DIR: default footprint library location
    - KICAD10_3DMODEL_DIR: default 3D model location
    - KICAD10_TEMPLATE_DIR: default template location
    """
    import os
    
    # Map of KiCad variables to their typical macOS defaults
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
            # Try environment variable first, fall back to default
            resolved = os.environ.get(var_name, default_value)
            result = result.replace(var_pattern, resolved)
    
    return result


def _parse_sym_lib_table(path: Path, _visited: set[Path] | None = None) -> dict[str, Path]:
    """Parse a KiCad sym-lib-table file, recursively following nested Table entries.
    
    Args:
        path: Path to the sym-lib-table file to parse
        _visited: Internal parameter to prevent infinite recursion on circular references
    
    Returns:
        Dictionary mapping library names to resolved file paths
    """
    if _visited is None:
        _visited = set()
    
    # Prevent infinite recursion on circular table references
    resolved_path = path.resolve()
    if resolved_path in _visited:
        return {}
    _visited.add(resolved_path)
    
    if not path.exists():
        return {}
    
    text = path.read_text(encoding="utf-8")
    out: dict[str, Path] = {}
    
    # Pattern matches: (lib (name "...") (type "...") (uri "...") ...)
    # Captures: name, type, uri
    for match in re.finditer(
        r'\(lib \(name "([^"]+)"\) \(type "([^"]+)"\) \(uri "([^"]+)"\)',
        text,
    ):
        lib_name = match.group(1)
        lib_type = match.group(2)
        lib_uri = match.group(3)
        
        if lib_type == "Table":
            # Nested sym-lib-table reference — recursively parse it
            expanded_uri = _expand_kicad_variables(lib_uri)
            nested_table_path = Path(expanded_uri)
            
            # Make relative paths relative to the current table's directory
            if not nested_table_path.is_absolute():
                nested_table_path = (path.parent / nested_table_path).resolve()
            
            # Recursively merge nested table entries
            nested_libs = _parse_sym_lib_table(nested_table_path, _visited)
            out.update(nested_libs)
        else:
            # Regular library entry (KiCad, EAGLE, etc.)
            expanded_uri = _expand_kicad_variables(lib_uri)
            lib_path = Path(expanded_uri)
            
            # Make relative paths relative to the current table's directory
            if not lib_path.is_absolute():
                lib_path = (path.parent / lib_path).resolve()
            
            out[lib_name] = lib_path
    
    return out


def _iter_local_prefixed_symbols(sch_text: str) -> list[str]:
    libsec = _extract_lib_symbols_section(sch_text)
    if not libsec:
        return []
    names = re.findall(r'\(symbol "([^"]+:[^"]+)"', libsec)
    seen: set[str] = set()
    ordered: list[str] = []
    for name in names:
        if name in seen:
            continue
        seen.add(name)
        ordered.append(name)
    return ordered


def _build_parent_block_fq(parent_block: str, fq_name: str, symbol_name: str) -> str:
    return parent_block.replace(f'(symbol "{symbol_name}"', f'(symbol "{fq_name}"', 1)


def _restore_one_symbol_sexpr_replace(
    sch_text: str, fq_name: str, lib_map: dict[str, Path]
) -> str:
    lib_name, symbol_name = fq_name.split(":", 1)
    lib_path = lib_map[lib_name]
    local_block = _extract_named_symbol_block(sch_text, fq_name)
    parent_block = _extract_named_symbol_block(lib_path.read_text(encoding="utf-8"), symbol_name)
    if local_block is None or parent_block is None:
        raise ValueError(f"cannot restore {fq_name}: missing local or parent block")
    parent_block_fq = _build_parent_block_fq(parent_block, fq_name, symbol_name)
    return sch_text.replace(local_block, parent_block_fq, 1)


class SymbolLineageService:
    """Analyze and repair schematic local symbol overrides against parent libraries."""

    def __init__(self, schematic_path: Path, sym_lib_table_path: Path) -> None:
        self.schematic_path = schematic_path
        self.sym_lib_table_path = sym_lib_table_path

    def list_local_prefixed_symbols(self) -> list[str]:
        """Return unique schematic local symbols named in `Lib:Symbol` form."""
        sch_text = self.schematic_path.read_text(encoding="utf-8")
        return _iter_local_prefixed_symbols(sch_text)

    def classify_symbol(self, fq_name: str) -> SymbolLineageRecord:
        """Classify one symbol against its parent library symbol and include evidence."""
        lib_name, symbol_name = fq_name.split(":", 1)
        lib_map = _parse_sym_lib_table(self.sym_lib_table_path)
        lib_path = lib_map.get(lib_name)
        if not lib_path or not lib_path.exists():
            return SymbolLineageRecord(
                fq_name=fq_name,
                lib_name=lib_name,
                symbol_name=symbol_name,
                state=SymbolLineageState.UNRESOLVED_LIBRARY,
                reason=f"library '{lib_name}' not resolvable from sym-lib-table",
                pin_diff="",
            )

        sch_text = self.schematic_path.read_text(encoding="utf-8")
        local_block = _extract_named_symbol_block(sch_text, fq_name)
        parent_block = _extract_named_symbol_block(
            lib_path.read_text(encoding="utf-8"), symbol_name
        )
        if local_block is None or parent_block is None:
            return SymbolLineageRecord(
                fq_name=fq_name,
                lib_name=lib_name,
                symbol_name=symbol_name,
                state=SymbolLineageState.MISSING_LOCAL_OR_PARENT,
                reason="symbol block missing in schematic or library",
                pin_diff="",
            )

        parent_block_fq = _build_parent_block_fq(parent_block, fq_name, symbol_name)
        lib_text = lib_path.read_text(encoding="utf-8")

        if _has_extends(parent_block):
            # The library master is an `extends`-derived stub (properties
            # only, no pins/graphics). The schematic's embedded copy is
            # always fully expanded, so raw whole-block text can never match
            # even when there is no real drift. Compare on effective pins +
            # properties (inherited base merged with the stub's overrides)
            # instead of falling through to the misleading text diff below.
            resolved_parent_block = _resolve_extends_block(lib_text, parent_block_fq)
            local_pins_by_num = dict(_extract_pin_kinds(local_block))
            parent_pins_by_num = dict(_extract_pin_kinds(resolved_parent_block))
            local_props = _extract_properties(local_block)
            parent_props = {
                **_extract_properties(resolved_parent_block),
                **_extract_properties(parent_block_fq),
            }
            if local_pins_by_num == parent_pins_by_num and local_props == parent_props:
                return SymbolLineageRecord(
                    fq_name=fq_name,
                    lib_name=lib_name,
                    symbol_name=symbol_name,
                    state=SymbolLineageState.MATCHES_PARENT,
                    reason="local symbol matches extends-resolved parent library symbol",
                    pin_diff="",
                )
        elif _normalize_ws(local_block) == _normalize_ws(parent_block_fq):
            return SymbolLineageRecord(
                fq_name=fq_name,
                lib_name=lib_name,
                symbol_name=symbol_name,
                state=SymbolLineageState.MATCHES_PARENT,
                reason="local symbol matches parent library symbol",
                pin_diff="",
            )

        local_pins = _extract_pin_kinds(local_block)
        parent_pins_block = _resolve_extends_block(lib_text, parent_block_fq)
        parent_pins = _extract_pin_kinds(parent_pins_block)
        return SymbolLineageRecord(
            fq_name=fq_name,
            lib_name=lib_name,
            symbol_name=symbol_name,
            state=SymbolLineageState.DRIFTED_LOCAL_COPY,
            reason="local embedded symbol differs from library parent",
            pin_diff=f"local_pins={local_pins} parent_pins={parent_pins}",
        )

    def classify_symbols(self, fq_names: list[str]) -> list[SymbolLineageRecord]:
        """Classify multiple symbols and return one lineage record per symbol."""
        return [self.classify_symbol(name) for name in fq_names]

    def deep_diff_symbol(self, fq_name: str) -> SymbolDeepDiff:
        """Return a structured deep diff for one local symbol copy vs parent library symbol."""
        lib_name, symbol_name = fq_name.split(":", 1)
        lib_map = _parse_sym_lib_table(self.sym_lib_table_path)
        lib_path = lib_map.get(lib_name)
        if not lib_path or not lib_path.exists():
            raise ValueError(f"library '{lib_name}' not resolvable from sym-lib-table")

        sch_text = self.schematic_path.read_text(encoding="utf-8")
        local_block = _extract_named_symbol_block(sch_text, fq_name)
        parent_block = _extract_named_symbol_block(
            lib_path.read_text(encoding="utf-8"), symbol_name
        )
        if local_block is None or parent_block is None:
            raise ValueError(f"symbol block missing in schematic or library for {fq_name}")

        parent_block_fq = _build_parent_block_fq(parent_block, fq_name, symbol_name)
        lib_text = lib_path.read_text(encoding="utf-8")
        parent_pins_block = _resolve_extends_block(lib_text, parent_block_fq)
        local_pairs = _extract_pin_kinds(local_block)
        parent_pairs = _extract_pin_kinds(parent_pins_block)
        local_by_num = {number: electrical_type for number, electrical_type in local_pairs}
        parent_by_num = {number: electrical_type for number, electrical_type in parent_pairs}

        changed_pin_types: list[str] = []
        missing_parent_pins: list[str] = []
        extra_local_pins: list[str] = []

        for number, local_pin_type in local_by_num.items():
            parent_pin_type = parent_by_num.get(number)
            if not parent_pin_type:
                extra_local_pins.append(number)
                continue
            if local_pin_type != parent_pin_type:
                changed_pin_types.append(
                    f"{number}:{local_pin_type}->{parent_pin_type}"
                )

        for number in parent_by_num:
            if number not in local_by_num:
                missing_parent_pins.append(number)

        local_props = _extract_properties(local_block)
        parent_props = {
            **_extract_properties(parent_pins_block),
            **_extract_properties(parent_block_fq),
        }
        changed_properties: list[str] = []
        for prop_name in sorted(set(local_props) | set(parent_props)):
            lval = local_props.get(prop_name)
            pval = parent_props.get(prop_name)
            if lval != pval:
                changed_properties.append(f"{prop_name}:{lval!r}->{pval!r}")

        return SymbolDeepDiff(
            fq_name=fq_name,
            local_pin_count=len(local_pairs),
            parent_pin_count=len(parent_pairs),
            changed_pin_types=changed_pin_types,
            missing_parent_pins=missing_parent_pins,
            extra_local_pins=extra_local_pins,
            changed_properties=changed_properties,
        )

    def deep_diff_symbols(self, fq_names: list[str]) -> list[SymbolDeepDiff]:
        """Return deep diffs for multiple symbols."""
        return [self.deep_diff_symbol(name) for name in fq_names]

    def update_from_parent(
        self,
        fq_names: list[str],
        backend: SymbolUpdateBackend = SymbolUpdateBackend.SEXP_REPLACE,
        dry_run: bool = True,
        allow_locked_write: bool = False,
    ) -> SymbolUpdateResult:
        """Replace selected local symbol definitions with parent-library definitions."""
        if backend != SymbolUpdateBackend.SEXP_REPLACE:
            raise ValueError(f"unsupported backend: {backend}")

        sch_text = self.schematic_path.read_text(encoding="utf-8")
        lib_map = _parse_sym_lib_table(self.sym_lib_table_path)
        updated = sch_text
        updated_symbols: list[str] = []

        for fq_name in fq_names:
            if ":" not in fq_name:
                raise ValueError(f"symbol must be Lib:Name form: {fq_name}")
            updated = _restore_one_symbol_sexpr_replace(updated, fq_name, lib_map)
            updated_symbols.append(fq_name)

        if not dry_run:
            if not allow_locked_write:
                _assert_project_not_locked(self.schematic_path)
            self.schematic_path.write_text(updated, encoding="utf-8")

        return SymbolUpdateResult(
            backend=backend,
            requested_symbols=fq_names,
            updated_symbols=updated_symbols,
            dry_run=dry_run,
        )

    def restore_link(
        self,
        fq_names: list[str],
        backend: SymbolUpdateBackend = SymbolUpdateBackend.SEXP_REPLACE,
        dry_run: bool = True,
        allow_locked_write: bool = False,
    ) -> SymbolUpdateResult:
        """Alias for restoring selected local copies to parent-library definitions."""
        return self.update_from_parent(
            fq_names=fq_names,
            backend=backend,
            dry_run=dry_run,
            allow_locked_write=allow_locked_write,
        )

