# Check inventory

This catalog represents **initial context for discovery**, not
approved/validated design. Each entry documents what was manually
executed in the founding session or derived from its findings.

Phase 1 spike will use these as starting points, building
detector→reporter→fixer→validator slices driven by real messy KiCad
projects. The checks below seed vertical tracer bullets; new checks
will emerge from project-driven discovery.

**Status vocabulary**:
- **POC implementation exists**: working script in `poc/`
- **Manually proven**: executed successfully in founding session
- **Design only**: derived from session findings, not yet built

## Checks with POC implementation

### 7. Power-reference renumbering (safe auto-fix)
Per-prefix series (`#PWR`, `#3V`, `#FLG`, …), sorted by symbol
position X-then-Y, renamed to KiCad-native `#PWR0<n>` style.
Single-pass mapped regex replacement over exact quoted tokens so
overlapping old/new names cannot cascade; skips digit-less cache
templates. Updates both the property line and the instances line.
Verification: diff shows exactly 2 lines/symbol; zero duplicates;
ERC unchanged; netlist byte-identical.

**POC**: `poc/renumber_power_refs.py` (complete detector→fixer→validator)
**Tier**: 1 (deterministic detection + safe auto-fix)

### 1-2. ERC/DRC run + grouping + parity
`kicad-cli sch erc --format json --severity-all <sch>` → group by
`(type, severity, excluded)`; list items with positions. Distinguish
active vs excluded vs orphaned-excluded (see CONTEXT: orphan echo).

`kicad-cli pcb drc --format json --severity-all --schematic-parity
<pcb>` → three sections: `violations`, `unconnected_items`,
`schematic_parity`. Parity is where footprint/field/net drift shows up
after schematic edits.

**POC**: `poc/erc_drc_summary.py` (partial — detector+reporter only, needs fixer/validator)
**Tier**: 2 (deterministic detection + user-guided fix)

### 14. Design-block registration hygiene + broken reference audit
For every schematic `group` that declares a design-block `lib_id`:
resolve it against the registered `design_block_lib_table`. If it
resolves, flag empty/placeholder metadata (`<Name>.json` `description`),
a missing sibling `.kicad_sch`, or a malformed block name. If it does
not resolve, flag a broken reference — the design-block analog of the
founding session's `lib_symbol_issues` finding: the placed content
still works today (copied in at placement, not live-linked), so nothing
breaks *now*, but the instance is a silently orphaned copy that can no
longer be diffed against or updated from its source. Deliberately
scoped to blocks the project actually references — sweeping a whole
library for blocks one project doesn't use is not actionable (see
`docs/plans/step03-design-block-checks.md`).

**POC**: `poc/check_design_blocks.py` + `poc/services/design_block_service.py`
**Tier**: 1 (deterministic detection)

### 15. Design-block instance drift
Resolve a placed group's member UUIDs to their symbol content
(`lib_id`/value/footprint per symbol), and diff that multiset against
the canonical block's own `.kicad_sch` content. Flags a placed instance
that was hand-edited since adoption without syncing back to (or
re-pulling from) the shared block — the group-granularity analog of
`poc/services/symbol_lineage_service.py`'s single-symbol drift
detection. See `docs/plans/step03-design-block-checks.md` for the
reproduction recipe and full rationale.

**POC**: `poc/check_design_blocks.py` + `poc/services/design_block_service.py`
**Tier**: 1/2 (diff is deterministic; judging which side is "correct" is a fix-time decision)

## Checks from founding session (manually proven)

### 3. Netlist snapshot + two-section diff
`kicad-cli sch export netlist --format kicadsexpr` → diff the
`(nets …)` section for connectivity AND the `(components …)` section
for value/footprint/field regressions. The components diff caught two
silent BOM regressions the nets diff could not see.

**Tier**: Validator primitive (used by other checks)

### 4. Duplicate reference detection
Grep `(property "Reference" "…")` occurrences, `sort | uniq -d`;
cross-check the `(instances … (reference …))` blocks. Cheap corroborer:
netlist export's "annotation errors" stdout warning.

