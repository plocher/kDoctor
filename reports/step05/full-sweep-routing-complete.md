# Full kDoctor Check Sweep — `cpNode-IOX-broken`, Routing Believed Complete

**Date**: 2026-07-25
**Subject**: `cpNode-IOX-broken` (`.kicad_sch`, `.kicad_pcb`, `.kicad_pro`, embedded `.kicad_wks`)
**Trigger**: PCB routing believed complete; full sweep requested before treating the board as done.
**Tools run**: `poc/erc_drc_summary.py` (sch + drc/parity), `poc/check_design_blocks.py`, `poc/check_local_symbol_overrides.py`, `poc/check_metadata_conventions.py`, plus direct inspection of `.kicad_pro` (exclusions, `page_layout_descr_file`).

This is a factual collection first; observations and recommendations are in their own section at the end.

## 1. ERC / DRC

**ERC (schematic)**: 0 findings.

**DRC (PCB, with `--schematic-parity`)**:
- `via_dangling` (warning, ×1, **new**): via on net `+5V` (F.Cu–B.Cu) connected on only one layer — a via that isn't doing anything.
- `courtyards_overlap` (×1) and `pth_inside_courtyard` (×2): both **excluded**, each carrying the comment "Requires a cutout on Tyco Mounting Track" (verified directly in `.kicad_pro`'s `drc_exclusions` — non-empty, specific rationale on all three).
- **Unconnected items: 2** (down from 73 at the prior checkpoint). Routing is very close to complete but not fully — "believed complete" and "actually complete" differ by these 2 net segments plus the dangling via.
- **Parity issues: 0.**

## 2. Drift & Sync

- **Schematic↔PCB parity: 0 issues** (per DRC above) — the `Board1`/`J6` drift from earlier checkpoints is fully resolved and holding.
- **Design-block audit**: 0 linked groups, 0 findings. Confirms the Step-05 unlinking work is complete and stable — no design-block-related drift is possible because none remain.
- **Symbol-lineage / library drift (schematic)**: 26 prefixed symbols checked, **2 drift findings**, both **carried over from Step-04, unresolved for two full steps now**:
  1. `Display_Character:D1X8K-14BL` — local embedded symbol has 10 input pins; the library parent resolves to 0 pins. Flagged as "surprising, worthy of investigation" in Step-04's initial findings (`reports/step04/broken/initial-findings/00-SUMMARY.md`) and never actioned.
  2. `SPCoast-eagle:+5V` — symbol block missing in schematic or library entirely. Same status: identified in Step-04, never actioned.

  Neither is an ERC violation (ERC reports 0), which is why they didn't block Step-04's "0 ERC errors, 0 warnings" closure — but they are real, standing findings from a different check that have been open since 2026-07-21 with no fix or explicit deferral decision recorded.
- **PCB-side footprint-vs-library drift**: no reusable checker exists for this (see Section 4). The one instance investigated this step (`Board1`'s courtyard shapes) was done via ad-hoc, one-off inspection, not a repeatable tool.

## 3. Convention / Policy

- **Metadata/worksheet conventions**: 0 findings (Company, paper size, `Comment9` taxonomy, revision format, designer/summary fields all compliant, checked against both schematic and PCB title blocks).
- **`.kicad_wks` dependency — status update**: `page_layout_descr_file` in `.kicad_pro` resolves to `kicad-embed://SPCoast.kicad_wks`, meaning the worksheet is **embedded directly in the schematic file** (KiCad 10's embedded-files feature), not an external, unversioned reference. This likely **resolves** the "unversioned external file dependency" pre-work item from the Step-05 plan's Section 6 — it should be re-verified and marked done rather than left open, since the file travels with the tracked `.kicad_sch` already.
- **Exclusion hygiene**: all 3 DRC exclusions carry non-empty, specific comments. Compliant.
- **ERC exclusions**: none present (`erc_exclusions: []`) — nothing to audit.

## 4. Coverage Asymmetry: Schematic vs. PCB

kDoctor's own custom-built checkers (beyond what `kicad-cli` provides natively) are asymmetric:

| Check | Schematic | PCB |
|---|---|---|
| Native ERC/DRC | ✅ `kicad-cli sch erc` | ✅ `kicad-cli pcb drc` (+ `--schematic-parity`) |
| Design-block hygiene/drift | ✅ `check_design_blocks.py` | — (no PCB Design Blocks used, so moot for this project, but no tool exists either way) |
| Library-drift (embedded copy vs. library master) | ✅ `check_local_symbol_overrides.py` | ❌ no equivalent tool. The `Board1` courtyard investigation this step did this by hand once; it isn't a reusable checker. |
| Metadata/worksheet conventions | ✅ `check_metadata_conventions.py` | ✅ same tool, checks PCB title block too — this one is symmetric |

Net picture: of kDoctor's four custom checkers, one (metadata conventions) is genuinely symmetric, one (design blocks) is moot for this project either way, and one (library-drift detection) has **no PCB-side counterpart at all** despite the schematic side having a mature, reusable tool for exactly this class of problem. Given `lib_footprint_mismatch` and the courtyard-convention question earlier this step were both instances of PCB-side library drift, this is a real, evidenced gap, not a theoretical one.

---

## Observations & Advice

**For closing out this checkpoint**: "routing complete" should be revised to "2 unconnected items + 1 dangling via remain" — worth finishing those before treating the board as done, since they're cheap to close and leaving them open invites exactly the kind of silent-gap-at-closure problem Step-04's fixture-integrity issue was about.

**For this step's Definition of Done**: this sweep surfaces two things Section 6 didn't have visibility into:
1. The `.kicad_wks` unversioned-dependency item is very likely already resolved (embedded via KiCad 10's embedded-files feature) and should be verified and closed rather than carried forward as open work.
2. Two Step-04-era symbol-lineage findings (`D1X8K-14BL`, `SPCoast-eagle:+5V`) have been sitting unresolved for two steps with no decision recorded either way. Step-05 should either fix them, or make an explicit, documented decision to defer them — leaving them silently open across step boundaries is the same shape of problem as the fixture-integrity gap from Step-04, just for a different check family.

**For the pathfinding effort generally**: the coverage-asymmetry finding in Section 4 is itself a good candidate for a Step-05 (or Step-06) deliverable — a `check_local_footprint_overrides.py` mirroring `check_local_symbol_overrides.py`'s shape for PCB footprints. It would have caught `Board1`'s `lib_footprint_mismatch` mechanically instead of requiring manual investigation, and it's a natural, well-scoped extension of an already-proven pattern rather than new design work. Worth weighing against the step's remaining budget rather than assuming it must happen now.
