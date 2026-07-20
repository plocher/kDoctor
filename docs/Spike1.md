# kDoctor POC Runbook: Dual-Project Use-Case Capture

## Objective
Create a reusable set of realistic user stories/use cases for kDoctor by maintaining two parallel KiCad projects:

- `cpNode-IOX-broken`: intentionally contains detectable issues
- `cpNode-IOX`: same design with issues remediated and validated

This produces concrete “before/after” evidence for future detector→fixer→validator POC work.

## Scope and success criteria
- Each captured issue maps to kDoctor vocabulary:
  - check/doctrine
  - problem shape
  - remediation decision
  - validation evidence
  - automation tier (1/2/3)
- Both projects remain structurally parallel (same functional design intent).
- End state:
  - broken project has curated, explainable defects
  - clean project has those defects fixed
  - findings are session-documented and tagged (`1.0`)

## Project setup
1. Create base project skeleton from empty:
   - `cpNode-IOX`
2. Duplicate to:
   - `cpNode-IOX-broken`
3. Keep both in lockstep by feature slice (power, I2C, outputs, etc.), then diverge intentionally by defect injection in `-broken`.

## Phase 0: defect harvest
1. Survey project corpus under `~/Dropbox/KiCad/projects`.
2. Rank recurring defect classes by frequency and remediation value.
3. Select 8–12 archetypes as primary use-case seeds.
4. Reproduce archetypes in `cpNode-IOX-broken`.
5. Apply doctrine-aligned remediations in `cpNode-IOX`.

## Functional slices (applied to both projects)
1. Power subsystem
2. I2C + expander control/address
3. Output bank A (8 outputs/jumpers/connectors)
4. Output bank B (8 outputs/jumpers/connectors)
5. Integration polish (labels, silkscreen symbols, docs/meta)
6. PCB floorplan/placement/routing/refinement

After each slice:
- run ERC/DRC/parity-oriented checks
- record deltas and findings

## Defect matrix for `cpNode-IOX-broken`
Seed one or more defects per category (realistic, not random):

1. Power modeling
   - Missing `PWR_FLAG` at passive power entry
   - Improper exclusion instead of root fix
2. Pin electrical typing
   - Connector pin typed as `output`/`power_out` instead of `passive`
3. Symbol ↔ pad parity
   - Pad exists in footprint without symbol pin (EP/NC class)
4. Exclusion hygiene
   - Empty or vague exclusion comment
   - Stale exclusion no longer matching live violation
5. Annotation/reference hygiene
   - Mixed or duplicate power-reference schemes
6. Library/workflow hazards
   - Symbol update/swap that causes value/footprint regression
7. Geometry/import artifacts (optional but valuable)
   - Off-grid sliver/open connection class artifact

Each seeded defect must be reproducible and documented.

## Clean companion rules (`cpNode-IOX`)
For every seeded broken defect, apply the doctrine-aligned fix in `cpNode-IOX`:
- choose remediation from known options
- preserve design intent
- validate closure (ERC/DRC/parity/netlist components+nets as appropriate)

## Per-issue capture template (use-case record)
For each issue pair (broken→clean), record:

- Use case ID (`UC-###`)
- Design slice
- Check/Doctrine reference
- Problem shape
- Where observed (broken artifact location/tool output)
- Fix options considered
- Chosen remediation
- Validation performed
- Result (open/closed)
- Automation tier target (1/2/3)
- Notes for future kDoctor implementation

## User story format (derived from each UC)
For each `UC-###`:

- As a KiCad designer
- I want kDoctor to detect/explain/fix `<issue class>`
- So that I can avoid `<design/manufacturing/workflow risk>`

Acceptance criteria should include:
- detector output shape
- guidance or fix action
- validator proof requirements

## Session cadence
For each slice:
1. Build intended design in both projects
2. Inject/retain target defects in `cpNode-IOX-broken`
3. Remediate in `cpNode-IOX`
4. Validate both
5. Record use-case entries immediately
## Validation baseline contract (explicit, not implicit)
Do not accept KiCad defaults sight unseen. For this spike, baseline validation is defined as follows.
## Hypotheses to validate during Spike 1 (not decisions)
These are working conclusions from interactive exploration and must be validated against real project outcomes before being promoted to doctrine/rules.

1. Checker output should be neutral:
- Checks emit `pass`/`fail` plus evidence.
- A separate classifier/policy layer maps failed findings to `ignore`/`warning`/`error`.

2. kDoctor architecture should be check-centric, not component-centric:
- Checks can be anchored to components, nets, geometry (wires/traces/zones), sheets, or project metadata.
- A common finding shape should support all anchor types.

3. Connector pin-type conformance should be one check with multiple findings:
- One check type can emit per-pin findings (e.g., `J1.1`, `J1.2`, `J1.3`) instead of splitting into multiple checks.
- Grouping may be UI-level (by component/check family), but finding granularity remains per pin.

