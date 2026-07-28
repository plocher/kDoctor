# Full kDoctor Check Sweep — `cpNode-IOX-broken`

> **Superseded (2026-07-28)**: this report predates the broken/good fixture
> reconciliation and the Eagle-duplicate-footprint affinity-data work. It is
> kept as a historical snapshot (the routing-gap/D1X8K/origin-convention
> findings below were real and were acted on), but it no longer reflects
> either fixture's current state. For current findings, see
> `reports/step05/fixture-catalog.md` and re-run the listed checker commands
> directly -- don't treat the numbers below as live.

**Date**: 2026-07-25
**Subject**: `cpNode-IOX-broken` (`.kicad_sch`, `.kicad_pcb`, `.kicad_pro`, embedded `.kicad_wks`)
**Tools run**: `poc/erc_drc_summary.py` (sch + drc/parity), `poc/check_design_blocks.py`, `poc/check_local_symbol_overrides.py`, `poc/check_metadata_conventions.py`, plus direct inspection of `.kicad_pro`/title blocks/library files for findings the above tools under-report.

Sections 1-4 are a factual state report: what a fresh kDoctor run against this project would find, with no assumed memory of how it got there. Observations, root causes, and recommendations are collected separately at the end.

## 1. ERC / DRC

**ERC (schematic)**: 0 findings.

**DRC (PCB, with `--schematic-parity`)**:
- `via_dangling` (warning, ×1): via on net `+5V`, connected on only one layer, at **(179.705, 97.155)**. Vias have no owning footprint/RefDes, so position is the only locator.
- **Unconnected items (×2)**, both now precisely located:
  1. Pad 2 `[+5V]` of **LED1** at (145.262, 118.745) ↔ a `+5V` track end at (139.700, 91.885).
  2. A `+VDC` track end at (162.035, 97.790) ↔ Pad 9 `[+VDC]` of **Q1** at (159.385, 98.425).
