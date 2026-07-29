# 1. Introduction
## 1.1. Project/Component Working Name
kDoctor Step-03: Design-Block Check Family
## 1.2. Author/Supplier
John Plocher (direction, scoping, review) with Oz/Warp agent (research, drafting, implementation)
## 1.3. Date of This Document
2026-07-20 -- finalized; see §5.4 for the evidence this closes against.
## 1.4. Document Role
This is the **exit document** for kDoctor Step-03: durable, not superseded. `docs/Handoff-step04.md` is the paired **entry document** for Step-04 -- terse, ephemeral (superseded by each subsequent step's entry document), and it links here for rationale rather than restating it. See `docs/plans/README.md` for the convention.

# 2. Project Summary
## 2.1. Project Description
Evaluate the vulnerability surface exposed by KiCad design blocks and add the initial design-block check family to kDoctor, informed by the artifacts produced from converting a proven subcircuit (the `cpNode-IOX-broken` power supply) into a reusable design block.
## 2.2. Problem Summary
`Handoff-step03.md`'s next-wave TODOs asked kDoctor to: (1) convert the `cpNode-IOX-broken` power supply into a reusable design block, (2) re-run checks and capture reports, (3) add design-block checks to the kDoctor check family, then (4) repeat for I2C/Expander/Connector blocks. Item (1) is human-driven (KiCad GUI, Save-As-Block) -- not something kDoctor should automate; the agent's job is to analyze the resulting before/after KiCad artifacts to discover and formalize the checks, doctrine, and report shapes specific to design blocks (items 2-3). This mirrors the existing founding-session methodology (human drives GUI edits, kDoctor/agent observes and codifies).

# 3. Proposed Changes
## 3.1. Technical Description
### Discovery: the conversion was already underway by hand
The human had already used KiCad's GUI to save the power supply subcircuit as a reusable design block:
* Registered library: `SPCoast` block library (`design-block-lib-table` → `/Users/jplocher/Dropbox/KiCad/projects/SPCoast.kicad_blocks`), containing `Power Supply.kicad_block/` (`Power Supply.json` metadata + `Power Supply.kicad_sch` content: LM78M05 regulator, reverse-polarity P-FET protection, connectors, LED, decoupling caps).
* `cpNode-IOX-broken/cpNode-IOX.kicad_sch` contains a top-level `(group "Power Supply" (lib_id "SPCoast:Power Supply") (members ...))` wrapping the placed instance -- uncommitted, and the project was locked/open in KiCad at the time (`~cpNode-IOX.kicad_pro.lck` / `~cpNode-IOX.kicad_sch.lck` present).
* `cpNode-IOX/cpNode-IOX.kicad_sch` (the clean companion, last committed at `step-02-metadata-worksheet-checkpoint`) still has the equivalent power components *without* the group/lib_id linkage.

The `group`+`lib_id` tag makes one thing directly checkable: whether the *grouped instance's own content* has since drifted from the currently registered block. It does **not** make "could this ungrouped region become a block" or "are these two projects in sync" checkable -- see §5.2 Out of Scope for why those were pruned.

### Checks added (design-level)
Anchored to design concepts first, in the same house style as `CHECKS.md`/`DOCTRINE.md` -- implementation (service methods, CLI flags) below exists only to serve these.

#### Check: Design-block registration hygiene
* **Detects**: for a block the checked project actually references via a `group`'s `lib_id`, its metadata (`<Name>.json`) is empty/placeholder, its sibling `.kicad_sch` is missing, or its name violates project naming convention. Deliberately scoped to referenced blocks only; sweeping an entire library for all blocks unused by one project is not actionable when a robust design-block library may contain many blocks intentionally irrelevant to that project.
* **Why it matters**: an incomplete block library entry looks reusable but silently fails downstream -- discovered broken only when someone actually tries to place or update it. Scoping to referenced blocks means every finding is about something this project actually depends on.
* **Checker**: automated-checker-exists (deterministic detection).
* **Fixer**: none yet -- user edits the block's `.json`/name directly; an `auto` fixer is plausible once naming conventions stabilize.

#### Check: Broken block reference
* **Detects**: a schematic `group`'s `lib_id` doesn't resolve to any registered library/block on disk.
* **Why it matters (reporter angle)**: the design-block analog of the founding session's `lib_symbol_issues` finding -- the placed content still works today (copied in at placement, not live-linked), so the instance is now a silently orphaned copy: it can no longer be diffed against or updated from its source, and drift accumulates unnoticed. Root cause is almost always a moved/renamed/deleted block folder or a `design-block-lib-table` edit.
* **Checker**: automated-checker-exists (deterministic detection).
* **Fixer**: none yet -- `manual-thinking` judgment call (re-register the missing library, re-point the `lib_id`, or knowingly accept the orphaned copy).

#### Check: Design-block instance drift
* **Detects**: a placed group's current symbol content (values/footprints/internal wiring) has diverged from the canonical block's own `.kicad_sch`.
* **Why it matters (reporter angle)**: the centerpiece check -- direct analog of `symbol_lineage_service`'s drift detection, generalized from one symbol to a whole reusable subcircuit. Catches silent local edits never pushed back to (or pulled from) the shared block: a "looks fine, quietly wrong" defect, exactly kdoctor's mission.
* **Checker**: automated-checker-exists (the diff itself is deterministic; deciding which side is "correct" is a judgment call).
* **Fixer**: none yet -- `manual-mechanical`/`manual-thinking` guided workflow (re-sync instance from block, or promote the local edit back into the block), same GUI-driven shape as `restore_link`/`update_from_parent` in symbol lineage.

### Scoping principle
Only build checks for **user-caused, user-fixable** issues within a **single project**. Pruned explicitly: anything that only exposes KiCad's internal bookkeeping (UUIDs the user never sees or edits), and anything requiring visibility across multiple projects (kdoctor's scope for this spike is one project at a time; the companion-repo setup is our own testbed methodology, not a pattern real single projects use -- real cross-design consistency belongs to KiCad Variants, which is explicitly off-roadmap).

