"""Service primitives for KiCad design-block usage checks.

Scope (see docs/plans/step03-design-block-checks.md for full rationale):
- Registration hygiene for blocks a project *actually references* (never a
  full-library sweep -- a robust design-block library may contain many
  blocks that are intentionally irrelevant to any one project).
- Broken block references (`lib_id` that resolves to nothing registered on
  disk) -- the design-block analog of the founding session's
  `lib_symbol_issues` finding.
- Instance drift: a placed group's content diverging from the canonical
  block file it was placed from -- the design-block analog of
  `symbol_lineage_service.py`'s drift detection, at group granularity.

Explicitly not built here (see the exit document's Out of Scope): dangling
group-member UUID integrity, cross-project/cross-instance consistency,
schematic<->PCB parity, and general "does an ungrouped region match a
catalogued block" discovery.

Parsing approach: regex + balanced-paren block extraction, matching the
existing `symbol_lineage_service.py` / `check_metadata_conventions.py`
idiom. Deliberately not using jBOM's `sexpdata`-based `sexp_parser.py`:
neither `sexpdata` nor the `jbom` package is installed in this
environment, so adopting it would add a new runtime dependency.
"""

from __future__ import annotations

import json
import re
from collections import Counter
from dataclasses import dataclass
from pathlib import Path

_PLACEHOLDER_DESCRIPTIONS = {"", "todo", "tbd", "description", "...", "new block", "untitled"}


@dataclass(frozen=True)
class RegisteredLibrary:
    """One entry from a KiCad `design_block_lib_table`."""

    name: str
    uri: Path


@dataclass(frozen=True)
class BlockMetadata:
    """Metadata for one design block resolved from a registered library."""

    library_name: str
    block_name: str
    description: str
    keywords: str
    schematic_path: Path
    schematic_exists: bool


@dataclass(frozen=True)
class LinkedGroup:
    """A schematic `group` that declares a design-block `lib_id`."""

    name: str
    uuid: str
    lib_id: str
    member_uuids: tuple[str, ...]


@dataclass(frozen=True)
class SymbolInstance:
    """A placed symbol instance's content-relevant fields (not a `lib_symbols` definition)."""

    uuid: str
    lib_id: str
    value: str
    footprint: str


@dataclass(frozen=True)
class Finding:
    """A neutral pass/fail finding: a code plus a consequence-aware message."""

    code: str
    message: str


@dataclass(frozen=True)
class DriftRecord:
    """Result of comparing a placed group's instance content to its canonical block."""

    group_name: str
    lib_id: str
    is_drifted: bool
    added: tuple[str, ...]
    removed: tuple[str, ...]


def _extract_balanced_block(text: str, start: int) -> str | None:
    """Extract the balanced-parenthesis block beginning at index `start`."""
    depth = 0
    i = start
    begun = False
    while i < len(text):
        char = text[i]
        if char == "(":
            depth += 1
            begun = True
        elif char == ")":
            depth -= 1
            if begun and depth == 0:
                return text[start : i + 1]
        i += 1
    return None


def _find_balanced_block(text: str, key: str) -> str | None:
    """Find the first balanced block whose text starts with `key`."""
    idx = text.find(key)
    if idx < 0:
        return None
    return _extract_balanced_block(text, idx)


def _parse_design_block_lib_table(path: Path) -> list[RegisteredLibrary]:
    text = path.read_text(encoding="utf-8")
    libraries: list[RegisteredLibrary] = []
    for match in re.finditer(
        r'\(lib\s+\(name "([^"]+)"\)\s+\(type "[^"]*"\)\s+\(uri "([^"]+)"\)',
        text,
    ):
        libraries.append(RegisteredLibrary(name=match.group(1), uri=Path(match.group(2))))
    return libraries


def _is_placeholder_description(description: str) -> bool:
    return description.strip().lower() in _PLACEHOLDER_DESCRIPTIONS


def _iter_top_level_groups(sch_text: str) -> list[tuple[str, str]]:
    """Return `(group_name, block_text)` for every top-level `(group "Name"` block."""
    results: list[tuple[str, str]] = []
    search_from = 0
    while True:
        idx = sch_text.find('(group "', search_from)
        if idx < 0:
            break
        block = _extract_balanced_block(sch_text, idx)
        if block is None:
            break
        name_match = re.match(r'\(group "([^"]*)"', block)
        results.append((name_match.group(1) if name_match else "", block))
        search_from = idx + len(block)
    return results