- `courtyards_overlap` (×1) and `pth_inside_courtyard` (×2): excluded, each carrying the comment "Requires a cutout on Tyco Mounting Track" (verified directly in `.kicad_pro`'s `drc_exclusions`).
- **Parity issues: 0.**
- **Origin conventions — not covered by any existing check, checked manually this pass**: `.kicad_pcb`'s setup section has no `aux_axis_origin` (drill/place file origin) and no `grid_origin` set. Both remain at KiCad's internal default (top-left of the virtual drawing sheet), not a board-relative reference point. This is a known source of confusion for fab houses, which generally expect drill/placement coordinates referenced to the board itself (conventionally its lower-left corner, +X right, +Y up), not an arbitrary sheet-relative point.

## 2. Drift & Sync

- **Schematic↔PCB parity**: 0 issues.
- **Design-block groups present in the schematic**: 0.
- **Symbol-lineage drift (schematic)**: 26 prefixed symbols checked, 2 findings:
  1. `Display_Character:D1X8K-14BL` — kDoctor's lineage checker reports the library parent as having 0 pins. Direct verification: the library **is** registered (nested default table entry, `${KICAD10_SYMBOL_DIR}/Display_Character.kicad_sym`) and **does** contain a symbol literally named `D1X8K-14BL`. The 0-pins result is therefore a bug in kDoctor's own pin-extraction logic for this symbol's shape, not a missing or corrupted library entry.
  2. `SPCoast-eagle:+5V` — placed at RefDes **#V05** (a power symbol). This is an Eagle-import-legacy library reference that was never remapped to a maintained library (`power:+5V` or `SPCoast:+5V`).
- **PCB-side footprint-vs-library drift**: no reusable checker exists in `poc/*.py` for this today (see Section 4 and Observations).
- **Embedded worksheet (`.kicad_wks`)**: `page_layout_descr_file` resolves to `kicad-embed://SPCoast.kicad_wks` — the worksheet is embedded directly in the schematic (KiCad 10 embedded-files), not referenced externally. No check exists for whether this embedded copy still matches the canonical/live `SPCoast.kicad_wks` template it was embedded from.

## 3. Convention / Policy

- **Metadata/worksheet conventions checker**: reports 0 findings. Direct inspection finds two things it missed:
  - `Comment9`: schematic says `"experimental"` (valid taxonomy value); PCB says `"experimantal"` — **misspelled**, not a valid taxonomy value. The checker resolves this field as `sch_value or pcb_value`, so since the schematic's is non-empty, the PCB's copy is never checked against the taxonomy list at all. The "0 findings" result reflects a blind spot (silent fallback masking sch/pcb disagreement), not a genuinely clean project.
  - Revision: PCB has `(rev "A")`; schematic has no `(rev ...)` field at all. Because `Comment9` resolves to `"experimental"`, the stricter release-completeness rules (which would check revision relation) don't apply yet — so this is correctly unflagged under current doctrine, but would surface immediately if status changes to `"active"`.
- **Exclusion hygiene**: all 3 DRC exclusions carry a specific, non-empty comment. Compliant.
- **ERC exclusions**: none present.

## 4. Coverage Asymmetry: Schematic vs. PCB

| Check | Schematic | PCB |
|---|---|---|
| Native ERC/DRC | Yes -- `kicad-cli sch erc` | Yes -- `kicad-cli pcb drc` (+ `--schematic-parity`) |
| Design-block hygiene/drift | Yes -- `check_design_blocks.py` | no equivalent tool exists |
| Library-drift (embedded copy vs. library master) | Yes -- `check_local_symbol_overrides.py` | No -- no equivalent tool |
| Metadata/worksheet conventions | Yes -- `check_metadata_conventions.py` (checks both title blocks, but see Section 3 for its sch/pcb resolution blind spot) | Yes -- same tool |
| Origin conventions (grid/drill/place) | n/a (schematic has no equivalent concept) | No -- no tool; checked manually this pass |

---

## Observations & Advice

**Reporter fidelity fixes made this pass**: `poc/erc_drc_summary.py` discarded position data that `kicad-cli` already provides, and never detailed `unconnected_items` at all (only counted them) unlike violations and parity. Both fixed -- every printed finding now carries a board position, and unconnected items get the same per-item detail as violations/parity.

**Routing gap**: the 2 unconnected items and 1 dangling via above are now precisely located (RefDes/position given in Section 1) and should be cheap to close.

**`check_metadata_conventions.py` has a real blind spot**: resolving a title-block field as "schematic value, else PCB value" silently hides disagreement between the two copies of the same logical field. It should compare both and flag a mismatch, the same way DRC's `footprint_symbol_field_mismatch` already does for other fields -- this pass's `Comment9` typo is a concrete instance of exactly the bug class this would catch.

**`D1X8K-14BL` needs a source-level fix, not a library fix**: both the library and the named symbol genuinely exist; the pin-count-0 result is `symbol_lineage_service`'s own parsing failing on this symbol's shape. Worth root-causing before this finding is cited again as a library problem.

**Origin-convention checking is a real, currently-uncovered gap**: no tool checks whether `aux_axis_origin`/`grid_origin` are set to something board-relative versus left at KiCad's internal default. Given this is a known, recurring fab-house pain point, it's a well-scoped candidate for a new deterministic check (read two fields from `.kicad_pcb`'s setup section, compare against the board outline's bounding box).

**On why no PCB-side library-drift checker exists yet**: fair question -- it's a natural, well-scoped extension of `check_local_symbol_overrides.py`'s already-proven shape, just applied to footprints instead of symbols. This pass alone surfaced real PCB-side library drift by hand (see Section 2); a reusable tool would catch the same class of problem mechanically instead of requiring manual investigation each time. Worth prioritizing over inventing new check categories from scratch.

**Embedded resources are a new drift-checking class, not just a `.kicad_wks` special case**: once a resource can be embedded (worksheets, and potentially fonts or 3D models under the same KiCad 10 mechanism), the question "does the embedded copy still match its canonical source" is exactly the same shape of question symbol-lineage and footprint-lineage checking already ask -- just for a different resource type. Worth generalizing rather than treating `.kicad_wks` as a one-off.

**Correcting an earlier framing**: whether the canonical `SPCoast.kicad_wks` template's own source lives under version control is a library-maintenance concern for SPCoast as a whole, not a defect in `cpNode-IOX` specifically -- it shouldn't be tracked as a project-level TODO for this board.

**Methodology note for future sweeps**: this report avoids referencing prior sessions, steps, or checkpoints in Sections 1-4, since a real kDoctor run has no memory of past activity and would never produce output like "resolved since last time." That kind of context, when it's useful, belongs in a separate reflective section like this one -- mixing it into state reporting only adds confusion for anyone reading the findings fresh.
