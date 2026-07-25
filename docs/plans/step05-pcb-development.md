# 1. Introduction
## 1.1. Project/Component Working Name
kDoctor Step-05: PCB Development Pathfinding
## 1.2. Author/Supplier
John Plocher (direction, scoping) with Oz/Warp agent (execution)
## 1.3. Date of This Document
2026-07-24
## 1.4. Document Purpose
Extend kDoctor's problem domain from schematic-only to schematic↔PCB workflows by building real PCB content in `cpNode-IOX-broken`, discovering PCB-specific error/best-practice patterns through direct trial, and proving (or disproving) which of those patterns are tractable for kDoctor tooling to detect and fix.

# 2. Project Summary
## 2.1. Project Description
Take `cpNode-IOX`/`cpNode-IOX-broken` from schematic-complete to a real, checkpointed PCB layout, using each checkpoint to discover and document PCB-domain error/best-practice patterns, extend kDoctor's DOCTRINE/CHECKS catalog, and build the minimum new tooling needed to detect and fix them — reusing existing kicad-cli/jBOM capability wherever it already covers the need.
## 2.2. Problem Summary
Steps 1-4 validated kDoctor's [detector→reporter→fixer→validator] loop entirely within the schematic domain. PCB layout introduces a materially different problem shape: layout is spatial (not just logical), the tool surface (kicad-cli pcb, jBOM's PCB reader) is different from the sch-side surface already proven out, and the reference material used to derive schematic doctrine (a completed schematic full of naturally-accumulated defects) has a PCB-side analog whose defect-density profile is unknown. We don't yet know:
* Whether the same [check→choose→evaluate→fix→verify] loop generalizes to PCB findings, or whether PCB requires a different automation ceiling.
* What tooling already exists (kicad-cli, jBOM) vs. what's genuinely missing for PCB-domain checks.
* Whether a finished/well-executed PCB (as opposed to a mid-work one) is even a useful source of pathfinding findings — early evidence (see 3.1) suggests it is not, mirroring the schematic lesson that `-broken`'s in-progress state, not `clean`'s finished state, produced the rich error surface.
* What role newly-introduced, still-immature KiCad 10 features (PCB Design Blocks) should play, if any, in this project's own workflow going forward.