def _extract_members(group_block: str) -> tuple[str, ...]:
    members_block = _find_balanced_block(group_block, "(members")
    if not members_block:
        return ()
    return tuple(re.findall(r'"([^"]+)"', members_block))


def _iter_symbol_instances(sch_text: str) -> list[SymbolInstance]:
    """Return every placed symbol instance (excludes `lib_symbols` definitions).

    A placed instance is `(symbol (lib_id "Lib:Name") ...)`; a `lib_symbols`
    definition is `(symbol "Lib:Name" ...)` -- the presence of `(lib_id`
    immediately after `(symbol` (rather than a quoted string) is what
    distinguishes the two forms.
    """
    instances: list[SymbolInstance] = []
    pattern = re.compile(r"\(symbol\s*\(lib_id \"")
    search_from = 0
    while True:
        match = pattern.search(sch_text, search_from)
        if not match:
            break
        block = _extract_balanced_block(sch_text, match.start())
        if block is None:
            break
        lib_id_match = re.search(r'\(lib_id "([^"]+)"\)', block)
        uuid_match = re.search(r'\(uuid "([^"]+)"\)', block)
        value_match = re.search(r'\(property "Value" "([^"]*)"', block)
        footprint_match = re.search(r'\(property "Footprint" "([^"]*)"', block)
        if lib_id_match and uuid_match:
            instances.append(
                SymbolInstance(
                    uuid=uuid_match.group(1),
                    lib_id=lib_id_match.group(1),
                    value=value_match.group(1) if value_match else "",
                    footprint=footprint_match.group(1) if footprint_match else "",
                )
            )
        search_from = match.start() + len(block)
    return instances