**Tier**: 1 (deterministic detection, overlaps with check #7)

### 5. Orphan sheet-file detection
Referenced set: `Sheetfile` properties walked from the root sheet.
Disk set: `*.kicad_sch` in the project dir. Candidates = disk − referenced.
Before declaring dead: grep the whole projects tree for the filename;
bare-filename refs resolve against the *referencing* project's folder,
so a same-named file elsewhere does not protect the local orphan.

**Tier**: 2 (deterministic detection, user confirms deletion)

### 6. Exclusion hygiene
Every entry in `.kicad_pro` `erc_exclusions`/`drc_exclusions` must
carry a non-empty comment (2nd array element). Flag stale exclusions
(present in the file but matching no live violation).

**Tier**: 2 (detection + guided fix: prompt for comment or remove stale)

### 8. Pad-without-pin parity (EP / NC audit)
Compare footprint pad numbers against symbol pin numbers per
component. Classes: exposed pads (should be stacked same-net pins in
the symbol — real electrical/thermal risk) vs genuine NC pins (benign;
symbol should carry an `unconnected`-type pin to silence F8 warnings).
Signal source today: F8 update report warnings; direct detection:
netlist `libparts` pins vs board pad lists.

**Tier**: 2/3 boundary (requires component knowledge to classify EP vs NC)

## Design-only checks (discovery targets)

### 9. Off-grid artifact detection
Wire segments shorter than a threshold (the 0.0127 mm sliver class);
wire endpoints / pin positions not on the 50 mil grid. Primary victim
population: Eagle imports.

**Tier**: 1 candidate (deterministic detection, guided fix: "run Align to Grid")

### 10. Library dependency audit
Collect `lib_id` prefixes from the schematic; verify each against the
configured sym-lib-table(s). Detects the cache-only "works until it
doesn't" state (Group 1 of the founding session).

**Tier**: 2 candidate (detection + guided remap workflow)

### 11. sch↔pcb title-block drift
Already prototyped in kproj `docs/phase1/audit-rerun/audit.py`
(rev/date/title disagreement, placeholder detection, convention
checks). Merge candidate — same engine, different domain.

**Tier**: 2 candidate (detection + sync guidance)

### 12. Preconditions (file-lock detection)
Refuse (or warn) when the project is open in KiCad: lock-file
detection exists in jBOM (`ProjectContext.is_locked`). File edits with
the GUI open risk silent overwrite.

**Tier**: 1 (deterministic precondition check)

### 13. Symbol-swap safety pre-check
Before a Change Symbol operation: compare pin count/positions between
the embedded cache copy and the replacement library symbol. Identical
geometry → zero wire risk; differing geometry → warn that wires will
detach (the GND-swap lesson).

**Tier**: 3 (requires geometry comparison + risk assessment)

### 18. PWR_FLAG-on-driven-net conflict detection
Before (or after) placing a PWR_FLAG, verify the target net didn't
already have a driver. Real, empirically observed failure mode (Step-04
pathfinding): a PWR_FLAG placed on a regulator's already-correctly-driven
`VO`/output pin doesn't fix an undriven-input finding — it creates a new
ERC `pin_to_pin` conflict (two `Power output`-type pins tied together).
Detector shape: cross-reference `pin_to_pin` violations where *both*
sides are power-output-class pins (`power_out`/PWR_FLAG), and/or
proactively check — before suggesting a PWR_FLAG placement per
CHECKS.md's power-driver doctrine — that the target net's existing
driver count is `0`. See `docs/DOCTRINE.md` "Every rail needs exactly
one driver" (Validation) for the recipe that surfaced this.

**Tier**: 1 candidate (deterministic: net driver-count is already
computable from the netlist export used elsewhere)

### Design-block checks explicitly pruned or deferred (not discovery targets)
Evaluated and deliberately not built as part of checks #14-15 — see
`docs/plans/step03-design-block-checks.md` §5.2 for the full rationale
per item:
- Unused registered blocks (full-library sweep against one project) —
  not actionable, same shape as "287 unused library symbols."
- Dangling group-member UUID integrity — KiCad-internal bookkeeping the
  user has no visibility or control over.
- Cross-project/cross-instance consistency (e.g. the `cpNode-IOX` /
  `cpNode-IOX-broken` companion pair) — that pairing is kdoctor's own
  testbed methodology, not a real single-project pattern.
- Schematic↔PCB design-block parity — on the roadmap, deferred until
  after the schematic side is "complete."
- General "does an ungrouped region match a catalogued block"
  discovery — genuinely Tier 3 (subgraph-isomorphism); a real design-only
  discovery target if ever pursued, distinct from #14-15's tractable slice.

## Extensibility foundation

Phase 1 spike aims to establish patterns that enable ongoing evolution:

- **Plugin/registry architecture**: new detectors, reporters, fixers, validators can be added without modifying core engine
- **Problem shape vocabulary**: standardized metadata describing detected issues enables fixer marketplace matching
- **Confidence scoring**: fixers declare confidence levels; framework handles filtering and voting
- **Incremental automation**: checks start at Tier 2 (user-guided), evolve to Tier 1 (auto-fix) as confidence grows
- **Learning from usage**: capture which fixes users accept/reject to refine voting logic

Discovery goal: what primitives and contracts make this extensibility natural rather than bolted-on?
