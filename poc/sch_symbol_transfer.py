#!/usr/bin/env python3
"""Transfer placed symbol instances between KiCad schematics (MVP).

This tool provides a practical first step for kDoctor-style read/write automation:
- list: enumerate placed symbol instances (ref/lib/value)
- extract: export selected symbol instance blocks by reference
- apply: append exported symbol instance blocks into a target schematic

Design notes:
- Reuses jBOM services when available for lock guarding and S-expression parsing.
- Write operations regenerate UUIDs and rewrite `(instances (project "..."))`
  to the target project name.
- Does not yet transfer wires/labels/junctions; intended for early migration
  workflows where human-in-the-loop final schematic cleanup is acceptable.
"""

from __future__ import annotations

import argparse
import json
import re
import sys
import uuid
from dataclasses import dataclass
from pathlib import Path
from typing import Any


def _bootstrap_jbom_imports() -> None:
    """Add sibling jBOM src to sys.path if present."""
    repo_root = Path(__file__).resolve().parents[2]
    jbom_src = repo_root.parent / "jBOM" / "src"
    if jbom_src.exists():
        sys.path.insert(0, str(jbom_src))


_bootstrap_jbom_imports()

try:
    from jbom.common.kicad_runtime import check_write_permitted
    from jbom.common.sexp_parser import load_kicad_file, walk_nodes
    from jbom.services.project_context import ProjectContext

    HAS_JBOM = True
except Exception:
    HAS_JBOM = False
    check_write_permitted = None
    ProjectContext = None
    load_kicad_file = None
    walk_nodes = None


@dataclass
class SymbolRecord:
    reference: str
    lib_id: str
    value: str
    block: str


def _iter_top_level_blocks(text: str) -> list[tuple[str, str, int, int]]:
    """Return top-level S-expression blocks as (tag, text, start, end)."""
    out: list[tuple[str, str, int, int]] = []
    depth = 0
    i = 0
    block_start = None
    block_tag = None
    n = len(text)
    while i < n:
        c = text[i]
        if c == "(":
            if depth == 1 and block_start is None:
                block_start = i
                j = i + 1
                while j < n and text[j].isspace():
                    j += 1
                k = j
                while k < n and (text[k].isalnum() or text[k] in "_-+"):
                    k += 1
                block_tag = text[j:k]
            depth += 1
        elif c == ")":
            depth -= 1
            if depth == 1 and block_start is not None:
                end = i + 1
                out.append((block_tag or "", text[block_start:end], block_start, end))
                block_start = None
                block_tag = None
        i += 1
    return out


def _extract_symbol_records_raw(text: str) -> list[SymbolRecord]:
    records: list[SymbolRecord] = []
    for tag, block, _s, _e in _iter_top_level_blocks(text):
        if tag != "symbol":
            continue
        if "(lib_id " not in block:
            continue
        if "(instances" not in block and "\n\t\t(at " not in block:
            continue
        m_ref = re.search(r'\(property "Reference" "([^"]+)"', block)
        if not m_ref:
            continue
        m_lib = re.search(r'\(lib_id "([^"]+)"\)', block)
        m_val = re.search(r'\(property "Value" "([^"]*)"', block)
        records.append(
            SymbolRecord(
                reference=m_ref.group(1),
                lib_id=m_lib.group(1) if m_lib else "",
                value=m_val.group(1) if m_val else "",
                block=block,
            )
        )
    return records


def _extract_symbol_records_with_jbom(sch_path: Path, text: str) -> list[SymbolRecord]:
    """Prefer jBOM S-expression traversal for list/read metadata."""
    if not HAS_JBOM:
        return _extract_symbol_records_raw(text)
    records: list[SymbolRecord] = []
    sexp: Any = load_kicad_file(sch_path)
    # Build quick block index by reference from raw text for exact writeback block content
    raw_by_ref = {r.reference: r for r in _extract_symbol_records_raw(text)}
    for node in walk_nodes(sexp, "symbol"):
        lib_id = ""
        ref = ""
        val = ""
        has_instances = False
        for item in node[1:]:
            if isinstance(item, list) and item:
                head = str(item[0])
                if head == "lib_id" and len(item) >= 2:
                    lib_id = str(item[1])
                elif head == "instances":
                    has_instances = True
                elif head == "property" and len(item) >= 3:
                    k = str(item[1])
                    v = str(item[2])
                    if k == "Reference":
                        ref = v
                    elif k == "Value":
                        val = v
        if not ref or not lib_id or not has_instances:
            continue
        raw = raw_by_ref.get(ref)
        if raw:
            records.append(SymbolRecord(reference=ref, lib_id=lib_id, value=val, block=raw.block))
    if not records:
        return _extract_symbol_records_raw(text)
    return records


def _load_symbol_records(sch_path: Path) -> list[SymbolRecord]:
    text = sch_path.read_text(encoding="utf-8")
    return _extract_symbol_records_with_jbom(sch_path, text)