class DesignBlockService:
    """Analyze a project schematic's use of KiCad design blocks."""

    def __init__(self, schematic_path: Path, design_block_lib_table_path: Path) -> None:
        self.schematic_path = schematic_path
        self.design_block_lib_table_path = design_block_lib_table_path

    def list_registered_libraries(self) -> list[RegisteredLibrary]:
        """Return every library registered in the design-block library table."""
        if not self.design_block_lib_table_path.exists():
            return []
        return _parse_design_block_lib_table(self.design_block_lib_table_path)

    def find_linked_groups(self) -> list[LinkedGroup]:
        """Return every schematic `group` that declares a design-block `lib_id`."""
        sch_text = self.schematic_path.read_text(encoding="utf-8")
        groups: list[LinkedGroup] = []
        for name, block in _iter_top_level_groups(sch_text):
            lib_id_match = re.search(r'\(lib_id "([^"]+)"\)', block)
            if not lib_id_match:
                continue
            uuid_match = re.search(r'\(uuid "([^"]+)"\)', block)
            groups.append(
                LinkedGroup(
                    name=name,
                    uuid=uuid_match.group(1) if uuid_match else "",
                    lib_id=lib_id_match.group(1),
                    member_uuids=_extract_members(block),
                )
            )
        return groups

    def resolve_block_metadata(self, lib_id: str) -> BlockMetadata | None:
        """Resolve `Library:Block` to metadata, or `None` if unresolvable (a broken reference)."""
        if ":" not in lib_id:
            return None
        library_name, block_name = lib_id.split(":", 1)
        libraries = {lib.name: lib.uri for lib in self.list_registered_libraries()}
        library_uri = libraries.get(library_name)
        if library_uri is None or not library_uri.exists():
            return None
        block_dir = library_uri / f"{block_name}.kicad_block"
        if not block_dir.exists():
            return None

        description = ""
        keywords = ""
        json_path = block_dir / f"{block_name}.json"
        if json_path.exists():
            try:
                data = json.loads(json_path.read_text(encoding="utf-8"))
            except (json.JSONDecodeError, OSError):
                data = {}
            description = str(data.get("description", "") or "")
            keywords = str(data.get("keywords", "") or "")

        schematic_path = block_dir / f"{block_name}.kicad_sch"
        return BlockMetadata(
            library_name=library_name,
            block_name=block_name,
            description=description,
            keywords=keywords,
            schematic_path=schematic_path,
            schematic_exists=schematic_path.exists(),
        )

    def check_broken_references(self) -> list[Finding]:
        """Flag groups whose `lib_id` resolves to nothing registered on disk.

        Reporter angle: the placed content still works today (it was copied
        into the document at placement, not live-linked) -- so nothing
        breaks *now*. But the instance is a silently orphaned copy: it can
        no longer be diffed against or updated from its source.
        """
        findings: list[Finding] = []
        for group in self.find_linked_groups():
            if self.resolve_block_metadata(group.lib_id) is not None:
                continue
            findings.append(
                Finding(
                    "design_block_reference_broken",
                    f"group '{group.name}' references block '{group.lib_id}', which is not "
                    "found in any registered design-block library -- this group is now the "
                    "only copy; future updates to the shared block won't reach it",
                )
            )
        return findings

    def check_referenced_block_hygiene(self) -> list[Finding]:
        """Flag hygiene problems, but only for blocks this schematic actually references.

        Deliberately scoped this way: sweeping an entire library for every
        block a project doesn't happen to use is not actionable -- akin to
        reporting "287 symbols in this library you didn't use."
        """
        findings: list[Finding] = []
        for group in self.find_linked_groups():
            metadata = self.resolve_block_metadata(group.lib_id)
            if metadata is None:
                continue  # reported by check_broken_references instead
            if _is_placeholder_description(metadata.description):
                findings.append(
                    Finding(
                        "design_block_metadata_missing",
                        f"block '{group.lib_id}' (used by group '{group.name}') has an empty "
                        "or placeholder description -- a teammate placing it later has no "
                        "record of what it does or why",
                    )
                )
            if not metadata.schematic_exists:
                findings.append(
                    Finding(
                        "design_block_metadata_missing",
                        f"block '{group.lib_id}' (used by group '{group.name}') is missing its "
                        f"sibling schematic file ({metadata.schematic_path.name}) -- it cannot "
                        "be placed or re-synced from its library entry",
                    )
                )
            if not metadata.block_name.strip() or metadata.block_name != metadata.block_name.strip():
                findings.append(
                    Finding(
                        "design_block_naming_convention",
                        f"block '{group.lib_id}' (used by group '{group.name}') has a name "
                        "with leading/trailing whitespace or is empty",
                    )
                )
        return findings

    def compare_instance_to_block(self, group: LinkedGroup) -> DriftRecord | None:
        """Diff a placed group's member content against its canonical block file.

        Returns `None` if the block reference is broken -- there is nothing
        to diff against; use `check_broken_references` for that case.
        """
        metadata = self.resolve_block_metadata(group.lib_id)
        if metadata is None or not metadata.schematic_exists:
            return None

        project_text = self.schematic_path.read_text(encoding="utf-8")
        project_instances = {instance.uuid: instance for instance in _iter_symbol_instances(project_text)}
        group_instances = [
            project_instances[uuid] for uuid in group.member_uuids if uuid in project_instances
        ]

        block_text = metadata.schematic_path.read_text(encoding="utf-8")
        block_instances = _iter_symbol_instances(block_text)

        def _signature(instances: list[SymbolInstance]) -> Counter:
            return Counter((instance.lib_id, instance.value, instance.footprint) for instance in instances)

        group_signature = _signature(group_instances)
        block_signature = _signature(block_instances)
        added = group_signature - block_signature
        removed = block_signature - group_signature

        def _flatten(counts: Counter) -> tuple[str, ...]:
            return tuple(
                f"{lib_id}|{value}|{footprint}"
                for (lib_id, value, footprint), count in counts.items()
                for _ in range(count)
            )

        return DriftRecord(
            group_name=group.name,
            lib_id=group.lib_id,
            is_drifted=bool(added or removed),
            added=_flatten(added),
            removed=_flatten(removed),
        )

    def check_instance_drift(self) -> list[Finding]:
        """Flag placed groups whose content has diverged from their canonical block.

        Reporter angle: catches silent local edits never pushed back to (or
        pulled from) the shared block -- a "looks fine, quietly wrong" defect.
        """
        findings: list[Finding] = []
        for group in self.find_linked_groups():
            drift = self.compare_instance_to_block(group)
            if drift is None or not drift.is_drifted:
                continue
            details: list[str] = []
            if drift.added:
                details.append(f"added={list(drift.added)}")
            if drift.removed:
                details.append(f"removed={list(drift.removed)}")
            findings.append(
                Finding(
                    "design_block_instance_drift",
                    f"group '{group.name}' (block '{group.lib_id}') has drifted from its "
                    "canonical block -- it was hand-edited since placement without syncing "
                    f"back to (or re-pulling from) the shared block ({'; '.join(details)})",
                )
            )
        return findings