# 3. Proposed Changes
## 3.1. Technical Description
### Evidence already gathered during scoping (informs the plan, not step output)
* `cpNode-IOX`'s footprints are already fully assigned for every real component (97 placed instances; the 31 without a `Footprint` property are all power/flag symbols, which correctly never carry one) — footprint presence is not a blocker for starting layout.
* A finished, real PCB in the same hardware family (`cpNode-expander-23017`, untouched, used only as a read-only calibration probe) currently has only 2 DRC findings (both `courtyards_overlap`, both excluded without a comment — a live example of kDoctor's own "exclusions need a comment" doctrine) and 1 schematic↔PCB parity mismatch (`footprint_symbol_mismatch` on a `DOC1` silkscreen footprint). A "finished" board converges to a sparse error surface; the rich surface is expected to live in the *transitional* states during layout, not the end state — mirroring `cpNode-IOX-broken` vs. `cpNode-IOX` on the schematic side.
* KiCad 10.0.1's `kicad-cli` exposes `pcb {drc,export,import,render,upgrade}` and `fp {export,upgrade}`, with `pcb export` covering gerbers/drill/pos/stats/ipcd356/step/svg/etc., but no footprint-library resolution/validation subcommand and no `update-pcb-from-schematic` equivalent (GUI-only, same shape of gap as schematic annotation).
* jBOM (`~/Dropbox/KiCad/jBOM`) already has a working `.kicad_pcb` reader (`pcb_reader.py` → `BoardModel`/`PcbComponent`: reference, FPID, x/y/rotation, side, mount-type, locked, and a `schematic_footprint` hint preserved separately from the placed FPID for parity debugging) and a Gerber/drill export service wrapping `kicad-cli pcb export`. jBOM's own `gerber_service.py` already tried and explicitly deferred a `pcbnew`-Python-API-backed path (stub only, tracked as issue #227) in favor of `kicad-cli` + S-expression parsing — a precedent kDoctor should inherit rather than re-litigate.
* KiCad 10's PCB Design Blocks feature (new this release) has documented instability in KiCad's own issue tracker/forum: annotation collisions on duplicated power symbols when a block is placed twice, no binding validation between a block's schematic and PCB halves, broken grouping for repeated/hierarchical placements, and reported crashes on large blocks after layout application.
* The Step-04 exit doc's claim that `cpNode-IOX-broken` permanently preserves 3 ERC errors (duplicate refdes, unannotated symbol) alongside its 25 warnings does not match the actual committed fixture (confirmed by independently re-running `poc/erc_drc_summary.py`) or the `reports/step04-initial-findings/` capture from the same session — both show only the 25 warnings. The most likely explanation, given the PCB-Design-Blocks annotation-collision evidence above, is that a design-block placement transiently produced the 3 errors and a routine re-annotate (a normal step when finishing schematic work) cleared them before any capture ran.
### Step-05 pre-work (before layout begins)
1. **Step-05 entry reset**: per the standing step lifecycle (`docs/plans/README.md`), copy `cpNode-IOX`'s current (Step-04-fixed) `.kicad_sch`/`.kicad_pcb`/`.kicad_pro` file content over the corresponding files in `cpNode-IOX-broken` — file content only, never git history. Step-04's 28 ERC violations already served their purpose (documented in DOCTRINE.md, preserved in git history at the `step-04-complete-schematic-checkpoint` tag); `-broken` needs a clean, verified-zero-violation foundation before Step-05's own new defects (introduced during PCB layout) become its new "before" fixture.
2. **Correct the Step-04 fixture-integrity record**:
3. **Unlink `cpNode-IOX`'s existing schematic design blocks**: Power Supply, I2C-5v, and IOX_Plugin_Footprint (×2) fully ungrouped (KiCad's documented unlink operation removes the group entirely, not just the design-block library link — flat symbols, no residual plain group) in both `cpNode-IOX` and `cpNode-IOX-broken`. Rationale: these blocks are each used exactly once (except IOX_Plugin_Footprint's 2 instances, which is also the one case KiCad's own issue tracker flags as most broken for PCB grouping) — there's no real reuse benefit being captured, only carried risk, and the reference design being superseded (`cpNode-expander-23017`, confirmed via search to have zero design-block usage) is structurally flat anyway. No value in re-grouping afterward: the hybrid placement strategy treats functional clustering as an informal visual hint applied by eye during layout, not something that needs a formal KiCad group construct to enforce, and a lingering group would sit in tension with cross-block nets breaking block-shaped placement by design.

   **Validation methodology and outcome**: human performed the Ungroup operation via KiCad GUI on Power Supply, saved, committed as ground truth. Agent diffed that commit against its parent, wrote the sexp-based unlink fixer from that evidence, ran it in a scratch copy (never against real project files) against a fresh copy of the pre-change file, and diffed the fixer's output against the human's committed result. Clean match on the target operation itself — but the diff also surfaced a pre-existing, unrelated anomaly: a byte-identical duplicate `IOX_Plugin_Footprint` group entry (present in both `cpNode-IOX` and `cpNode-IOX-broken`) that KiCad's own save path silently deduplicated and renumbered, with no ERC/DRC signal. That's first-party evidence of design-block bookkeeping instability serious enough that the fixer is retired as an **anti-finding**: validated research artifact (`poc/unlink_design_block.py`), not productionized. The one case never tested — repeated instances — is exactly the case KiCad's own issue tracker flags as most broken, and automating a two-click GUI operation isn't worth that risk. Remaining unlinks (I2C-5v, IOX_Plugin_Footprint ×2, in both `cpNode-IOX` and `cpNode-IOX-broken`) are GUI-only, human-driven.
