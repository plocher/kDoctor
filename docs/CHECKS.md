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
**Capability profile**: automated checker exists; fixer is `auto` (implemented end-to-end).

### 1-2. ERC/DRC run + grouping + parity
`kicad-cli sch erc --format json --severity-all <sch>` → group by
`(type, severity, excluded)`; list items with positions. Distinguish
active vs excluded vs orphaned-excluded (see CONTEXT: orphan echo).

`kicad-cli pcb drc --format json --severity-all --schematic-parity
<pcb>` → three sections: `violations`, `unconnected_items`,
`schematic_parity`. Parity is where footprint/field/net drift shows up
after schematic edits.

**Step-05 additions**: nearest-known-RefDes + distance annotation for
ownerless items (vias, bare tracks) computed directly from the same
project file, since a raw coordinate alone doesn't locate a finding for
a human; a provisional (not source-verified) worksheet zone reference
for schematic-mode findings; a distinct benign/acknowledged section for
excluded violations that carry a rationale comment, separate from both
active findings and exclusion-hygiene warnings; and unifying
`unconnected_items` through the same excluded/hygiene/benign
classification as `violations` (they previously bypassed it entirely,
so an unconnected item excluded without a comment produced no HYGIENE
signal). See `FIELD-NOTES.md`'s Reporting section for the underlying
report-shape doctrine (severity bucketing, don't itemize bulk
in-progress-routing noise, etc.).

**POC**: `poc/erc_drc_summary.py` (partial — detector+reporter only, needs fixer/validator)
**Capability profile**: automated checker exists; fixer response depends on finding class (`manual-mechanical` for known recipes, `manual-thinking` when intent is ambiguous).

### 19. Sch/PCB title-block field agreement
For each of Company, Comment9 (status), Issue Date, Comment1
(designer), and Comment2 (summary), compare the schematic's and PCB's
title-block copies directly instead of resolving `sch_value or
pcb_value` (which silently hides disagreement as long as one side is
non-empty). Flags a mismatch when both sides are non-empty and differ.
Not every field's disagreement carries the same weight -- `Comment9`
can legitimately reflect normal revision-lifecycle asynchrony rather
than an error; see `FIELD-NOTES.md`'s Reporting section for the
corrected, per-field framing.

**POC**: `poc/check_metadata_conventions.py` (`_check_field_agreement`)
**Capability profile**: automated checker exists; fixer is `manual-thinking` (human chooses the authoritative value).

### 20. PCB footprint-vs-library drift
Compares each placed PCB footprint's pads, footprint-local drawing
primitives, and attrs against its current `.pretty` library master --
structured field comparison, not raw text, after normalizing two real
serialization gotchas found this step: KiCad composes a footprint's
placement rotation into each pad's own angle field (not its x/y), and
`(fill none)`/`(fill no)` are functionally-equivalent synonyms across
KiCad versions. Also resolves the originally-separate
"footprint-resolvability" check item as a byproduct: `UNRESOLVED_LIBRARY`
(library not in fp-lib-table, unsupported format e.g. Eagle `.lbr`, or
path not a `.pretty` directory) and `MISSING_LOCAL_OR_PARENT`
(footprint file not found in the resolved library) fire whenever a
placed footprint's library reference doesn't resolve -- see the
pruned-checks note below for why a separate standalone tool wasn't
built for that.

**POC**: `poc/check_footprint_library_drift.py` + `poc/services/footprint_lineage_service.py`
**Capability profile**: automated checker exists; fixer is `manual-thinking` (house-standard judgment: instance vs. library master).