4. Connector-ontology hypothesis:
- Connector-like symbols are treated as passive contacts by default (including barrel connector contacts), and rail intent is declared via `PWR_FLAG` or true source components.
- Exceptions should be explicit policy overrides, not implicit library drift.

5. Checker execution strategy hypothesis:
- Component-scoped checks should iterate full component pin sets first for deterministic coverage.
- Net-aware context may refine explanation/severity mapping after initial detection.

6. Migration/fixer data movement hypothesis:
- KiCad design blocks are preferred when preserving schematic connectivity and PCB context.
- Where block extraction is not yet automatable via CLI, surrounding validation/fixer pipelines should still be automated.

7. Transfer-tool evolution hypothesis:
- Symbol-only transfer is useful for bootstrap automation.
- Netlist-closure-based transfer of nearby connectivity primitives (wire/junction/label) is the next meaningful capability increment over bounding-box heuristics.

8. Reference-designator ordering hypothesis:
- Designers commonly expect per-prefix sequential numbering starting at 1 (or project convention equivalent), often with deterministic geometric ordering (e.g., top-left to bottom-right by row/column policy).
- Divergence from expected ordering is usually not electrical failure, but it degrades readability, review speed, and cross-tool consistency.
- kDoctor should treat this as a quality/intelligibility check family rather than an ERC/DRC electrical violation.

## Spike-fix implementation nits to preserve
These are practical implementation details discovered during the POC and should feed spike-fix tooling backlog.

1. Library-first symbol remediation:
- When a finding originates from symbol pin typing/metadata, preferred remediation path is symbol library correction + project symbol update.
- Direct micro-edits in `.kicad_sch` local symbol copies are fallback tools for controlled experiments, not default workflow.

2. Causal fix chains are expected behavior:
- Some fixes intentionally reveal next-order findings (example: connector pin normalization can expose missing rail-driver intent).
- This is not regression; spike tooling should represent and explain fix chains explicitly.

3. Non-gating review flow:
- kDoctor presents current-state findings (`Errors`, `Warnings`, `Ignored`) and supports selective user-applied fixes.
- No blocker semantics in this spike flow.

4. Preserve intentional defect pathways:
- `-broken` project artifacts may intentionally retain pre-fix states even when library evolves.
- Spike tooling must keep these scenarios reproducible for detector/fixer validation.

5. Service-first fixer primitives (jBOM-style):
- Prefer explicit capability services over ad-hoc scripts for symbol operations.
- Operational definition (Spike 1): a symbol is in `drift` state when schematic embedded symbol content differs from its current parent library symbol content (`sym != lib`) for any reason.
- Drift is state-based, not provenance-based: either side may have changed first (local edit or library update), and both are treated as the same detector outcome.
- Initial primitive set:
  - `symbol_lineage(symbol)` → classify `local_only`/`matches_parent`/`drifted_local_copy`/`unresolved`.
  - `update_symbol_from_parent(symbol, backend)` → perform “update from library parent”.
  - `restore_symbol_link(symbol, backend)` → alias/facade for restoring local copy to canonical parent linkage.
- Backend strategy:
  - Prefer native KiCad operations when programmatic API/CLI coverage exists.
  - When unavailable, use explicit fallback backend (`sexpr_replace`) with clear provenance in findings/fix logs.
  - Fix operations must honor KiCad project lock files by default and refuse writes when locks are present, unless an explicit override is requested.
- Every fix record should capture backend used so behavior remains auditable and portable.

### 1) ERC/DRC profile lock (v0)
Record and treat the initial KiCad rule profile as an explicit contract:
- ERC included severities: `error`, `warning`, `exclusion`
- DRC included severities: `error`, `warning`, `exclusion`
- ERC ignored checks (template baseline):
  - `single_global_label`
  - `four_way_junction`
  - `simulation_model_issue`
  - `footprint_filter`
- DRC ignored checks (template baseline):
  - `missing_courtyard`
  - `track_not_centered_on_via`
  - `tuning_profile_track_geometries`
  - `footprint_filters_mismatch`
  - `footprint_type_mismatch`

Any change to this profile must be recorded in the use-case notes with rationale and impact.

### 2) Stage-aware pass/fail gates
Validation gates depend on project stage; this avoids false “failures” before relevant artifacts exist.
- Precondition: run empty-artifact filters first and short-circuit non-meaningful checks.
  - Empty schematic: no symbols/instances and no meaningful nets/wires beyond template structure.
  - Empty PCB: no board outline and no placed footprints/tracks/zones.
  - If schematic is empty, report status `empty_schematic`.
  - If PCB is empty, report status `empty_pcb`.
  - If either is empty, run only precondition checks (file integrity, worksheet config, profile lock, report generation smoke test).
  - Do not treat full ERC/DRC closure as a gate until both artifacts cross minimum-content threshold.