4. **Resolve the remaining unversioned-dependency**:
### New DOCTRINE/CHECKS additions
* **Footprint resolvability (error-class)**: every real (non-power) placed symbol's `Footprint` property must be non-empty and resolve against `fp-lib-table` — mirrors `symbol_lineage_service`'s `sym-lib-table` resolution work. New tooling required (no existing kicad-cli/jBOM subcommand does this).
* **Eagle-duplicate-footprint (best-practice-class)**: flag footprints that duplicate a canonical KiCad/curated-SPCoast alternative, the footprint-side sibling of the existing "after Eagle import, remap symbols" doctrine. Built alongside the resolvability check, not deferred — pathfinding proves or disproves both this step, not next.
* **PCB Design Blocks usage advisory (best-practice-class)**: generalized detector — any group/lib_id resolving into a design-block library triggers an advisory ("new KiCad feature; issue tracker shows fragility in v9/v10; review carefully"), not an enumerated bug list. Tier 2 (informational, not auto-fixed).
* **Design-block unlink fixer — anti-finding**: built and cross-validated against KiCad's own GUI Ungroup operation on a simple, non-repeated case (clean match). Retired rather than productionized — validation surfaced evidence of underlying design-block bookkeeping instability (next entry), and the one untested case (repeated instances) is exactly the highest-risk one. Kept as a documented research artifact (`poc/unlink_design_block.py`), not an active fixer; remaining design-block unlinks are GUI-only.
* **Duplicate design-block group bookkeeping (error-class, found in the wild)**: a byte-identical duplicate `IOX_Plugin_Footprint` group entry (same uuid/lib_id/members) found in both `cpNode-IOX` and `cpNode-IOX-broken`'s Step-04-checkpoint schematics — present since at least Step-04, invisible to ERC/DRC, silently deduplicated and renumbered by KiCad's own save path as an incidental side effect of an unrelated edit. First-party confirmation of the repeated-instance fragility already documented in KiCad's public issue tracker.
* **Unversioned external file dependency (best-practice-class)**: a general pattern, not just a one-off fix — a project's correctness can depend on files living outside any tracked repo. Two instances surfaced this step: the design-block libraries (resolved by Item 2's unlinking) and the `.kicad_wks` worksheet template (still open, see pre-work above). Generalized detector candidate: any `.kicad_pro` path reference (`page_layout_descr_file`, design-block library table entries, etc.) resolving outside the project's own repo boundary and not itself under separate version control. Fix options aren't one-size-fits-all: copy the dependency into the local repo (simple, but forks it from other consumers) vs. give the shared file its own version-controlled home other projects point to (preserves sharing, adds a dependency-management step).
* All of the above use the new **error/convention/best-practice taxonomy label**, applied to these and future new entries only — Steps 1-4's existing entries are not retrofitted.
### Layout activities (the discovery engine)
Real PCB content is built in `cpNode-IOX-broken` (never `-broken` fixed in place, per standing rule), decomposed into checkpoints at natural structural boundaries — board outline, each functional block's placement, routing (taken in criticality-ordered passes: power/ground, then noise-sensitive signals like I2C, then general signal — using distinct vocabulary from kDoctor's automation tiers to avoid collision), silkscreen, cleanup. Each checkpoint is a git commit + a captured kDoctor run (mirroring `reports/step04-initial-findings/`) + a short findings-assimilation note. How many checkpoints actually happen is an outcome, not a target: if consecutive checkpoints stop surfacing anything new, that's a signal to consolidate toward closing the step rather than mechanically working through remaining boundaries.

Placement uses the existing schematic blocks as a floor-planning *hint* (functionally-related parts often want to be physically close) but not a placement constraint — connectors, thermal parts, and cross-block nets (e.g. I2C SDA/SCL running to both MCP23017 instances) are expected to break block-shaped placement in places, and that's expected, not a failure.