def _target_project_name_from_schematic(target_sch: Path) -> str:
    return target_sch.stem


def _rewrite_block_for_target(block: str, target_project_name: str) -> str:
    rewritten = re.sub(
        r'\(project "([^"]+)"',
        f'(project "{target_project_name}"',
        block,
    )
    rewritten = re.sub(
        r'(\(uuid )"([0-9a-fA-F-]+)"',
        lambda m: f'{m.group(1)}"{uuid.uuid4()}"',
        rewritten,
    )
    return rewritten


def _find_insertion_offset(target_text: str) -> int:
    """Insert before sheet_instances, else before embedded_fonts, else before final ')'."""
    top = _iter_top_level_blocks(target_text)
    for tag, _blk, start, _end in top:
        if tag == "sheet_instances":
            return start
    for tag, _blk, start, _end in top:
        if tag == "embedded_fonts":
            return start
    return target_text.rfind(")")


def cmd_list(args: argparse.Namespace) -> int:
    sch = Path(args.sch)
    records = _load_symbol_records(sch)
    if args.filter:
        rx = re.compile(args.filter)
        records = [r for r in records if rx.search(f"{r.reference} {r.lib_id} {r.value}")]
    for r in records:
        print(f"{r.reference:10} | {r.lib_id:42} | {r.value}")
    print(f"\nTotal symbols listed: {len(records)}")
    return 0


def cmd_extract(args: argparse.Namespace) -> int:
    sch = Path(args.sch)
    refs = [r.strip() for r in args.refs.split(",") if r.strip()]
    records = _load_symbol_records(sch)
    by_ref = {r.reference: r for r in records}
    missing = [r for r in refs if r not in by_ref]
    if missing:
        print(f"ERROR: missing references in source schematic: {', '.join(missing)}", file=sys.stderr)
        return 2
    payload = {
        "source_schematic": str(sch),
        "references": refs,
        "symbol_blocks": [by_ref[r].block for r in refs],
    }
    out = Path(args.output)
    out.write_text(json.dumps(payload, indent=2), encoding="utf-8")
    print(f"Wrote transfer payload: {out}")
    return 0


def cmd_apply(args: argparse.Namespace) -> int:
    target_sch = Path(args.target_sch)
    payload_path = Path(args.payload)
    payload = json.loads(payload_path.read_text(encoding="utf-8"))
    blocks: list[str] = payload.get("symbol_blocks", [])
    if not blocks:
        print("ERROR: payload has no symbol_blocks", file=sys.stderr)
        return 2

    if HAS_JBOM:
        # reuse jBOM lock-file guard when available
        project_ctx = ProjectContext(project_directory=target_sch.parent)
        check_write_permitted(project_ctx, dry_run=args.dry_run)

    target_text = target_sch.read_text(encoding="utf-8")
    target_project = _target_project_name_from_schematic(target_sch)
    rewritten_blocks = [_rewrite_block_for_target(b, target_project) for b in blocks]
    insertion = _find_insertion_offset(target_text)
    injected = "\n" + "\n".join(rewritten_blocks) + "\n"
    new_text = target_text[:insertion] + injected + target_text[insertion:]

    if args.dry_run:
        print(f"[dry-run] Would append {len(blocks)} symbol blocks into {target_sch}")
        return 0

    target_sch.write_text(new_text, encoding="utf-8")
    print(f"Updated {target_sch} with {len(blocks)} symbol blocks")
    return 0


def build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(description="MVP KiCad schematic symbol transfer utility")
    sub = p.add_subparsers(dest="cmd", required=True)

    p_list = sub.add_parser("list", help="List placed symbol instances in a schematic")
    p_list.add_argument("--sch", required=True, help="Path to .kicad_sch")
    p_list.add_argument("--filter", help="Regex filter applied to ref/lib/value")
    p_list.set_defaults(func=cmd_list)

    p_extract = sub.add_parser("extract", help="Extract symbol blocks by reference")
    p_extract.add_argument("--sch", required=True, help="Path to source .kicad_sch")
    p_extract.add_argument("--refs", required=True, help="Comma-separated references (e.g. J1,Q1,VR1)")
    p_extract.add_argument("--output", required=True, help="Output JSON payload path")
    p_extract.set_defaults(func=cmd_extract)

    p_apply = sub.add_parser("apply", help="Apply extracted symbol blocks into target schematic")
    p_apply.add_argument("--target-sch", required=True, help="Path to target .kicad_sch")
    p_apply.add_argument("--payload", required=True, help="Path to extract payload JSON")
    p_apply.add_argument("--dry-run", action="store_true", help="Preview only; do not write")
    p_apply.set_defaults(func=cmd_apply)
    return p


def main() -> int:
    parser = build_parser()
    args = parser.parse_args()
    return args.func(args)


if __name__ == "__main__":
    raise SystemExit(main())