### Implementation
#### Service: `poc/services/design_block_service.py`
`DesignBlockService`, following the existing service pattern:
* `list_registered_libraries()` -- parse `design_block_lib_table` (sexpr) → library name/uri pairs.
* `find_linked_groups()` -- scan a project schematic's top-level `(group "<name>" (uuid ..) (lib_id "<Lib>:<Block>") (members ...))` constructs.
* `resolve_block_metadata(lib_id)` -- resolve `Library:Block` to metadata, or `None` if unresolvable (a broken reference).
* `check_broken_references()` / `check_referenced_block_hygiene()` -- the two hygiene-family checks above.
* `compare_instance_to_block(group)` / `check_instance_drift()` -- resolve a group's member UUIDs to their symbol content and diff against the canonical block's own content; direct analog of `symbol_lineage_service.py`'s drift detection at group granularity.

All dataclasses frozen, type-hinted, docstrings on public methods per project rules. Explicitly **not** built: dangling-member/UUID-integrity checks (KiCad-internal bookkeeping, no user visibility or control) and any "does an ungrouped region match a catalogued block" discovery (checker-missing subgraph-matching problem -- see §5.2 Out of Scope).

#### CLI: `poc/check_design_blocks.py`
Thin argparse adapter (mirrors `check_local_symbol_overrides.py` style): `--schematic PATH` (repeatable), `--design-block-lib-table` (default: standard macOS KiCad 10 prefs path, overridable). Output finding codes: `design_block_metadata_missing`, `design_block_naming_convention`, `design_block_reference_broken`, `design_block_instance_drift` -- neutral pass/fail + evidence per `Spike1.md`'s policy layer (classification into ignore/warning/error stays a later layer, not built here). Prints `findings=<n>` plus `[code] message` lines, matching `check_metadata_conventions.py`'s output convention.

#### Tests: `poc/tests/test_design_block_service.py`
Small synthetic sexpr fixtures (not the real Dropbox files), using `unittest` (see §4.1 -- `pytest` is not installed). 11 tests covering: library-table parsing, referenced-block metadata parsing (missing/placeholder description, missing sibling schematic), group/lib_id detection, broken-reference detection, and instance-drift detection (matching, hand-edited-value, and added/removed-symbol fixtures). All passing.

#### Docs updates
* `docs/CHECKS.md`: added checks #14 (registration hygiene + broken reference audit; automated checker exists) and #15 (instance drift; automated checker exists, fixer mixed manual-mechanical/manual-thinking), plus an explicit "pruned or deferred" note under Design-only checks.
* `docs/DOCTRINE.md`: added a "Design blocks" section with three doctrine entries (block reference resolution, referenced-block metadata, instance sync), each written with the CONTEXT.md-style real-world-problem/consequence/root-cause narrative plus a **Reproduction (failure injection)** subsection.
* `docs/plans/README.md` + this file: the entry/exit document convention and its first exit document.
* `docs/Handoff-step04.md`: the terse entry document for Step-04, pointing here for rationale.