Check candidates start from whatever `kicad-cli pcb drc --severity-all` surfaces on real, in-progress content. Other vulnerability surfaces (best-practice/convention checks beyond raw DRC) are pursued based on what's actually found, not brainstormed upfront. Tooling gaps are dealt with as they're hit.
## 3.2. Interfaces
### Inputs
* `cpNode-IOX-broken` at a corrected/unlinked checkpoint (post pre-work above), schematic-complete per Step-04
* `kicad-cli pcb drc --format json --severity-all [--schematic-parity]`, `kicad-cli pcb export {pos,stats,ipcd356,...}`
* jBOM's `pcb_reader.py` (`BoardModel`/`PcbComponent`) and `gerber_service.py`, reused directly rather than reimplemented
* Reference design `cpNode-expander-23017` (read-only calibration probe; never modified — its role is superseded by `cpNode-IOX`, not merged with it)
### Outputs
* Extended DOCTRINE.md with PCB-domain error/best-practice patterns, each tagged with the new taxonomy label
* New poc/* tooling: footprint-resolvability checker, Eagle-duplicate-footprint checker, PCB-Design-Blocks advisory detector, design-block-unlink fixer
* `cpNode-IOX-broken` carrying real, checkpointed PCB layout progress (permanent "before" fixture, per standing rule)
* `cpNode-IOX` sandbox demonstrating fixes applied (per standing rule)
* Checkpoint artifacts: one dated findings capture per checkpoint (mirroring `reports/step04-initial-findings/`)
* Step-04 fixture-integrity correction addendum
* `.kicad_wks` unversioned-dependency resolved (copied into the repo, or relocated to its own version-controlled home) — design-block-library versioning is moot once Item 2's unlinking lands
### External dependencies
* KiCad 10.0.1 GUI for PCB placement/routing (human-driven)
* `kicad-cli` (already located via `poc/erc_drc_summary.py`'s existing `find_kicad_cli()`)
* jBOM as a sibling project dependency (path-based reuse; no packaging/distribution decision made this step)

# 4. Technical Considerations
## 4.1. Security / Dependencies
None beyond the jBOM path-dependency noted above (informal reuse, not a packaged dependency — consistent with kDoctor's stated Phase 1 posture of "reusing jBOM primitives opportunistically").
## 4.2. Compatibility
KiCad 10.0.1-specific findings (PCB Design Blocks maturity, `kicad-cli` subcommand surface) may not hold for other KiCad versions; doctrine entries sourced this step should note the KiCad version they were observed against, the same way Step-04's `sym-lib-table` fix was KiCad-10-specific.
## 4.3. Design and Architectural Items Being Addressed
* **Core question**: does kDoctor's [detect→report→fix→validate] loop generalize to the PCB domain, or does PCB's spatial nature require a different automation ceiling than schematic's logical one?
* **Tooling posture**: adaptive/opportunistic — reuse jBOM/kicad-cli first, build only genuinely missing pieces, expect some attempted tooling to be discarded as unreliable or overbuilt (mirroring the schematic-side experience). No premature architecture commitment (e.g. no pcbnew-API spike, per jBOM's own deferred-issue-#227 precedent).
* **Checkpoint-driven discovery** as a direct process fix for the Step-04 fixture-integrity gap: capturing findings at each structural boundary, rather than once at "logically complete," is expected to prevent transient defects from silently evaporating before they can be documented.

# 5. Scope
## 5.1. In Scope
* Pre-work: Step-04 fixture-integrity correction addendum; unlinking `cpNode-IOX`'s existing schematic design blocks (which also makes design-block-library versioning moot); resolving the `.kicad_wks` unversioned-dependency
* Building footprint-resolvability, Eagle-duplicate-footprint, PCB-Design-Blocks-advisory, and design-block-unlink tooling
* Real, checkpointed PCB layout work in `cpNode-IOX-broken` (outline through cleanup), using schematic blocks as a placement hint and criticality-ordered routing passes
* Discovering and documenting PCB-domain error/best-practice patterns in DOCTRINE.md, using the new taxonomy label
* Fixing discovered violations in the `cpNode-IOX` sandbox, validating via DRC/parity/netlist checks
* Answering the Handoff-step05 open questions (layout completeness scale, high-value DRC classes, when parity-checking makes sense) from evidence gathered this step
## 5.2. Out of Scope
* Modifying `cpNode-expander-23017` in any way — it is a read-only calibration reference; `cpNode-IOX` is its intended git-managed successor, not a fork to be reconciled with it
* A comprehensive upfront survey of every kicad-cli/jBOM/pcbnew capability — tooling gaps are handled as they're hit during DRC work, not pre-surveyed
* Extending KiCad itself or filing/fixing upstream KiCad bugs (PCB Design Blocks instability is documented and worked around, not patched)
* Committing to a packaged `kicad-primitives` shared library extraction from jBOM — Phase 2 territory per kDoctor's own ARCHITECTURE.md, not triggered by this step alone
* Full-board 100%-routed production completion as a hard requirement — checkpoints stop when they stop teaching us something, not when the board is finished
## 5.3. Dependencies
* Step-04 completion (schematic-complete `cpNode-IOX`/`cpNode-IOX-broken`, tagged `step-04-complete-schematic-checkpoint`)
* jBOM's `pcb_reader.py`/`gerber_service.py` remaining stable enough to depend on informally (path-based reuse, not a version-pinned package)
* KiCad 10.0.1 availability (`kicad-cli`, PCB Editor) on the working machine
## 5.4. Definition of Done
* Pre-work complete: fixture-integrity addendum written; `cpNode-IOX`/`-broken` design blocks unlinked; `.kicad_wks` unversioned-dependency resolved with a documented fix choice; unversioned-external-file-dependency finding captured in DOCTRINE.md
* Footprint-resolvability and Eagle-duplicate-footprint checks built and run against real project data, findings documented regardless of outcome
* PCB-Design-Blocks advisory detector built. Design-block-unlink fixer built and cross-validated against real KiCad output, then explicitly retired as an anti-finding (evidence of underlying bookkeeping instability); all actual design-block unlinking done GUI-only by the human, in both repos.
* Real PCB content exists in `cpNode-IOX-broken` with a non-trivial `kicad-cli pcb drc` finding set (not just empty-board noise), reached via checkpointed commits (commit + captured kDoctor run + assimilation note per checkpoint)
* Each PCB-domain hypothesis pursued this step has a documented verdict (built-and-tested Tier 1/2/3 classification, or an explicit "tried, doesn't work, here's why" disproof) — disproofs count as valid, complete findings
* At least one full [detect→report→fix→validate] loop closes end-to-end on a real PCB-domain finding in the `cpNode-IOX` sandbox
* Handoff-step05's open questions (layout completeness scale, high-value DRC classes, parity-checking cadence) answered from this step's evidence, not left open again
* Tooling inventory documented explicitly: what was reused as-is, what was adapted, what was built new, what was tried and abandoned (with reasons)
* DOCTRINE.md extended with new PCB-domain entries (taxonomy-labeled); CHECKS.md updated to match
* All three repos (kDoctor, `cpNode-IOX`, `cpNode-IOX-broken`) committed, clean, and tagged at a matching `step-05-*-checkpoint`

# 6. Execution Evidence (IN PROGRESS -- updated incrementally, not final)
Tracked live as work happens, per DoD line, so nothing has to be reconstructed from git history at step close. Status: ✅ done, 🔶 partial, ⬜ not started.
## 6.1. Pre-work
🔶 Partial. Design blocks unlinked in both repos (✅ -- `cpNode-IOX-broken` commits `df4e332`, `b868e04`; `cpNode-IOX` commit `5beb28c`; 0 groups remain, ERC clean both repos, cross-validated against KiCad's own GUI output). Still open: Step-04 fixture-integrity addendum not yet written to the Step-04 exit doc; `.kicad_wks` unversioned-dependency not yet resolved; the unversioned-external-file-dependency finding is captured in this plan but not yet in `FIELD-NOTES.md` itself.
## 6.2. New checks built
🔶 Partial. Design-block-unlink fixer: ✅ built, cross-validated, retired as anti-finding (`poc/unlink_design_block.py`; commits `570bac3`, `662c976`). Footprint-resolvability, Eagle-duplicate-footprint, and PCB-Design-Blocks-advisory detectors: ⬜ not yet built.
## 6.3. Real PCB content + checkpoint discipline
✅ Done, ongoing. Three checkpoints so far, each committed with findings in the commit message: `223c7e3` (netlist import -- `invalid_outline` resolved via Board1's own footprint, 0 parity issues, 2 `silk_edge_clearance`), `7c1ebdb` (rough placement -- prior silk findings resolved, board resized 068x80->068x100, 3 new parity issues, new `lib_footprint_mismatch`), `d522a22` (partial routing + resize to 068x100->068x110 -- 22/25 findings traced to one stale-zone-fill root cause, new `courtyards_overlap` tied to Board1's Tyco-mount keepouts, unconnected items 167->74).
## 6.4. Per-hypothesis verdicts
✅ Done, ongoing, all documented in `FIELD-NOTES.md`'s new `## PCB` section (commit `12c4cdc`) plus the design-blocks section (commit `662c976`): duplicate design-block group bookkeeping (error, reported upstream as GitLab #25026), design-block-unlink fixer (anti-finding), zone-fill staleness (Tier 2), footprint courtyards as mechanical keepouts (Tier 3, with field-tested fix-option history), silkscreen board-edge overhang (Tier 2). Note: the silk-overhang entry is missing an explicit taxonomy label line, unlike the other three -- small gap to fix when next touching that entry.
## 6.5. Full detect→report→fix→validate loop
⬜ Not started. Everything so far is detect+report; no PCB-domain finding has been fixed-and-validated in the `cpNode-IOX` sandbox yet.
## 6.6. Handoff-step05 open questions answered
🔶 Partial, answered in conversation/plan narrative but not yet consolidated: layout completeness (checkpoint-until-it-stops-teaching-us-something, not a fixed target) and check-candidate scope (start from DRC, expand from real findings) are settled; parity-checking cadence is still open.
## 6.7. Tooling inventory
⬜ Not started as an explicit list. Material exists to write it: reused as-is (`kicad-cli`, `poc/erc_drc_summary.py`), built new (`poc/unlink_design_block.py`), tried-and-abandoned (the unlink fixer as a *productionized* tool, though kept as a research artifact).
## 6.8. DOCTRINE.md / CHECKS.md updates
🔶 Partial. `FIELD-NOTES.md` (renamed from `DOCTRINE.md`, commit `ab7c42a`) extended with 4 new PCB/design-block entries. `CHECKS.md` not yet touched this step.