- Schematic-only stages (before board creation):
  - ERC must be clean or justified-by-use-case in `cpNode-IOX-broken`
  - DRC findings are still reported as observed
- Early PCB stage (board file exists, no formal outline yet):
  - Report `invalid_outline` explicitly when present
  - Track all other DRC findings normally
- PCB implementation and later:
  - `invalid_outline` must be resolved
  - parity and unconnected findings are treated as first-class defects
  - suppression policy (below) applies fully
### 2a) kDoctor policy layer (all checks, KiCad-shaped)
Policy is not limited to ERC/DRC. Every kDoctor check (including worksheet/title-block and empty-artifact checks) must emit neutral check results:
- `pass`
- `fail`

This policy layer is applied in the `check → report → [policy] → fix → validate` flow.

Policy mechanics:
- Check output includes finding type, scope, and evidence; findings are not pre-classified as warning/error by the checker.
- Policy mapping assigns a disposition for failed findings (`ignore`/`warning`/`error`) per finding type and project stage.
- Users may apply per-finding overrides/exclusions with explicit rationale.
- Exclusions do not delete findings; they change disposition and remain auditable.
- Output presentation uses three review buckets: `Errors`, `Warnings`, `Ignored`.
- kDoctor is not a gatekeeper in this spike workflow; it enables smart inspection and prioritization.
- Users can choose to apply any subset of fixes (none, one, many, or all), and the system should continue reporting current state without blocker semantics.

Initial default mapping (v0):
- `empty_schematic`: `warning` (early), `error` once schematic content is expected by stage plan
- `empty_pcb`: `warning` (early), `error` once PCB implementation stage starts
- `invalid_outline`: `warning` (early PCB), `error` in PCB implementation and later
- worksheet/title-block conformance failures: `warning` early, `error` from Step 2 onward (SPCoast worksheet in use)

### 3) Worksheet/page-attribute conformance
Worksheet usage creates metadata obligations. Add a dedicated check:
- Check: active worksheet file is explicitly set for schematic and PCB (not empty/default unless intentionally chosen).
- Check: required title-block attributes for the chosen worksheet are present and non-placeholder.
- Check: schematic and PCB metadata are coherent (title/rev/date/company conventions aligned).

### 3a) Reference designator sequencing and ordering
Add a dedicated non-electrical quality check family:
- Check: per-prefix numbering continuity (detect missing/duplicate/out-of-policy jumps by prefix, e.g. `R`, `C`, `U`, `J`).
- Check: numbering baseline policy conformance (e.g., start-at-1 unless project policy says otherwise).
- Check: optional geometric ordering conformance for new/renumbered refs (policy-defined scan direction and axis strategy).
- Check: optional scope-aware numbering conformance by user-defined context boundaries:
  - schematic sheet-aware policies (global sequence vs per-sheet reset/range),
  - PCB side-aware policies (shared sequence vs top/bottom partitions),
  - subsystem-aware policies (single global namespace vs per-subsystem namespaces/ranges).
- Output should include:
  - observed ordering pattern
  - policy expectation
  - scope/context evaluated (global, sheet, side, subsystem)
  - concrete outliers (refs and coordinates/instances)
  - optional suggested renumber plan

For Step 2 onward (SPCoast worksheet adoption), define required fields up front and fail validation when missing.

### 4) Reporting artifacts required per validation run
Each validation run must produce and retain:
- ERC JSON report
- DRC JSON report (with `--schematic-parity`)
- Short note of profile version and gate stage

This turns “ran ERC/DRC” into reproducible evidence.

## Suppression burn-down (fix-first, then unignore/unexclude)
Policy:
- Treat ignored severities and exclusions as temporary technical debt, not stable end state.
- For each ignored/excluded rule type, follow: detect → classify → fix options → apply remediation → verify → unignore/unexclude.
- Permanent exclusions are allowed only for true physical design intent (for example: intentional courtyard overlap from socket/module stacking or board-edge overhang), and must include specific rationale text.

Prioritized suppression targets (highest expected quality ROI):
- `power_pin_not_driven` and connector pin typing defects
- `missing_courtyard` and `courtyards_overlap` intent cleanup
- `footprint_*_mismatch` and `footprint_link_issues` classes
- `unconnected_items` and `schematic_parity` drift closure

Runbook gate additions:
- No new ignored rules or exclusions unless justified by physical intent.
- Every suppression entry must either:
  - map to a tracked remediation task/use case, or
  - include an explicit physical-intent rationale.
- Clean companion (`cpNode-IOX`) exit criterion is “suppression minimized and justified,” not merely “tool output is quiet.”

## Finalization
1. Confirm:
   - `cpNode-IOX-broken` contains curated detectable findings
   - `cpNode-IOX` is clean per intended checks
2. Create annotated release tag:
   - `git tag -a 1.0`
3. Tag notes include:
   - step-by-step defects found
   - remediations applied
   - validation evidence summary
   - kDoctor POC implications (detector/fixer/validator targets)