#### Reports capture
Ran the new checker (read-only) against both `cpNode-IOX` and `cpNode-IOX-broken` first, before any fixer/GUI work (see §5.4 for results). This bullet originally read "no `.kicad_*` files touched, no commits/tags made anywhere" -- true only for that initial read-only pass. The step did not stop there: it went on to apply fixers and GUI-driven fixes to reach a fully clean state, then commit and tag all three repos (explicitly requested) -- see §5.4's sequencing-correction note for the full account.

## 3.2. Interfaces
* **Exported -- CLI**: `poc/check_design_blocks.py` -- flags, output format, and the finding codes listed above.
* **Exported -- library**: `DesignBlockService`'s public method signatures (§3.1 Implementation) -- the surface other POC scripts could import, mirroring `SymbolLineageService`.
* **Imported**: KiCad's `design_block_lib_table` sexpr format (version 7 observed); `<Name>.kicad_block/<Name>.json` metadata schema (`description`/`keywords`/`fields`); `.kicad_sch` `(group ... (lib_id ...) (members ...))` grammar (KiCad 10, schematic version `20260306` observed). None of these are contracts kDoctor controls or versions -- see §4.2 Compatibility.
* **Resolved**: continue the existing regex/brace-matching idiom (as in `symbol_lineage_service.py`/`check_metadata_conventions.py`), not jBOM's `sexpdata`-based `common/sexp_parser.py`. Confirmed at implementation time: neither `sexpdata` nor the `jbom` package is installed in this environment, so adopting it would add a new runtime dependency, contradicting §4.1's "no new runtime dependencies" stance. The `group`/`members` construct is handled with the same balanced-paren block extraction helper already proven for `lib_symbols`.