### 21. Embedded worksheet (.kicad_wks) drift
When a project's `page_layout_descr_file` is a `kicad-embed://<name>`
URI, KiCad has copied the referenced `.kicad_wks` bytes directly into
the schematic at embed time -- a frozen snapshot, not a live link.
Decodes the embedded blob (base64 of a Zstandard-compressed stream,
reverse-engineered; no KiCad documentation found describing the
format) and diffs it byte-for-byte against the canonical source file,
rather than trusting the embedded `(checksum ...)` field (algorithm
never identified). Reports `CANONICAL_MISSING` when the canonical
source can't be found at all. Also carries a separate, additive
`canonical_under_version_control` signal (check #23) -- whether the
canonical file itself resolves inside a git work tree; detection only,
since moving a canonical KiCad library/template under version control
is out of scope for this checker (see check #23 and `FIELD-NOTES.md`).

**POC**: `poc/check_embedded_wks_drift.py` + `poc/services/embedded_wks_service.py`
**Capability profile**: automated checker exists; fixer is `manual-mechanical` (known GUI re-embed workflow, not CLI-scriptable yet).

### 22. Symbol-lineage `extends`-inheritance resolution
`poc/services/symbol_lineage_service.py` (pre-existing, Step-04-era)
had a real bug: KiCad's `(extends "Base")` symbol-inheritance feature
means a derived library symbol carries only property overrides, no
pins/graphics of its own -- unresolved, this read as "library symbol is
broken" (0 parent pins) rather than what it actually was. Fixed by
recursively resolving the `extends` chain before pin/property
comparison, in both the coarse match/drift classification and the
detailed diff. Also generalizes: any symbol whose parent uses `extends`
now compares correctly instead of always appearing drifted.

**POC**: `poc/services/symbol_lineage_service.py` (`_resolve_extends_block`, `_has_extends`)
**Capability profile**: automated checker exists; fixer is `auto` (parser fix implemented).

### 23. Canonical worksheet source under version control (informational)
Independent, additive signal alongside check #21's embedded-wks drift
detection: whether the canonical `.kicad_wks` source resolves inside a
directory tree with a `.git` entry (walking up from the resolved,
symlink-following path). Detection only -- moving a canonical KiCad
library/template into version control is explicitly out of scope for
this checker; the finding exists so the fact is visible, not so it can
be auto-remediated. Confirmed empirically (Step-05 closeout,
2026-07-28): the real canonical `SPCoast.kicad_wks`
(`~/Dropbox/KiCad/SPCoast.kicad_wks`, which both `cpNode-IOX`'s and
`cpNode-IOX-broken`'s `page_layout_descr_file` resolve to via a symlink)
has no `.git` anywhere in its parent chain --
`canonical_under_version_control=False` for both real fixtures.

**POC**: `poc/services/embedded_wks_service.py` (`_is_under_version_control`,
`EmbeddedWksRecord.canonical_under_version_control`) + `poc/check_embedded_wks_drift.py`
**Capability profile**: automated checker exists; informational signal only (no fixer by scope).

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
**Capability profile**: automated checker exists; fixer is typically `manual-thinking` (restore path or accept orphaning).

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
**Capability profile**: automated checker exists; fixer is mixed (`manual-mechanical` to re-sync, `manual-thinking` to choose source of truth).

## Checks from founding session (manually proven)

### 3. Netlist snapshot + two-section diff
`kicad-cli sch export netlist --format kicadsexpr` → diff the
`(nets …)` section for connectivity AND the `(components …)` section
for value/footprint/field regressions. The components diff caught two
silent BOM regressions the nets diff could not see.

**Capability role**: validator primitive (used by other checks).

### 4. Duplicate reference detection
Grep `(property "Reference" "…")` occurrences, `sort | uniq -d`;
cross-check the `(instances … (reference …))` blocks. Cheap corroborer:
netlist export's "annotation errors" stdout warning.

**Capability profile**: automated checker exists; fixer is typically `manual-mechanical` (annotation workflow).

### 5. Orphan sheet-file detection
Referenced set: `Sheetfile` properties walked from the root sheet.
Disk set: `*.kicad_sch` in the project dir. Candidates = disk − referenced.
Before declaring dead: grep the whole projects tree for the filename;
bare-filename refs resolve against the *referencing* project's folder,
so a same-named file elsewhere does not protect the local orphan.

**Capability profile**: automated checker exists; fixer is `manual-mechanical` (user-confirmed deletion).

### 6. Exclusion hygiene
Every entry in `.kicad_pro` `erc_exclusions`/`drc_exclusions` must
carry a non-empty comment (2nd array element). Flag stale exclusions
(present in the file but matching no live violation).

**Capability profile**: automated checker exists; fixer is mixed (`auto` for stale-removal candidates, otherwise `manual-mechanical` for comment/remediation choice).

### 8. Pad-without-pin parity (EP / NC audit)
Compare footprint pad numbers against symbol pin numbers per
component. Classes: exposed pads (should be stacked same-net pins in
the symbol — real electrical/thermal risk) vs genuine NC pins (benign;
symbol should carry an `unconnected`-type pin to silence F8 warnings).
Signal source today: F8 update report warnings; direct detection:
netlist `libparts` pins vs board pad lists.

**Capability profile**: automated checker exists; fixer is `manual-thinking` at the EP-vs-NC classification boundary.

## Design-only checks (discovery targets)

### 9. Off-grid artifact detection
Wire segments shorter than a threshold (the 0.0127 mm sliver class);
wire endpoints / pin positions not on the 50 mil grid. Primary victim
population: Eagle imports.

**Capability profile**: checker recipe exists (no code yet); projected fixer is `manual-mechanical` ("run Align to Grid").

### 10. Library dependency audit
Collect `lib_id` prefixes from the schematic; verify each against the
configured sym-lib-table(s). Detects the cache-only "works until it
doesn't" state (Group 1 of the founding session).

**Capability profile**: checker recipe exists (no code yet); projected fixer is `manual-mechanical` (guided remap workflow).

### 11. sch↔pcb title-block drift
Already prototyped in kproj `docs/phase1/audit-rerun/audit.py`
(rev/date/title disagreement, placeholder detection, convention
checks). Merge candidate — same engine, different domain.

**Capability profile**: checker recipe exists (no code yet); projected fixer is `manual-mechanical` (sync guidance).

### 12. Preconditions (file-lock detection)
Refuse (or warn) when the project is open in KiCad: lock-file
detection exists in jBOM (`ProjectContext.is_locked`). File edits with
the GUI open risk silent overwrite.

**Capability profile**: automated checker exists; fixer is not applicable (precondition gate).

### 13. Symbol-swap safety pre-check
Before a Change Symbol operation: compare pin count/positions between
the embedded cache copy and the replacement library symbol. Identical
geometry → zero wire risk; differing geometry → warn that wires will
detach (the GND-swap lesson).

**Capability profile**: checker recipe exists (no code yet); projected fixer is `manual-thinking` (geometry risk assessment).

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

**Capability profile**: checker recipe exists (no code yet) and is mechanically computable from net driver count; projected fixer is `manual-mechanical`.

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
  discovery — checker currently missing (subgraph-isomorphism); a real design-only
  discovery target if ever pursued, distinct from #14-15's tractable slice.

### PCB-domain checks explicitly pruned or deferred (not discovery targets)
Evaluated during Step-05 (PCB Development Pathfinding) and either
deliberately not built, or built and then retired -- captured here in
detail so a future spike doesn't have to re-derive the reasoning:
- **PCB Design Blocks usage advisory** — dead end, not pursued. KiCad
  10's PCB Design Blocks feature is too fragile/immature to be a
  supported feature for this initial kDr effort: the same
  repeated-instance/annotation-collision fragility that grounded the
  schematic-side design-block-unlink fixer's retirement as an
  anti-finding (see #14-15 and `FIELD-NOTES.md`'s Design-blocks
  section) applies at least as strongly on the PCB side, which has had
  far less real-world hardening. Revisit only if/when KiCad's own
  Design Blocks feature matures.
- **Footprint-resolvability as a standalone tool** — superseded, not a
  gap. Originally scoped as its own checker (every real symbol's
  Footprint property must be non-empty and resolve against
  `fp-lib-table`); check #20's `UNRESOLVED_LIBRARY`/
  `MISSING_LOCAL_OR_PARENT` states already cover this need as a
  byproduct of drift detection, applied post-placement. A schematic-side,
  pre-placement version of this check was not built separately, since
  KiCad's own netlist-import/Update-PCB-from-Schematic step already
  gates it in practice (a symbol with an empty or unresolvable
  Footprint field can't produce a placed PCB instance in the first
  place).
- **Eagle-duplicate-footprint checker** — partially explored, not built
  as a dedicated tool; a real remaining gap, not a dead end. This step
  investigated Eagle-descended footprints along three paths: the
  symbol-side analog (`SPCoast-eagle:+5V`, never remapped to
  `power:+5V`, blocked on a real 2.54mm pin-offset between the two
  symbols -- still open); footprint-library serialization artifacts
  across 6 Eagle-import-descended project libraries (the
  `generator_version`-correlated `fill none`/`fill no` root-cause work
  under check #20); and a bounded affinity-data pass importing two real
  MRCS-family Eagle boards via `kicad-cli pcb import --format eagle`,
  which confirmed a distinct structural artifact (Eagle-imported
  footprints carry bare, unqualified names -- no `Library:` prefix at
  all, already caught incidentally by check #20's `UNRESOLVED_LIBRARY`
  state), several high-confidence duplicate candidates backed by real
  pad-geometry data (`LED3MM`, `TO92-CBE`/`EBC`, locking pin-header
  variants, the MRCS logo silkscreen), an explicit false-positive
  calibration case (`G5V-2` vs. SPCoast's `G2RL-2` -- name similarity
  alone is not a sufficient duplicate signal), a distinct
  "placeholder-footprint" finding type (`dummyfp0`/`dummyfp1`), and a
  repeatable scaling procedure now explicitly informed by jBOM's
  `sophisticated_inventory_matcher.py` signal-voting scorer and
  `package_matching.py`'s package-family table -- both directly
  portable to this domain per the user's own suggestion. Full writeup:
  `FIELD-NOTES.md`'s "Eagle-imported footprints carry real, findable
  duplication" doctrine entry (PCB section). Still not built as a
  dedicated tool -- left for a future spike.
- **KiCad bug report for the `fill none`/`fill no` serialization
  inconsistency** — investigated, then explicitly not filed. Verified
  empirically (direct Eagle-board import test + `generator_version`
  correlation across 6 libraries, 100% consistent) that this is a
  KiCad 8.0-era save-format artifact already fixed by version 10.0.1 --
  no current bug exists to report. Resolved as a checker-side
  normalization instead (check #20).

## Extensibility foundation

Phase 1 spike aims to establish patterns that enable ongoing evolution:

- **Plugin/registry architecture**: new detectors, reporters, fixers, validators can be added without modifying core engine
- **Problem shape vocabulary**: standardized metadata describing detected issues enables fixer marketplace matching
- **Confidence scoring**: fixers declare confidence levels; framework handles filtering and voting
- **Incremental automation**: checks may start with `manual-mechanical` or `manual-thinking` fixers, then evolve toward `auto` fixers as confidence grows
- **Learning from usage**: capture which fixes users accept/reject to refine voting logic

Discovery goal: what primitives and contracts make this extensibility natural rather than bolted-on?