# 4. Technical Considerations
## 4.1. Security / Dependencies
No new runtime dependencies: confirmed at implementation time that `poc/services/symbol_lineage_service.py` is actually self-contained (regex/brace-matching only, no live jBOM import despite the parallel naming), and neither `sexpdata` nor the `jbom` package is installed in this environment -- so this checker stays Python-stdlib-only, including tests (`unittest`, since `pytest` isn't installed either). No hardware/OS dependency beyond the existing macOS KiCad-prefs-path default (already overridable via CLI flag). Risk: hand-parsing KiCad's design-block file formats via regex/brace-matching is fragile against future KiCad format-version bumps -- design blocks are a newer, less battle-tested KiCad feature than symbols or sheets.
## 4.2. Compatibility
Purely additive: no existing checker, service, or doc was modified in a breaking way, only appended to. Coupled specifically to KiCad 10's design-block file schema as observed (`design_block_lib_table` version 7, `.kicad_sch` version `20260306`) -- not validated against KiCad 9 or a future KiCad 11 design-block schema. This coupling is inherent to the feature being new; flagged here, not solved in this pass.
## 4.3. Design and Architectural Items Being Addressed
jBOM-style Functional Services pattern (one class per capability, thin CLI adapter); the neutral `Finding(code, message)` shape carried over from existing checkers; the CONTEXT.md-style doctrine narrative + Reproduction-recipe requirement (the "reporter pattern") applied to a new check family for the first time; the entry/exit document convention (this file + `docs/Handoff-step04.md`) established for the first time, for reuse by every future unit of kDoctor pathfinding work.

# 5. Scope
## 5.1. In Scope
* `DesignBlockService` + `poc/check_design_blocks.py` implementing exactly the three actionable checks in §3.1 (referenced-block registration hygiene, broken reference, instance drift). **Done.**
* Unit tests (`poc/tests/test_design_block_service.py`) for all three checks against synthetic fixtures. **Done -- 11/11 passing.**
* `docs/CHECKS.md` and `docs/DOCTRINE.md` entries for this check family, written with the reporter pattern. **Done.**
* `docs/plans/README.md` (entry/exit document convention) and this file (Step-03's exit document). **Done.**
* `docs/Handoff-step04.md` as the terse entry document for Step-04. **Done.**
* One read-only run of the new checker (plus the existing `check_metadata_conventions.py`) against both `cpNode-IOX` and `cpNode-IOX-broken`, with fresh reports saved to each project's `reports/` dir. **Done -- see §5.4.**

## 5.2. Out of Scope (pruned or deferred, with rationale)
* **Unused registered blocks** (full-library sweep against one project) -- pruned. Not actionable, same shape as "287 unused library symbols": a robust library will contain many blocks a given project has no reason to use.
* **Dangling group-member UUIDs / group structural sanity** -- pruned. UUIDs are KiCad's internal bookkeeping; the user has no visibility or control over them, so a finding here isn't user-actionable.
* **Cross-project / cross-instance consistency and sibling-companion parity** -- pruned from this check family's scope. `cpNode-IOX`/`cpNode-IOX-broken` are siblings only as kdoctor's own before/after testbed; real single KiCad projects don't have a sibling to compare against. Real cross-design consistency is what KiCad Variants are for, which is explicitly off-roadmap.
* **General "ungrouped subcircuit matches a catalogued block" discovery** -- checker-missing, `manual-thinking`-at-best (agent-wall) subgraph-isomorphism problem; belongs in `CHECKS.md`'s design-only/discovery-targets section, not built now.
* **Schematic↔PCB design-block parity** -- on the roadmap, but deferred: sequenced for after the schematic side is "complete," not part of this pass.
* **I2C / Expander / Connector block extraction** -- deferred until this first design-block check slice is validated.

~~Actually placing the `SPCoast:Power Supply` block instance into `cpNode-IOX`~~ and ~~any git commits or checkpoint tags~~ were originally listed here as out of scope (correct for the plan's initial slice), but the step didn't stop at that slice -- both happened before exit, once explicitly requested. See §5.4's sequencing-correction note. Scope boundaries described elsewhere in this section (unused blocks, UUID integrity, cross-project consistency, sch↔PCB parity, general block-candidate discovery) still hold.

## 5.3. Dependencies
* The human's Save-As-Block conversion of the power supply subcircuit (already done before this step started) -- this step's checks are validated against that artifact; a material shape change would require re-validation.
* `cpNode-IOX-broken` becoming unlocked/committed before its `reports/` dir can be safely and meaningfully updated with post-conversion findings (it was locked/open in KiCad, with uncommitted schematic changes, for the duration of this step).
* Stability of `docs/CHECKS.md`/`docs/DOCTRINE.md`'s existing entry format, which this step extends rather than redefines.
* None on the I2C/Expander/Connector block work -- that depends on this step, not the reverse.

## 5.4. Definition of Done
The stage is done: we evaluated the vulnerability surface exposed by KiCad design blocks and identified the initial kDoctor capabilities needed to report and eventually fix those vulnerabilities.

Evidence:
* Design-block checks were added and documented with detection, reporting, and fixer/validator requirements for: referenced-block registration hygiene, broken block references, and design-block instance drift.
* Each documented check explains the real-world problem, consequence, likely root cause, and failure-injection recipe that scopes its future fixer/validator (`docs/DOCTRINE.md`, "Design blocks" section).
* The proof-of-concept checker produces neutral pass/fail findings for those capabilities: 11/11 synthetic-fixture unit tests pass, and a real-world run against the current power-block artifact confirms it behaves as expected -- `cpNode-IOX-broken`: `linked_groups=1` (`Power Supply`, 86 members), `findings=0`.
* **Sequencing correction (post-initial-exit)**: the first pass of this step built the design block directly on `cpNode-IOX-broken`'s stale, never-reset content, carrying forward step-2 debt (stale connector/MOSFET pin typing, missing PWR_FLAGs, unfixed metadata) that should have been retired at step 2's own clean exit. That debt was fixed, but in the wrong place -- in `-broken` directly, rather than in a `clean`-side sandbox copy, which would have left `-broken` as a valid permanent "before" fixture. Corrected: since step 3 introduced zero new defects of its own (design-block checks were clean from the start), `-broken` and `clean` correctly converge to identical content; `cpNode-IOX` was synced from `-broken` and now also shows `linked_groups=1`, `findings=0` across design-block/ERC/metadata checks. The corrected entry/during/exit lifecycle (see `docs/plans/README.md`) applies from Step 4 onward.
* `docs/Handoff-step04.md` exists and accurately prompts the next pathfinding session from the evaluated vulnerability surface, not merely from an implementation inventory.
* No `.kicad_*` file was hand-edited outside the established checker/fixer/GUI mechanisms; all changes across both projects and kDoctor are committed and tagged `step-03-design-block-checkpoint`.
