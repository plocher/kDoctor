# Field Notes

The kDoctor engineering notebook: what actually happened, what it cost
us to find out, and what to watch for next time. Given a finding,
what is the *correct* remedy, and what should have been done at design
time -- not orthodoxy, just terrain already mapped the hard way.

This document serves as the **north star for automation**. Each
doctrine entry specifies what Phase 1 should work toward automating.
The progression: user reads doctrine manually (version 0) →
detector+reporter built → fixer options implemented → validator proves
safety → full automation achieved.

---

## Power modeling

### Doctrine: Every rail needs exactly one driver

**Overview**: Every power net needs exactly one driver — a regulator's
`power_out` pin or a `PWR_FLAG` — and passive pins (connectors, fuses,
diodes, FETs, module sockets) never count. Drop a PWR_FLAG the moment
you draw power entry through any of these, since they break the driver
chain by construction. Choosing the right fix depends on net topology:
if another power symbol is already on the net, KiCad's own placement
convention gives a safe, computable anchor point (net-reuse-first, per
Step-03/04 pathfinding: export the netlist, find the net containing the
undriven pin, and anchor at any existing power-type symbol's own `(at x
y)` -- power symbols place their pin at local origin, so no geometry
transform is needed); if not, there's no reliable placement primitive
yet (absolute pin-position resolution for an arbitrary multi-pin symbol
is unbuilt), and guessing is worse than asking. A wrong fix is also
easy to create by accident -- placing a PWR_FLAG on an already-driven
net (e.g. a regulator's correctly-`power_out` `VO` pin) doesn't fix
anything; it creates a new ERC `pin_to_pin` conflict (CHECKS.md #18).

**Status**:

| Stage | Status | Confidence | Notes |
|---|---|---|---|
| Checker | automated-checker-exists | — | `power_pin_not_driven` via `kicad-cli sch erc` (CHECKS.md #1) |
| Reporter | automated-checker-exists | — | classifies net name, entry mechanism (connector/passive/FET/regulator), driver count (0/1/2+), net topology |
| Fixer — Add PWR_FLAG, anchor exists on net | manual-mechanical | HIGH | net-reuse-first placement; no geometry transform needed; risk: none (declaration only) |
| Fixer — Add PWR_FLAG, no anchor on net | manual-thinking | — | checker should surface net members as candidates rather than guess a placement |
| Fixer — Change pin type to `power_out` | manual-thinking | MEDIUM | valid when entry is a true source (e.g. barrel jack center pin); risk: affects sibling projects sharing the library symbol |
| Fixer — Add `power_out` pin to component | manual-thinking | LOW | wrong if the component isn't actually a regulator/source; risk: pin-type conflict if multiple drivers result |
| Validator | automated-checker-exists | — | ERC clears; netlist unchanged (declaration-only); confirm net had zero drivers first, else creates a new `pin_to_pin` conflict (CHECKS.md #18) |

---

### Doctrine: PWR_FLAG marks power entry, not a hack

**Overview**: Exclusions are the wrong tool for power errors -- they
silence the checker, and if the real source is later removed, ERC stays
quiet with no signal. A `PWR_FLAG` documents intent directly on the
schematic instead. This complements "Every rail needs exactly one
driver": that entry covers drivers that are simply missing; this one
covers drivers that were faked away with an exclusion instead of
actually added.

**Status**:

| Stage | Status | Confidence | Notes |
|---|---|---|---|
| Checker | checker-recipe-exists | — | needs to cross-reference `power_pin_not_driven`-class ERC exclusions against power nets; today's exclusion-hygiene check doesn't distinguish power-specific exclusions |
| Reporter | checker-recipe-exists | — | would classify the excluded violation (UUID, net name, pin location) and exclusion comment quality (empty/vague/specific) |
| Fixer — Remove exclusion + add PWR_FLAG | manual-mechanical | HIGH | recommended; risk: ERC shows the violation again until the PWR_FLAG is actually placed |
| Fixer — Improve exclusion comment | manual-thinking | LOW | temporary, not recommended; doesn't fix root cause; risk: masks the real problem |
| Validator | checker-recipe-exists | — | confirm exclusion removed from `.kicad_pro` and ERC clears via PWR_FLAG, not via exclusion |

---

## Pin electrical types

### Doctrine: Connector pins are Passive

**Overview**: A connector doesn't drive; whatever is plugged into it
does. Eagle `sup`/`out` directions must be normalized to Passive
during/after import. Set all connector pins to Passive unless
representing a true embedded source, and fix it in the library, not per
instance -- a library-level fix ripples into `lib_symbol_mismatch` on
sibling projects until they update, which is expected fallout, not a
new defect.

**Status**:

| Stage | Status | Confidence | Notes |
|---|---|---|---|
| Checker | checker-recipe-exists | — | needs symbol library + footprint correlation to identify connector symbols with `power_out`/`output` pins |
| Reporter | checker-recipe-exists | — | would classify symbol type (connector/true source/other), pin types found, usage context (power entry/signal/mixed) |
| Fixer — Change pin type to Passive in library | manual-mechanical | HIGH | recommended for connectors; risk: minimal (Update Symbol afterwards moves no pins) |
| Fixer — Keep as `power_out` for true sources | manual-thinking | MEDIUM | exception case (e.g. barrel jack center pin); risk: pin conflict if multiple drivers tied together |
| Fixer — Override per instance | manual-thinking | NONE | wrong, don't do this -- library fix doesn't propagate |
| Validator | checker-recipe-exists | — | library symbol updated; Update Symbol shows no pin movement; ERC clears or converts to expected mismatches |

---

## Symbols vs footprint pads

### Doctrine: Every copper pad needs a symbol pin

**Overview**: Every copper pad needs a corresponding symbol pin, so
pad↔pin association exists and ERC can police accidental wiring.
Exposed pads (EP) -- thermal/electrical pads that should be connected
(FET/regulator packages, pad 9/EP/EPAD naming, no NC marking in the
datasheet) -- need a pin numbered like the pad, named for its net
function (e.g. `D` for drain), type Passive, **stacked** on an existing
same-net pin so no schematic rewiring is needed; risk if missed is HIGH
(floating power pad, thermal failure). Genuine NC pins (datasheet says
NC, e.g. the BAT54 pad 2 pattern) need an `Unconnected`-type pin (may be
hidden); risk if missed is LOW (cosmetic warning only). Distinguishing
the two requires component/datasheet knowledge the checker doesn't
have. Check F8 update warnings ("No net found for component X pad N")
as the design-time habit -- these are real defects, not noise.

**Status**:

| Stage | Status | Confidence | Notes |
|---|---|---|---|
| Checker | checker-recipe-exists | — | today's signal is manual (F8 update warnings); CHECKS.md #8 needs a netlist libparts parser to compare footprint pad numbers vs symbol pin numbers directly |
| Reporter | checker-recipe-exists | — | would classify EP vs genuine-NC using package/naming/datasheet indicators |
| Fixer — Add stacked EP pin | manual-thinking | requires datasheet confirmation | edit symbol, add pin, stack on existing drain/power pin, Update Symbol, route copper |
| Fixer — Add unconnected-type pin (genuine NC) | manual-mechanical | requires datasheet confirmation | edit symbol, add pin type=Unconnected, Update Symbol |
| Fixer — Ignore | manual-thinking | NONE | wrong unless datasheet evidence proves it's safe |
| Validator | checker-recipe-exists | — | F8 warning clears; EP: netlist shows pin + DRC shows pad connected; NC: netlist shows pin type unconnected, pad unnetted |

---

## Library operations

### ~~Known limitation~~: `sym-lib-table` indirection now followed (fixed 2026-07-21)

**The problem** (historical): KiCad 10 introduced nested/indirect library tables --
a `(lib (name "KiCad") (type "Table") (uri ".../template/sym-lib-table") ...)`
entry in a user's own `sym-lib-table` that points at *another*
sym-lib-table file (KiCad's bundled defaults) whose entries merge in.
Standard libraries like `Device`, `Diode`, `Regulator_Linear`, and
`power` typically live in that bundled indirect table, not directly in
the user's own -- so any project using them showed as "library not
resolvable from sym-lib-table" in `check_local_symbol_overrides.py`,
even though the symbols work perfectly in KiCad itself.

**Root cause** (historical): `symbol_lineage_service._parse_sym_lib_table()` only
parsed direct `(type "KiCad")` entries -- it didn't recurse into
`(type "Table")` indirection, and the indirect table's URIs used
`${KICAD10_SYMBOL_DIR}`-style variable substitution that nothing in the
parser expanded.

**Fix applied**: Step-04 TODO#5 implemented both parts: (1)
`_parse_sym_lib_table()` now recursively follows `(type "Table")`
entries and merges their contents with circular-reference protection;
(2) new `_expand_kicad_variables()` helper expands KiCad's `${...}`
path variables (KICAD10_SYMBOL_DIR, KICAD10_FOOTPRINT_DIR, etc.) when
resolving URIs. Verified: the global sym-lib-table now resolves all
225 libraries including Device/Diode/Regulator_Linear/power, with zero
false-positive "library not resolvable" findings.

**Status**: Resolved. Checker/fixer pipeline not applicable -- this was
a parser bug in kDoctor's own tooling, fixed directly; `auto` (the fix
is complete code, not a workflow a user runs).

---

### Doctrine: Change Symbol with all checkboxes unchecked

**Overview**: Leave every update/reset-fields checkbox unchecked when
using Change Symbol, and verify value + footprint survive using a
netlist components diff afterwards. Prefer "change symbols matching
library identifier" for bulk remaps.

**Status**:

| Stage | Status | Confidence | Notes |
|---|---|---|---|
| Checker | automated-checker-exists | — | netlist components diff shows value/footprint changes after a symbol remap (CHECKS.md #3, exists in POC) |
| Reporter | automated-checker-exists | — | classifies change type (value lost/footprint lost/both/fields added), scope (single component/bulk remap) |
| Fixer — Undo and re-run with checkboxes off | manual-mechanical | HIGH | only viable if caught immediately |
| Fixer — Manual restoration | manual-thinking | — | inspect netlist diff, restore from backup |
| Fixer — Prevention check | manual-mechanical | — | not yet built: warn before Change Symbol if checkboxes are enabled |
| Validator | automated-checker-exists | — | netlist components section unchanged except lib_id; value/footprint/critical fields preserved |

---

### Doctrine: Update Symbol preserves instance fields by default

**Overview**: Update Symbol (from library) preserves instance fields by
default, but library default fields can still overwrite them. Always
verify with the same netlist components diff used for Change Symbol.

**Status**: Same checker/reporter/validator as "Change Symbol with all
checkboxes unchecked" above -- automated-checker-exists (netlist
components diff); no fixer options specific to this entry beyond that
doctrine's restoration recipe.

---

### Doctrine: Promoting a cached symbol

**Overview**: To promote an embedded/cached symbol into a real library:
open the embedded copy (Ctrl+E), File → Save As into the target
library. Identical geometry means the subsequent remap is zero risk.

**Status**:

| Stage | Status | Confidence | Notes |
|---|---|---|---|
| Checker | checker-recipe-exists | — | detector for cache-only symbols exists in CHECKS.md #10's design, not yet built |
| Fixer — Save As into target library, then remap | manual-mechanical | HIGH | zero risk when geometry is identical between the cached copy and the promoted library symbol |

---

### Doctrine: After Eagle import, remap + align to grid

**Overview**: Remap symbols to maintained libraries promptly after an
Eagle import, and run Align Items to Grid. Half-mil offsets surface
years later as phantom opens if left unaddressed.

**Status**:

| Stage | Status | Confidence | Notes |
|---|---|---|---|
| Checker | automated-checker-exists | — | off-grid artifact detection (CHECKS.md #9) |
| Checker | checker-recipe-exists | — | library dependency audit (CHECKS.md #10), not yet built |
| Fixer — Align Items to Grid | auto | HIGH | mechanical KiCad GUI action, safe to run directly |
| Fixer — Remap to maintained library | manual-mechanical | — | guided remap workflow once library dependency audit exists |

---

## Exclusions

### Doctrine: Legitimate only for physical design intent

**Overview**: Exclusions are legitimate only for **physical design
intent** DRC cannot know -- socketed modules stacking courtyards, edge
connectors overhanging board outline -- and always require a comment.
An exclusion without one, or one that no longer matches any live
violation, is hygiene debt rather than a documented decision.

**Status**:

| Stage | Status | Confidence | Notes |
|---|---|---|---|
| Checker | automated-checker-exists | — | exclusion hygiene (CHECKS.md #6): missing/empty comments in `.kicad_pro` exclusions |
| Reporter | automated-checker-exists | — | classifies exclusion type (ERC/DRC), violation type, comment quality (empty/generic/specific), staleness (matches live violation/orphaned) |
| Fixer — Remove stale exclusion | auto | HIGH | no matching violation exists; validate exclusion gone, no new violations |
| Fixer — Add specific comment | manual-thinking | requires user to articulate intent | for legitimate physical design intent |
| Fixer — Remove exclusion + fix root cause | manual-thinking | — | for non-physical issues; confidence depends on violation type |

---

## Annotation

### Doctrine: Every component needs a unique reference designator

**Overview**: No two components may share the same reference
designator -- duplicates break netlist export, BOM generation, and PCB
synchronization. Re-annotate (Tools → Annotate Schematic) after adding
design blocks, copying subcircuits, or importing content; KiCad's
auto-increment during placement prevents most duplicates, but
block/paste operations bypass that safety. Reproduce by placing a
design block whose reference designators collide with existing
components, or by copy/pasting a subcircuit without re-annotating.

**Status**:

| Stage | Status | Confidence | Notes |
|---|---|---|---|
| Checker | automated-checker-exists | — | ERC `duplicate_reference` via `kicad-cli sch erc` (CHECKS.md #4); corroborated by netlist export's "annotation errors" stdout warning |
| Reporter | automated-checker-exists | — | classifies collision type (different symbols sharing a refdes vs identical symbols), scope, source (design block/copy-paste/sheet flattening) |
| Fixer — Run Tools → Annotate Schematic | manual-mechanical | HIGH | recommended, safe; risk: refdes change (BOM/assembly line numbers shift); mechanical algorithm exists but isn't exposed via CLI today |
| Fixer — Manual renumbering | manual-thinking | MEDIUM | for preserving specific refdes assignments; error-prone for large collision sets |
| Validator | automated-checker-exists | — | ERC clears; netlist exports without warnings; BOM count matches; PCB update shows no spurious deletions/additions |

---

### Doctrine: Complete annotation before schematic finalization

**Overview**: Symbols must have concrete reference designators (e.g.
`R5`, `U3`) before netlist export -- question-mark suffixes (e.g.
`J_{I2C-IN}?`, `R?`) indicate incomplete annotation. Run Tools →
Annotate Schematic before saving the schematic as "complete" or
exporting to PCB. Reproduce by placing a symbol and leaving its refdes
as the default placeholder, or manually appending `?` to a reference.

**Status**:

| Stage | Status | Confidence | Notes |
|---|---|---|---|
| Checker | automated-checker-exists | — | ERC `unannotated` via `kicad-cli sch erc`; pattern: refdes ending in `?` |
| Reporter | automated-checker-exists | — | unannotated symbols typically result from new placement, design-block placeholders, or reverted manual edits |
| Fixer — Run Tools → Annotate Schematic | manual-mechanical | HIGH | recommended, safe; assigns concrete numbers to all `?`-suffixed symbols; risk: none |
| Fixer — Manual assignment | manual-thinking | MEDIUM | for specific numbering requirements |
| Validator | automated-checker-exists | — | ERC clears; no refdes contain `?`; netlist exports successfully with all components numbered |

---

### Doctrine: One numbering style per project

**Overview**: KiCad-native power style is `#PWR0<n>`. `#`-prefixed refs
are invisible to netlist/PCB/BOM, so unification is safe -- but
duplicates still break annotation and netlist export.

**Status**:

| Stage | Status | Confidence | Notes |
|---|---|---|---|
| Checker | automated-checker-exists | — | power reference style audit (multiple styles detected) + duplicate reference detection (CHECKS.md #4); detector: `poc/renumber_power_refs.py` |
| Reporter | automated-checker-exists | — | classifies reference prefix (`#PWR`/`#FLG`/`#3V`/`#GND`), numbering style (`01`/`1`/`001`), duplicates present |
| Fixer — Renumber to unified style | auto | HIGH | proven in POC (`poc/renumber_power_refs.py`); complete detector→fixer→validator loop |
| Validator | automated-checker-exists | — | netlist byte-identical, ERC unchanged, no duplicates |

---

## Net labeling

### Doctrine: Use consistent label scope per net

**Overview**: A net should use either global labels or local labels
consistently, not both -- mixing is legal but creates confusion about
scope intent (ERC's `same_local_global_label`). When placing design
blocks (which use global labels at boundaries) near other subcircuits,
use global labels throughout, and convert local labels to global when
they connect to design block nets. Reproduce by placing a design block
with global labels (e.g. an I2C block with global `SCL`/`SDA`), then
wiring those nets to a component using local labels.

**Status**:

| Stage | Status | Confidence | Notes |
|---|---|---|---|
| Checker | automated-checker-exists | — | ERC `same_local_global_label` via `kicad-cli sch erc` |
| Reporter | automated-checker-exists | — | classifies design-block/subcircuit boundary (most common), accidental scope mismatch, or legacy import artifact |
| Fixer — Convert local labels to global | manual-mechanical | HIGH | recommended when design blocks are involved; preserves connectivity, only changes scope declaration; requires **label ancestry analysis** to tell design-block-owned labels (must stay global) from hand-placed ones (convertible) -- guided fix: present the local labels on the affected net, suggest converting, user confirms |
| Fixer — Convert global labels to local | manual-thinking | MEDIUM | only valid if the net doesn't cross sheet boundaries or connect to other global-label subcircuits; risk: breaks connectivity if the global label was intentional |
| Fixer — Leave as-is if intentional | manual-thinking | LOW | rare; only valid with a specific design intent for mixed scope |
| Validator | automated-checker-exists | — | ERC clears; netlist unchanged (same net, consistent labeling); wires still connected on visual inspection |

**Empirical fix (Step-04 pathfinding, 2026-07-22)**: SCL and SDA nets
had global labels (from the I2C design block) plus local labels (from
MCP23017 expander wiring); converting the local labels to global
cleared the ERC warnings with connectivity preserved.

---

## Metadata and worksheet conventions

Source of truth for these rules: `kproj`'s `ProjectInfo`/`MetadataAnalyzer`
(`Comment9` taxonomy, `Comment1`=author, `Comment2`/`Comment3`=
tagline/overview). kDoctor **intentionally diverges** from kproj's own
leniency (kproj: "never blocks, show what's provided"): these fields are
not just report metadata -- they are consumed downstream by the
`.kicad_wks` worksheet templates (rendered into the drawing border) and
by the SPCoast library's `DOC_Label-Board`-class footprints (rendered
onto the physical PCB silkscreen). An incomplete or wrong value isn't a
report blemish, it's wrong text etched onto fabricated hardware --
higher stakes than kproj's publish-report use case justify kDoctor's
stricter, requiredness-gated enforcement.

### Doctrine: Only known companies get worksheet/paper conventions checked

**Overview**: Conventions can only be checked for companies kDoctor
knows: `MRCS` and `SPCoast`. Any other `Company` value (including
empty) short-circuits every other metadata rule, since there's no
template to check against -- set `Company` immediately when starting a
new project rather than leaving it at a KiCad default/empty.

**Status**:

| Stage | Status | Confidence | Notes |
|---|---|---|---|
| Checker | automated-checker-exists | — | `Company` not in `{mrcs, spcoast}` (case-insensitive); `poc/check_metadata_conventions.py` (`company_unknown`) |
| Fixer — Set Company=MRCS or Company=SPCoast | manual-thinking | requires the user to pick | kDoctor cannot infer which company a project belongs to -- a genuine fixer-marketplace "present choices" case, not a mechanical default; each choice also sets paper size to `USLetter` and `page_layout_descr_file` to that company's `.kicad_wks` |

---

### Doctrine: Comment9 status scales the severity of release-completeness rules -- it must never silence them

**The rule**: `Comment9` (status) must be one of `experimental, active,
retired, broken, private, replaced-by:<X>`. All statuses additionally
check: `Date` in `YYYY.MM` form, non-empty `Comment1` (author), and
semantic revisions (schematic `x.y` or `x.y.z`; PCB revision =
schematic revision + an uppercase-letter suffix, e.g. `3.0` → `3.0B`).
`Comment1`=author, `Comment2`=tagline, `Comment2`⊕`Comment3`=overview
(per kproj's canonical model -- do not reassign these roles without
re-checking kproj's source, since an earlier restatement of this
doctrine got the Comment1 role wrong).

**Corrected (Step-05 pathfinding, 2026-07-25)**: earlier versions of
this doctrine and its detector treated `active`/`retired`/
`replaced-by:<X>` as *gating* these checks -- anything else
(`experimental`, `broken`, `private`) skipped them entirely, reporting
zero findings no matter how incomplete the metadata was. That's the
opposite of good mentoring: it lets revision/date debt accumulate
invisibly for the entire pre-release life of a project, then dumps it
as a wall of blocking errors the moment status flips to `active`. The
checks now always run; only the *severity* scales with status --
warning pre-release, error once released. Found in the wild: a real
project with `Comment9=experimental` had a missing schematic revision
and a PCB revision that didn't relate to it, both completely silent
under the old behavior.

**Status**:

| Stage | Status | Confidence | Notes |
|---|---|---|---|
| Checker | automated-checker-exists | — | always-on, severity-scaled (`comment9_taxonomy`, `issue_date_format`, `sch_revision_format`, `pcb_revision_relation`, `comment1_required`, `comment2_required` in `poc/check_metadata_conventions.py`) |
| Fixer — Set Comment9 directly | auto | HIGH | mechanical when the correct status is already known (e.g. `experimental` for an in-progress project) |
| Fixer — Fill in author/date/revision | manual-thinking | — | needs real human-supplied content; no safe default exists, but no reason to wait until release day to start |

---

### Doctrine: Sch/PCB title-block fields should usually agree -- but not all divergence is the same kind of finding

**Overview**: Company, `Comment9` (status), Issue Date, `Comment1`
(designer), and `Comment2` (summary/tagline) are each read from *both*
the schematic and PCB title blocks, with the common `sch_value or
pcb_value` fallback silently preferring whichever side is non-empty and
never comparing the two -- so a real disagreement (e.g. a typo entered
on only one side) produced zero signal as long as at least one side had
any value. Detection now explicitly compares both sides and flags a
mismatch whenever they disagree and both are non-empty (confirmed on
`cpNode-IOX-broken`: a genuine `Comment9` typo and a genuine `Comment2`
disagreement, Step-05 pathfinding). Open question (flagged 2026-07-26,
needs a future spike): all five fields currently raise the same
finding shape (default `error` severity, no release-status scaling).
That's likely right for Company/`Comment9`/Issue Date -- project-wide
facts with no legitimate reason to differ by domain -- but less clearly
right for `Comment2` (and possibly `Comment1`): kproj's model treats
`Comment2` as a tagline, and a schematic's tagline and a PCB's tagline
may legitimately differ (e.g. electrical function vs. a physical board
variant/revision note) rather than one side simply being stale.

**Status**:

| Stage | Status | Confidence | Notes |
|---|---|---|---|
| Checker | automated-checker-exists | — | `poc/check_metadata_conventions.py` (`_check_field_agreement`; findings: `company_mismatch`, `comment9_mismatch`, `issue_date_mismatch`, `designer_mismatch`, `summary_mismatch`) |
| Fixer — Choose the authoritative value | manual-thinking | — | human decision on which side is correct, or whether divergence is intentional (open question above for `Comment1`/`Comment2`); not a mechanical fixer candidate |

---

### Design-only: PCB footprints referencing KiCad text variables

Future PCB-checker discovery target (not yet built): audit footprints
that reference KiCad text variables (e.g. `${COMPANY}`, `${COMMENT1}`)
-- not limited to any one specific footprint name -- and verify those
variables resolve to good values. This generalizes the metadata checks
above to the PCB silkscreen-rendering side; deferred alongside the
broader schematic↔PCB parity work.

---

## Design blocks

Design blocks are the reusable unit for proven subcircuits: a named,
library-backed group of symbols/wiring a designer saves once (Save As
Design Block) and places into any project. Full rationale, the
scoping decisions behind this section, and the check-family
implementation live in `docs/plans/step03-design-block-checks.md` (the
exit document for kDoctor Step-03) -- this section states the doctrine
itself, not the reasoning behind its scope.

---

### Doctrine: A block reference must resolve to a real library

**Overview**: A schematic `group`'s `lib_id` (e.g. `SPCoast:Power
Supply`) must resolve to a block registered in a `design_block_lib_table`
that actually exists on disk. This is the design-block analog of the
founding session's `lib_symbol_issues` finding: placed content still
works today (it was copied in at placement, not live-linked), so
nothing breaks *now* -- but the instance is a silently orphaned copy
that can no longer be diffed against or updated from its source, and
drift accumulates unnoticed. Root cause is almost always a
moved/renamed/deleted block folder or a `design-block-lib-table` edit,
not a schematic-side mistake. Don't rename or move a `.kicad_blocks`
library directory, or edit `design-block-lib-table`, without checking
what projects reference it first.

**Status**:

| Stage | Status | Confidence | Notes |
|---|---|---|---|
| Checker | automated-checker-exists | — | `poc/services/design_block_service.py` (`check_broken_references`): flags a `lib_id` that doesn't match any registered library, or whose `<Block>.kicad_block/` directory doesn't exist on disk |
| Fixer — Re-register the missing library | manual-mechanical | HIGH | if the library directory still exists somewhere (i.e. it moved, not deleted) |
| Fixer — Re-point the group's `lib_id` | manual-thinking | MEDIUM | requires confirming it's still the same subcircuit |
| Fixer — Knowingly accept the orphaned copy | manual-thinking | requires explicit user confirmation | the block was intentionally retired |
| Validator | automated-checker-exists | — | `lib_id` resolves to a registered, existing library/block again; ERC/DRC unchanged (fix never touches placed content) |

---

### Doctrine: A referenced block must carry usable metadata

**Overview**: Every design block a project actually places must have a
non-empty, non-placeholder `description` in its `<Name>.json`, a
present sibling `.kicad_sch`, and a well-formed name -- an incomplete
block library entry looks reusable but silently fails downstream,
discovered broken only when someone actually tries to place or update
it. Never audit blocks a project *doesn't* reference: a robust library
will contain many blocks irrelevant to any one project, and reporting
on all of them is not actionable (the "287 unused library symbols"
problem). Fill in the description when saving a block ("Save As Design
Block"), the same way you'd write a commit message.

**Status**:

| Stage | Status | Confidence | Notes |
|---|---|---|---|
| Checker | automated-checker-exists | — | `poc/services/design_block_service.py` (`check_referenced_block_hygiene`): flags empty/placeholder `description`, missing `<Name>.kicad_sch`, or a malformed block name, for every group with a resolvable `lib_id` |
| Fixer — Add a specific description | manual-thinking | requires the user to articulate intent | recommended |
| Fixer — Restore the missing sibling schematic | manual-mechanical | HIGH if a backup exists | from backup/version control |
| Validator | automated-checker-exists | — | `description` is non-empty and specific; sibling `.kicad_sch` exists with correct content |

---

### Doctrine: A placed block instance must stay in sync with its source

**Overview**: A placed group's content (symbol set, values, footprints,
internal wiring) should match its canonical block's `.kicad_sch` unless
a divergence was deliberate and is tracked -- this catches silent local
edits never pushed back to (or pulled from) the shared block, exactly
the class of "looks fine, quietly wrong" defect kdoctor exists to
catch. If you need to hand-edit something inside a placed block group,
either push that change back into the shared block or consciously
accept the instance is now a one-off variant -- don't let it drift
silently. The diff itself is deterministic; deciding *which side is
correct* is a judgment call.

**Status**:

| Stage | Status | Confidence | Notes |
|---|---|---|---|
| Checker | automated-checker-exists | — | `poc/services/design_block_service.py` (`check_instance_drift`, `compare_instance_to_block`) -- resolves a group's member UUIDs to their symbol content and diffs against the canonical block's `.kicad_sch`; group-granularity analog of `symbol_lineage_service.py`'s drift detection |
| Fixer — Re-sync the instance from the block | manual-mechanical | HIGH if the local edit was accidental | discards the local edit; same GUI-driven shape as `restore_link` in symbol lineage |
| Fixer — Promote the local edit back into the shared block | manual-thinking | MEDIUM | affects every other project using this block; same shape as `update_from_parent` in symbol lineage |
| Validator | automated-checker-exists | — | re-diffing the instance against the block shows no drift; ERC/DRC unchanged, reference/footprint parity restored |

---

### Doctrine: Design block library edits risk wire detachment

**Overview**: Editing a design block library file (changing labels,
component positions, or internal wiring) and then updating placed
instances via KiCad's "Update from Library" can cause **wire geometry
to shift unpredictably**, detaching connections. Design blocks embed
**absolute geometry** (wire endpoints, label positions, component
placements), so changing block library spatial properties creates a
geometry reconciliation problem when updating instances -- and KiCad's
"Update from Library" algorithm isn't exposed via CLI/API, so its
behavior can't be predicted or validated programmatically. Confirmed
empirically (Step-04 pathfinding, 2026-07-22): changing a global label
from `V_{I2C}` to `+5V` in `I2C-5v.kicad_block/I2C-5v.kicad_sch`, then
running "Update from Library" on a placed instance, physically moved
wires and broke connectivity at the power connector -- most likely
because the label text width change shifted the label bounding box and
KiCad's geometry reconciliation moved wire endpoints during the update.
Wire detachment risk exists for any edit that changes label text,
component positions, wire routing, or junction locations. Test block
library changes in an isolated test schematic first, and treat block
library edits as high-risk geometry operations. Design block drift
detection (CHECKS.md #15) can identify when a placed instance already
differs from its library source, but cannot predict whether a *proposed*
edit will cause wire movement -- that needs geometric diffing plus
KiCad's internal reconciliation algorithm, neither of which exist yet
(Spike 2 scope: geometry-preserving KiCad API access, wire-connectivity
validation hooks, understanding "Update from Library" internals, or
spatial diff tooling to flag dangerous edits before they're attempted).

**Status**:

| Stage | Status | Confidence | Notes |
|---|---|---|---|
| Checker | checker-missing | — | no tool can predict whether a proposed block library edit will cause wire movement; existing drift detection (CHECKS.md #15) only sees divergence after the fact |
| Fixer — Manual block library edit + manual instance update | manual-thinking | LOW for wire preservation, HIGH for final correctness after manual verification | edit block `.kicad_sch`, Update from Library, manually verify/rewire; current safe path |
| Fixer — Avoid parameterization (concrete voltage variants) | manual-mechanical | HIGH | e.g. `I2C-3v3`/`I2C-5v`/`I2C-12v` instead of one generic block; design blocks use global labels (flat namespace), not hierarchical ports, so they can't parameterize cleanly |
| Fixer — Convert to hierarchical sheets | manual-thinking | MEDIUM | for complex parameterized subcircuits; hierarchical sheets use true port boundaries, but this is a design pattern change, not a simple fix |
| Validator | manual-mechanical | — | after any block library edit + instance update: visual inspection (wires connected), ERC (no new unconnected-pin violations), netlist diff (nets unchanged), F8 schematic-to-PCB update (no spurious disconnections) |

---

### Doctrine: Duplicate design-block groups can exist silently and get rewritten without notice

**Overview**: A design block placed more than once in a project can
end up with **duplicate group entries** for the same placed instance
-- byte-identical `uuid`, `lib_id`, and `members` list declared twice
in the schematic file. ERC/DRC give no indication anything is wrong;
the user-visible symptom is functional, not diagnostic: wires won't
reliably connect to pins inside the affected group, and "enter group"
doesn't work correctly. Confirmed empirically (Step-05 pathfinding,
2026-07-24): two byte-identical `IOX_Plugin_Footprint` group entries
were found for one of two real placed instances; saving after an
unrelated Ungroup elsewhere in the same schematic caused KiCad to
silently collapse the pair and change its `uuid`, with no dialog,
warning, or ERC/DRC message (reported upstream as [GitLab
#25026](https://gitlab.com/kicad/code/kicad/-/work_items/25026)). Root
cause is unconfirmed -- likely KiCad's own group/design-block
bookkeeping tied to repeated placement/deletion/re-placement or library
updates across sessions, but no minimal repro was isolated. After any
design-block workflow involving repeated placement or multi-session
updates, treat wire-connection or enter-group misbehavior as a signal
to inspect the raw `.kicad_sch` for duplicate `(group ...)` entries,
not just to retry the GUI operation.

**Status**:

| Stage | Status | Confidence | Notes |
|---|---|---|---|
| Checker | checker-recipe-exists | — | parse the schematic's `(group ...)` blocks and flag any two sharing an identical `uuid` (or identical `lib_id` + `members` set); not yet built |
| Fixer — De-duplicate by hand in a text editor | manual-mechanical | HIGH once identified | mechanical, but requires the human to have found the duplicate first (no checker yet) |
| Fixer — Let KiCad's own save path silently fix it | manual-thinking | — | works empirically but with zero notification and an unexpected uuid change; not recommended as a deliberate strategy |
| Fixer — Wait for upstream fix | manual-thinking | — | tracked at GitLab #25026 |
| Validator | manual-mechanical | — | exactly one `(group ...)` entry per real placed instance; ERC/DRC unchanged; wire connection and enter-group behavior restored |

**Anti-finding note**: a narrow, cross-validated sexp-based unlink tool
(`poc/unlink_design_block.py`) was built and matched KiCad's own GUI
Ungroup output exactly on a clean case -- but discovering this
duplicate-bookkeeping bug, on a feature with no independent
confirmation of its full internal state model, was reason enough to
retire it as a research artifact rather than productionize it as a
general design-block *unlinking* fixer. The one untested scenario
(repeated instances) is exactly the class of case most likely to be
unstable.

---

### Doctrine: PCB Design Blocks are a dead end for this initial kDr effort, not just the schematic-side unlink fixer

**Overview**: KiCad 10's PCB-side Design Blocks feature is too
fragile/immature to be a supported feature for kDoctor's initial
pathfinding effort -- a deliberate scope decision, not an oversight.
The same repeated-instance/annotation-collision fragility evidence that
grounded the schematic-side design-block-unlink fixer's retirement as
an anti-finding (see above) applies at least as strongly to PCB Design
Blocks, which are newer and have had far less real-world hardening. A
"PCB Design Blocks usage advisory" detector was scoped in the original
Step-05 plan but deliberately never built for exactly this reason.

**Status**: Dead end, not a discovery target for this effort --
checker/fixer pipeline not applicable. Revisit only if/when KiCad's own
PCB Design Blocks feature matures -- see `docs/CHECKS.md`'s "PCB-domain
checks explicitly pruned or deferred" section for the full catalog
entry.

---

## PCB

### Doctrine: Zone fills go stale after routing changes

**Overview**: A filled copper zone (e.g. a GND pour) only reflects the
board state at the moment it was last filled. Adding or moving
vias/tracks on other nets afterward, without re-filling, leaves the
zone's copper shape blind to them -- DRC then reports
`clearance`/`hole_clearance` violations against the zone at 0.0000mm
actual clearance, even though nothing is really touching once the zone
is refreshed. Confirmed empirically (Step-05 pathfinding, 2026-07-25):
22 of 25 total DRC findings in one checkpoint were all non-GND
vias/tracks against the same `Ground` zone, all at exactly 0.0000mm --
the signature of a stale fill, not 22 distinct routing mistakes. Treat
a large burst of `clearance`/`hole_clearance` violations all naming the
same zone as a first-check-this signal, not individual problems, and
re-fill all zones (`B` hotkey, or Edit → Fill All Zones) after any
routing session before running DRC.

**Status**:

| Stage | Status | Confidence | Notes |
|---|---|---|---|
| Checker | checker-recipe-exists | — | group DRC `clearance`/`hole_clearance` violations by which zone they name; a large cluster is the pattern; not yet built, straightforward as a grouping pass over `kicad-cli pcb drc` JSON |
| Fixer — Fill All Zones | manual-mechanical | HIGH | expected fix; KiCad's zone-fill routine isn't exposed via `kicad-cli`/API today, so not scriptable |
| Fixer — Investigate individually | manual-thinking | — | if the cluster doesn't fully clear after a refill, signals a real clearance problem, not staleness |
| Validator | checker-recipe-exists | — | re-run DRC after refill; the clustered violations against that zone should be gone (any that remain are real) |

---

### Doctrine: Footprint courtyards can encode real mechanical keepouts, not just placement hints

**Overview**: A footprint's courtyard isn't always just "this
component's own body, don't overlap it" -- it can deliberately encode
a *mechanical* keepout for hardware that exists outside the PCB itself
(an enclosure, a mounting frame, a clip). `courtyards_overlap` against
such a shape is a real mechanical constraint, not a false positive to
silence reflexively -- resolving it requires mechanical/field-usage
knowledge no detector has access to. Confirmed empirically (Step-05
pathfinding, 2026-07-25): `Board1`'s two large `B.CrtYd` polygons along
the top/bottom edges mark clearance for a Tyco mounting frame's
clip-on features; once a straight-through barrel jack (`J6`) was placed
near one, DRC correctly reported `courtyards_overlap`, and a related
`pth_inside_courtyard` (x2) fired for the same root cause at the pad
level. The reference design (`cpNode-expander-23017`) carries this
exact violation class as one of its only two DRC findings, excluded
without comment -- a strong signal this is a recurring, expected
pattern for this board family already accepted in practice.

**Status**:

| Stage | Status | Confidence | Notes |
|---|---|---|---|
| Checker | automated-checker-exists | — | DRC already flags `courtyards_overlap`/`pth_inside_courtyard`; kDoctor's contribution is surfacing the reference design's precedent as context, not new detection |
| Fixer — Right-angle barrel jack instead of straight-through | manual-thinking | LOW in practice | field-tested and *rejected*: vertical clearance in the product enclosure didn't accommodate it; customers notch the plastic Tyco rail instead; still a valid candidate to record |
| Fixer — DRC exception with rationale in the description | manual-mechanical | HIGH | matches both the reference design's own precedent and the exclusion-hygiene doctrine (comment required, physical design intent only), generalized from schematic ERC to PCB DRC |
| Validator | manual-mechanical | — | exclusion (if used) carries a specific, non-empty comment describing the mounting-frame clearance rationale; DRC report shows it as excluded, not silently absent |

---

### Doctrine: Silkscreen shouldn't overhang the board edge -- use a non-silk layer for intentional overhang

**Overview**: `silk_edge_clearance` (silkscreen clipped by the board
edge) usually means exactly what it says -- but when the overhang is
*intentional* (e.g. a connector body drawn wider than the board to show
real-world overhang for panel-mount clearance), the right fix is moving
that graphic to a non-silkscreen layer (e.g. `F.Fab`), not deleting it
or just excluding the warning, since silkscreen ink can't print past a
physical board edge but a documentation/fab layer can carry the same
visual information. Confirmed empirically (Step-05 pathfinding,
2026-07-25): `J6`'s silkscreen clips against `Board1`'s edge, unchanged
across two checkpoints; RJ 6-/8-pin connector footprints commonly draw
their edge-overhanging body outline on a non-silk layer for exactly
this reason -- an established convention worth matching here.

**Status**:

| Stage | Status | Confidence | Notes |
|---|---|---|---|
| Checker | automated-checker-exists | — | DRC-flagged (`silk_edge_clearance`) |
| Fixer — Move overhanging graphic to a non-silk layer | manual-mechanical | HIGH | matches RJ-connector convention; preserves design intent while removing the manufacturing-artifact concern; requires a footprint library edit; lower risk than design-block library edits since no group/geometry-reconciliation concern applies |
| Fixer — DRC exception with rationale | manual-mechanical | MEDIUM | faster, but discards the visual-communication benefit of moving the graphic |
| Validator | automated-checker-exists | — | DRC `silk_edge_clearance` clears; visual inspection confirms the overhang is still represented (just not on silkscreen) |

---

### Doctrine: PCB footprint-vs-library drift is a live geometry diff, not the same as schematic symbol lineage

**Overview**: Every footprint placed in a `.kicad_pcb` is a fully
expanded standalone copy of its footprint-library master. Unlike
schematic symbols, there is no shared `lib_symbols` cache that
distinguishes "still linked to library" from "locally overridden", so
PCB-side drift detection must compare the placed copy's effective
geometry against the current `.pretty` library master directly, not
infer provenance. Not every difference is equally significant:
`exclude_from_bom`/`exclude_from_pos_files`/`dnp` differences on a
footprint with no real placeable/orderable component (board outlines,
silkscreen-only graphics, solder jumpers) are **Benign by default** --
confirmed against `kicad-cli pcb drc`'s own `lib_footprint_mismatch`
rule, which is real and configured but does not fire for any of these
attribute-only differences. The same attributes differing on a real,
populated component is a materially more significant signal (see the
Reporting section's Fabrication/Supply-chain-notes shape) -- and
setting them is a supply-chain/procurement decision belonging to jBOM's
domain, not kDoctor's to resolve. Geometry drift (pads, graphics) is
the higher-risk category. A `(fill none)` vs `(fill no)` difference is
a KiCad-version serialization synonym (KiCad 8.0's footprint save path
wrote `none`; later versions write `no` -- confirmed via a live Eagle
import test and cross-library `generator_version` correlation, not an
Eagle-import artifact and not a current KiCad bug worth reporting
upstream), already normalized away by the checker. The preferred fix
for real attribute drift is fixing the shared library once, not
teaching the checker to guess intent per-project -- verified to clear
drift at the source for every project using that footprint. Footprints
placed *before* a library fix need KiCad's own "Update Footprints from
Library" (fabrication-attributes checkbox specifically), since
placement copies the footprint and doesn't retroactively track library
changes.

**Status**:

| Stage | Status | Confidence | Notes |
|---|---|---|---|
| Checker | automated-checker-exists | — | `poc/check_footprint_library_drift.py` + `poc/services/footprint_lineage_service.py`; compares pads, footprint-local drawing primitives, and attrs against `.pretty` masters; subtracts footprint placement rotation from pad angles and excludes board-absolute `dimension`/`gr_text` objects to avoid false positives; does not yet support Eagle `.lbr` libraries (reported explicitly, not silently misread); `_normalize_fill_synonyms()` treats `fill none`/`fill no` as equivalent |
| Fixer — Fix the shared library master | auto | HIGH | preferred fix for real attribute drift; verified to clear 2 of 4 real findings at the source (`Board_*`, `SILK_*`, `Tag-Connect_*_NL` masters updated to carry the correct attrs) |
| Fixer — Update Footprints from Library (fabrication-attributes checkbox) | manual-mechanical | HIGH | required for instances placed *before* a library fix -- the mirror-image case, where the library has the attrs but the already-placed instance doesn't |
| Fixer — No action (Benign/Informational differences) | auto | HIGH | attribute-only differences on non-placeable footprints, and fill-keyword synonyms, need no fixer -- confirmed via DRC's own `lib_footprint_mismatch` behavior |
| Reporter | manual-thinking | — | a real attribute difference on a *populated* component must be surfaced (Fabrication/Supply-chain-notes), not resolved by kDoctor -- jBOM's domain boundary; promoting an instance setting into the library only makes sense for a locally-maintained library, never a third-party/vendor one |
| Validator | automated-checker-exists | — | re-run `poc/check_footprint_library_drift.py`; specific drift finding clears; re-run DRC if copper/courtyard/edge-cut geometry changed |

**Field history (Step-05 pathfinding, 2026-07-25 through 2026-07-27)**:
the detector's false-positive fixes (subtracting footprint rotation
from pad angles; excluding board-absolute `dimension`/`gr_text`
objects) and the Benign/Informational reclassification were both
reached empirically, not assumed -- an earlier pass treated all 4
footprint-attribute/graphics differences on `Board1` as equal-weight
findings needing a full Options/Specifics writeup, and a separate
earlier claim that footprint drift gets "zero warning from DRC" was
also too strong (the rule is real and had fired earlier in this same
project's history for a genuine geometry mismatch). Re-running
`kicad-cli pcb drc` against the actual current findings, rather than
asserting from memory, produced the precise, narrower, defensible
answer used above. The fill-keyword root cause was similarly verified
rather than guessed: importing a real Eagle board on current KiCad
(10.0.1) produced zero `(fill none)` occurrences, and every `(fill
none)` instance found across six Eagle-import-descended project
libraries carried `(generator_version "8.0")` with no exceptions --
pinning the cause to a KiCad-version save-format change, not Eagle
import.

---

### Doctrine: An embedded worksheet is a frozen snapshot, not a live link -- it can drift silently and invisibly

**Overview**: When `page_layout_descr_file` is a `kicad-embed://<name>`
URI, KiCad has copied the referenced `.kicad_wks` bytes directly into
the `.kicad_sch` at embed time. Editing the canonical template file
afterward does not update the embedded copy, and nothing in ERC/DRC
checks worksheet content, so the drift is both silent and invisible to
every existing quality gate. Confirmed empirically (Step-05
pathfinding, 2026-07-25): both `cpNode-IOX` and `cpNode-IOX-broken`
embed the same stale snapshot, missing a `${COMMENT9}` `tbtext` block
entirely -- the rendered title block cannot show the Comment9 status
field at all, regardless of what `check_metadata_conventions.py` finds
about its value, since a metadata-correctness finding and a
worksheet-rendering finding are two different failure modes that look
identical from inside the schematic's own text fields. The embedding
format itself was reverse-engineered (no KiCad documentation found):
`(data |...|)` is base64 of a Zstandard-compressed stream (confirmed by
the Zstd magic number after decoding); the recorded `(checksum "...")`
field's algorithm was never identified, so detection diffs the decoded
bytes directly against the canonical source rather than trusting it.
Whether the canonical `.kicad_wks` source itself is under version
control is a separate, additive question from drift (a file can
simultaneously match/drift *and* be unversioned) -- confirmed out of
scope to *fix* (moving external KiCad libraries/templates into git is
not this pathfinding effort's job), but real to detect: the actual
canonical `SPCoast.kicad_wks` has no `.git` anywhere in its parent
chain (CHECKS.md #23).

**Status**:

| Stage | Status | Confidence | Notes |
|---|---|---|---|
| Checker | automated-checker-exists | — | `poc/check_embedded_wks_drift.py` + `poc/services/embedded_wks_service.py`; decodes the embedded blob and diffs byte-for-byte against the canonical source; requires the external `zstd` CLI; read-only, one embedded file + one canonical path per run |
| Checker (version-control signal) | automated-checker-exists | — | additive `canonical_under_version_control` signal on `EmbeddedWksRecord`; detection only, not remediated (CHECKS.md #23) |
| Fixer — Re-embed from the current canonical file | manual-mechanical | HIGH | KiCad GUI: re-select/re-apply the page layout file so it re-snapshots; this is exactly what embedding is for; not yet scriptable via `kicad-cli` |
| Fixer — Switch back to a live file reference | manual-thinking | MEDIUM | trades portability for staying live; only if the project doesn't need to travel without the canonical file present |
| Validator | automated-checker-exists | — | `poc/check_embedded_wks_drift.py` reports `matches_canonical`; visually confirm the rendered title block shows all expected fields |

---

### Design-only: Eagle-imported footprints carry real, findable duplication against KiCad/curated libraries -- confirmed via two real boards, not yet a built checker

**The rule**: `kicad-cli pcb import --format eagle` produces placed
footprints with **bare, unqualified names** (no `Library:` prefix at
all) -- itself a distinct, generalizable Eagle-import artifact, separate
from any duplication question. Beyond that structural fact, real Eagle
boards do carry genuine duplicate-footprint candidates against KiCad's
bundled libraries and/or SPCoast's own curated library -- confirmed
with real pad-geometry data on a small sample, not yet built as a
dedicated checker.

**Empirical evidence (Step-05 pathfinding, 2026-07-27)**: imported two
real, unrelated MRCS-family boards (`MRCS-ATSN.brd` -- 26 unique
footprint names; `MRCS-RelayBreakout.brd` -- 6 unique footprint names)
via `kicad-cli pcb import --format eagle`. Findings:
- **Structural**: every imported footprint name across both boards is
  bare/unqualified (`LED3MM`, not `SomeLib:LED3MM`) -- confirmed on 32
  distinct names, zero exceptions. This alone means
  `check_footprint_library_drift.py`'s existing `UNRESOLVED_LIBRARY`
  state already correctly flags every Eagle-imported footprint as
  unresolvable against `fp-lib-table` today, without new code -- it
  just can't say *which* curated footprint it duplicates.
- **High-confidence duplicate candidates** (name similarity + a
  structurally-matching pad geometry):
  - `LED3MM` (2 pads named `A`/`K`, round thru_hole, 1.8796mm pad,
    0.8128mm drill, 2.54mm pitch) -- classic THT 3mm LED footprint,
    matches the shape of KiCad's bundled `LED_THT:LED_D3.0mm` family.
  - `TO92-CBE`/`TO92-EBC` (3 oval pads named `B`/`C`/`E`,
    2.6416x1.3208mm, 2.54mm pitch) -- classic TO-92 pinout-variant
    footprint, matches the shape of KiCad's bundled
    `Package_TO_SOT_THT` TO-92 pinout-variant family.
  - `1X02_LOCK`/`1X03`/`1X04_LOCK`/`1X08_LOCK`/`MOLEX-1X4_LOCK` --
    Eagle locking pin-header variants, almost certainly duplicating
    KiCad's `Connector_PinHeader_2.54mm` family already used natively
    elsewhere in this same project.
  - `MRCS-LOGO`/`MRCSLOGOTOP` -- Eagle board-logo silkscreen graphics,
    duplicating SPCoast's own purpose-built `SILK_Logo-MRCS.kicad_mod`
    (a curated equivalent already exists in this exact case, not just
    a KiCad-bundled analog).
  - `AXIAL-0.4`, `DIODE-ZENER`, `DO41-7.6`,
    `C025-030X050`/`C050-025X075`/`C050-050X075`, `DIODE-1N4001` --
    name/purpose strongly suggest KiCad's
    `Resistor_THT`/`Diode_THT`/`Capacitor_THT` families; not
    pad-geometry-verified this pass.
  - `BOARD-DINRAIL-2.7IN-16CM` -- matches a naming/purpose pattern
    already seen recurring informally:
    `Core-ESP32-Devkit.pretty/BOARD-DINRAIL-3.17IN-IOB.kicad_mod` is a
    same-convention, different-dimension DIN-rail board-outline
    footprint from an earlier, unrelated finding this session --
    suggests this class of footprint is already being reinvented
    per-project rather than consolidated into SPCoast's shared
    library.
- **False-positive calibration case (important)**: `G5V-2` (Eagle,
  Omron G5V-2 relay) superficially resembles SPCoast's own
  `Relay_DPDT_Omron_G2RL-2.kicad_mod` -- same manufacturer, same
  general DPDT-relay purpose, same naming family -- but they are
  genuinely different part numbers with (presumably) different
  footprints. Name-similarity alone is not a sufficient duplicate
  signal; this pair was deliberately not pad-geometry-verified, since
  the point is that name similarity *alone* would have wrongly flagged
  it.
- **Distinct, non-duplicate finding type surfaced along the way**:
  `dummyfp0`/`dummyfp1` in `MRCS-RelayBreakout.brd` are literal
  placeholder footprints in the *source Eagle project itself*
  (pre-existing Eagle-side technical debt, not an import artifact).
  This is a "missing real footprint assigned" finding, a different
  kind of problem than "duplicates a real footprint" -- worth its own
  finding type if this work continues, not folded into duplicate
  detection.

**Repeatable pattern for scaling this further** (not yet automated) --
**now informed by jBOM's electro-mechanical matcher**: jBOM already
solves a structurally identical problem -- matching one real-world item
against library candidates using several individually-imperfect signals
-- in `jBOM/src/jbom/services/sophisticated_inventory_matcher.py` and
`jBOM/src/jbom/common/package_matching.py`. Its architecture is
directly portable here, not just analogous:
1. `kicad-cli pcb import --format eagle --output <tmp>.kicad_pcb
   <source>.brd` against any Eagle `.brd`.
2. Extract each placed footprint's bare name + a pad-geometry signature
   (count, shape, size, drill, pitch) -- the same signature machinery
   `footprint_lineage_service.py` already builds for drift comparison
   is directly reusable here.
3. Compare against every footprint resolvable via the project's
   `fp-lib-table` (KiCad-bundled + SPCoast curated) using a
   **signal-voting scorer** ported from
   `SophisticatedInventoryMatcher._evaluate_non_passive_signals`/
   `_calculate_match_score`, rather than a hand-rolled two-signal
   AND/OR rule:
   - **Name/identity signal**: reuse
     `_normalize_identifier`/`_tokenize_identifier`/
     `_token_overlap_ratio` directly -- it normalizes unit/synonym text
     (already canonicalizes `SOIC`/`SOP`/`SSOP`->`smalloutline`,
     `DPAK`/`D2PAK`->`to252`, `TOnn`->`toN`, which directly
     disambiguates `TO92-CBE` against KiCad's `TO-92` family),
     tokenizes, then scores via a Jaccard-style overlap ratio with the
     three confidence tiers jBOM already tuned (>=0.80 strong / >=0.60
     medium / >=0.40 weak) -- a real fuzzy-match algorithm, not naive
     substring containment, and it would correctly keep `G5V-2` and
     `G2RL-2` from token-overlapping strongly (no shared normalized
     tokens beyond generic relay terms).
   - **Package-family signal**: reuse
     `extract_package_from_footprint`/`footprint_matches_package`
     (`package_matching.py`)'s curated SMD/THT package-token table
     (SOT-23, TO-92, DIP, 0603, etc., dash-insensitive) as a second,
     independent vote -- it classifies package *family* from the name
     string alone, complementary to (not a substitute for) real pad
     geometry.
   - **Geometry signal**: pad count/shape/drill/pitch read directly
     from the imported `.kicad_pcb`'s real sexp data -- strictly
     better evidence than jBOM's text-regex proxies for the same idea
     (`_extract_pin_count_candidates`/`_extract_pitch_candidates_mm`
     parse pin-count/pitch out of free-form inventory text because
     jBOM has no geometry to read; this checker can read the real pad
     blocks instead, so this signal should carry more weight here than
     its jBOM analog does for inventory matching).
   - **Hard-reject short-circuits**: port the *pattern* (not the
     specific thresholds) of flagging a structural mismatch (e.g.
     pad/pin-count conflict, package-family conflict) as a hard reject
     regardless of accumulated score -- this is what keeps a strong
     name match from overriding a genuine geometry mismatch.
4. Sum weighted per-signal contributions into a single score (mirroring
   `_calculate_match_score`'s additive model) instead of a rigid
   both-signals-must-agree gate; treat the top-scoring library
   candidate -- with a minimum-margin check over the runner-up,
   mirroring `MatchingOptions.non_passive_top_margin` -- as the
   reported duplicate candidate, surfaced with its full per-signal
   contribution breakdown for human review, matching the
   `debug_info`/`contributions` shape jBOM already produces.

**Scope note**: this pass deliberately sampled 2 boards out of a much
larger `~/Dropbox/eagle/*` tree (chosen for small, diverse real-world
coverage, not exhaustiveness) -- correct as far as it goes, not a claim
of completeness. A future spike should run the same procedure across
more boards before treating the candidate list above as final, and
should pad-geometry-verify the "not yet verified" candidates above.

**Status**: Design-only / data-gathering pass, no detector
built. Two directly reusable, already-implemented primitives are now
identified across two different projects:
`poc/services/footprint_lineage_service.py`'s pad-signature extraction
(kDoctor) for the geometry signal, and jBOM's
`sophisticated_inventory_matcher.py` signal-voting scorer plus
`package_matching.py`'s package-family table (both under
`jBOM/src/jbom/{services,common}/`) for the name/identity and
package-family signals. The net-new work narrows to: (a) the
Eagle-import-then-extract pipeline step, (b) the fp-lib-table-wide
candidate-enumeration loop, and (c) porting/re-tuning jBOM's scoring
weights and hard-reject thresholds to this domain -- its exact numeric
weights were tuned for inventory-vs-schematic matching, not
footprint-vs-footprint matching, and should be re-validated against
this checker's own confirmed-duplicate and false-positive cases above
before being trusted as-is. See `docs/CHECKS.md`'s "PCB-domain checks
explicitly pruned or deferred" entry for this checker's overall status.

---

## Process

### Doctrine: Read F8 reports and DRC --schematic-parity

**Overview**: Both genuine hardware finds of the founding session came
from warnings most people skip.

**Status**: Educational content; not a checker/fixer pipeline entry on
its own -- the detectors it points at are covered in other sections.

---

### Doctrine: GUI-for-geometry, script-for-cosmetic

**Overview**: Any edit that can move or detach copper/wires goes
through the GUI with diff verification. File-level edits reserved for
provably-safe changes (reference renames, exclusion comments,
metadata).

**Status**: Design principle for fixer safety classification -- not a
check itself, but the rule other entries' `manual-mechanical` vs
`auto` classifications should follow.

---

### Doctrine: Never edit project files while KiCad has them open

**Overview**: File edits with the GUI open risk silent overwrite;
refuse or warn based on lock-file detection.

**Status**:

| Stage | Status | Confidence | Notes |
|---|---|---|---|
| Checker | automated-checker-exists | — | lock-file detection exists in jBOM (`ProjectContext.is_locked`); precondition gate (CHECKS.md #12) |
| Fixer | auto | HIGH | refuse or warn before proceeding; no remediation needed beyond not touching the file while locked |

---

### Doctrine: Report schematic locations via the worksheet zone grid, not raw coordinates

**The rule**: Raw `(x, y)` coordinates -- in any unit -- aren't a
useful way to tell a human where a finding is on a schematic sheet.
Nobody has a ruler in hand, and mm-vs-mils is an easy, confusing
mismatch even when the underlying numbers agree. The worksheet's own
printed zone-reference grid (letters down one edge, numbers along
another, e.g. "A2") is the mechanism actually meant for this, and the
one a human will use to navigate a printed or on-screen sheet.
RefDes-only search doesn't substitute for it either -- it requires
already knowing the exact RefDes, and gives no sense of neighbors or
context.

**Reporting habit**: give the worksheet zone reference plus nearby
RefDes/neighbors when reporting a finding's location, not raw
coordinates alone.

**Empirical findings (Step-05 pathfinding, 2026-07-25)**:
- The zone grid is a purely visual/rendering artifact of the
  `.kicad_wks` template (drawn lines + auto-incrementing text labels)
  -- KiCad does not track or expose a "which zone is this symbol in"
  property internally. Computing it requires the actual page
  dimensions and the configured zone count, not the template's
  literal spacing value (its `incrx`/`incry` of 50mm is a
  per-template-authoring convenience, not the real on-page spacing).
- Reverse-engineered from two known reference points (USLetter
  landscape, 5 columns): zone width is the actual page dimension
  divided by the zone count (~55.88mm per column here), not the
  template's raw increment (50mm) -- the latter gives visibly wrong
  answers for points more than one column in.
- Not yet verified against KiCad's own source/documented algorithm --
  confirmed only by fitting two human-provided data points.

**Status**: Design-only, not yet built. A `poc/*.py` helper
(page dimensions + zone count -> zone-reference lookup) is a plausible
small addition to the reporting layer, but needs a source-verified or
documented formula -- not just curve-fitting through two points --
before it's trustworthy enough to bake into general reporting.

---

## Reporting

How kDoctor should write up a findings report, distinct from what it
detects. Established via direct editorial review (Step-05 pathfinding,
2026-07-27) of a draft report against a real project -- the corrections
below are the reusable lessons, not a one-off style nitpick.

### Doctrine: Standard findings-report shape

**Overview**: A report leads with a severity-bucketed summary, not a
flat list of findings. Every finding gets classified into exactly one
of:
- **Severe** -- needs a human decision or fix; genuinely uncertain or
  risky if left alone.
- **Benign** -- a real, detectable difference, but the expected/correct
  state given context (e.g. `exclude_from_bom` set on a non-populated
  board-outline footprint). Tallied, not narrated.
- **Informational** -- worth knowing, not actionable by the user (e.g.
  a likely KiCad-internal serialization quirk).
- **Excluded** -- an ERC/DRC violation the designer has already
  formally excluded with a rationale comment.

Only **Severe** (and, briefly, **Informational**) findings earn the
full per-issue-type writeup:
- `## <Issue Type Heading>`
- `**Found**: <N> instances`
- `### Typical finding` -- one generic, plain-language line showing
  what the tool's own output looks like, with severity/error-code
  bracket notation and specific values stripped out (those belong in
  Specifics, not here).
- Prose description -- what's actually happening mechanically, why it
  can matter, framed as awareness rather than a verdict (see the next
  doctrine below).
- `### Options` -- generalized fix approaches, best-to-worst, always
  including an explicit "accept and exclude" option (see the
  exclusion-option doctrine below).
- `### Specifics` -- one numbered entry per actual instance found, with
  real values/RefDes/paths, not a generic restatement.

**Benign** findings get tallied in the summary table and, at most, a
one-line list -- no Options section, since there's no decision to make.

A report also carries a **Fabrication / Supply-chain notes** section,
separate from the severity table: components that *are* real,
placeable/orderable parts (not board-outline/silkscreen/copper-only
footprints) carrying `dnp`, `exclude_from_pos_files`, or
`exclude_from_bom` are listed there for awareness, since a real part
being silently un-populated or un-ordered is a materially different
signal than the same attributes on a non-populated footprint. State
explicitly when this section is empty -- that's a real, useful
confirmation, not something to omit.

**Empirical evidence (Step-05 pathfinding, 2026-07-27)**: an earlier
draft treated 4 footprint-attribute/graphics differences as equal-
weight findings, each with a full Options/Specifics writeup. Corrected:
none of the 4 involved a real placeable component (board outline,
silkscreen label, solder jumper, and a fill-keyword serialization
quirk), so all 4 collapsed to Benign/Informational tallies and the
Fabrication/Supply-chain-notes section for that report was empty.

**Rationale**: this shape works as both a learning guide (the prose +
options teach the underlying issue once, generally, for the findings
that actually need it) and a punchlist (the specifics are directly
actionable) -- without burying the handful of things that actually need
a decision under a pile of expected, non-actionable differences.

**Status**: Design pattern for any reporter that ingests a
list of findings and presents them to a human; not a checker/fixer
pipeline entry itself. Not yet a shared template/renderer in `poc/*.py`
-- each checker's CLI currently prints its own ad hoc format, and none
of them currently classify findings by this severity model (they emit
raw MATCHES/DRIFTED-style states).

---

### Doctrine: Report what's true, not what you presume should be true

**Overview**: A cross-field/cross-document comparison finding (e.g.
schematic vs. PCB title-block fields disagreeing) must not presume a
"these should always match" policy unless that's actually established.
Different fields have different legitimate semantics, and treating
every disagreement as an error is both inaccurate and bad mentoring --
it trains the user to distrust or ignore the checker once they hit the
first false alarm.

**Empirical evidence (Step-05 pathfinding, 2026-07-27)**: a draft
report on sch/pcb title-block mismatches treated every field the same
way ("pick the correct value, set it on both sides"). Corrected,
per-field reality is materially different:
- `Comment9` (status) disagreeing is *not* automatically a problem --
  it can reflect completely normal revision-lifecycle asynchrony (e.g.
  a committed schematic at rev 1.0 "active" paired with a PCB rev 1.0B
  still "experimental" while a new revision is in progress). Whether
  it's a real issue or expected async is a judgment call for the human,
  not something the checker should assume either way.
- `Comment2` (project description) *should* generally agree across sch
  and pcb -- when it disagrees, that's a real, fixable question of
  which value (or a new third value) is correct.
- `Comment3`/`Comment4` are legitimately document-specific and can be
  the same, different, or empty on each side -- these should be
  reported informationally (`sch: <value>  pcb: <value>`) if at all,
  never flagged as a "mismatch."
- Where a project's `Company` field resolves to a known convention
  (`MRCS`/`SPCoast`), there may be company-specific rules about which
  fields must agree -- a candidate for an actual validated check later,
  not something to assume today.

**Reporting habit**: before writing "X and Y disagree" as a problem,
ask what the field is actually *for* and whether disagreement is even
meaningful for it. Frame genuinely ambiguous cases (like `Comment9`) as
awareness ("this may or may not matter here") with a worked example,
not as a flat error.

**Status**: Design correction for report-writing; not a checker/fixer
pipeline entry itself. The underlying checker
(`check_metadata_conventions.py`) still treats all five
field-agreement checks as equal-severity findings -- narrowing
`Comment9`'s severity/framing specifically is flagged but not yet
implemented (see the existing "future spike" open question in the
Metadata section above, which this doctrine sharpens).

---

### Doctrine: Don't invent downstream consequences you haven't verified

**Overview**: Describing *why a finding might matter* must stick to
mechanically-verified facts, not plausible-sounding but unconfirmed
risk narratives. A specific, invented consequence ("your BOM generation
is either silently missing a real part or silently including a
mechanical-only one") reads as authoritative but is not something the
checker actually verified -- if it turns out wrong, it damages trust in
real findings the checker *does* verify.

**Empirical evidence (Step-05 pathfinding, 2026-07-27)**: a draft
report on footprint-library drift asserted a specific BOM-generation
failure mode that was never checked against how BOM generation actually
consumes these attributes -- called out directly as "made up slop."
The corrected framing sticks to what's actually known: the placed
instance and the library disagree; either the library was updated since
placement, or the designer deliberately edited the instance for a
reason the checker can't see. Report the disagreement and let the
designer interpret its significance.

**Reporting habit**: for every consequence/risk sentence in a report,
ask "did I verify this, or does it just sound plausible?" If it's the
latter, cut it or reframe it as a question rather than a claim.

**Status**: Editorial discipline; not a checker/fixer pipeline entry --
applies to every future hand-written or LLM-generated report section.

---

### Doctrine: Verify tool behavior empirically before asserting it in a report

**Overview**: Claims about what a KiCad tool does or doesn't detect
("DRC never flags X") must be checked against the actual tool output on
real data before being stated in a report, not asserted from general
impression or memory.

**Empirical evidence (Step-05 pathfinding, 2026-07-27)**: a draft
report claimed PCB footprint drift gets "zero warning from DRC." This
was wrong in the general case -- `lib_footprint_mismatch` is a real,
configured DRC rule that had already fired earlier in this same
project's history (see the footprint-drift doctrine above). Checking
`kicad-cli pcb drc`'s actual JSON output against the current 4 findings
produced the real, more precise answer: it fires for none of them,
likely because its scope is geometry (pads/graphics/3D models), not
attribute-level settings, and it treats one of the four differences as
equivalent internally. The corrected claim is narrower and defensible;
the original one was not, despite sounding reasonable.

**Reporting habit**: run the actual command/tool against the actual
file before writing a sentence about what it does or doesn't catch.

**Status**: Editorial discipline; not a checker/fixer pipeline entry,
but also a good candidate for a standing pre-publish check on any
generated report ("does this report assert any tool behavior that
wasn't captured in a command run this session?").

---

### Doctrine: Stay inside kDoctor's own domain boundary when framing options

**Overview**: kDoctor's job is electro-mechanical correctness and
quality, not supply-chain/procurement classification (BOM inclusion,
position-file inclusion, sourcing) -- that space is deliberately owned
by jBOM. A finding that touches both (e.g. a footprint's
`exclude_from_bom`/`exclude_from_pos_files` attrs disagreeing between
placed instance and library) should be surfaced, but the report must
not make the supply-chain call itself.

**Empirical evidence (Step-05 pathfinding, 2026-07-27)**: a draft
report concluded a library was "stale" based on a BOM/pos-file
attribute disagreement -- overstepping into a decision that isn't
kDoctor's to make. jBOM's own inventory data is the better cross-check
for this class of question (a candidate future check: lint jBOM's
inventory classification against SPCoast library attr settings for
alignment), not kDoctor inferring intent from the PCB file alone.

**Reporting habit**: when a finding straddles kDoctor's and jBOM's
domains, describe the disagreement and point at the right tool/data
source for resolving it -- in the Fabrication/Supply-chain-notes
section (see the report-shape doctrine above) for real components,
omitted entirely for non-placeable footprints where the attributes are
expected -- rather than resolving it inside kDoctor's own report.

**Corrected (Step-05 pathfinding, 2026-07-27)**: the first version of
this doctrine entry itself modeled the mistake it was describing --
several sentences of meta-commentary about whose "territory" a finding
belongs to and what "our job is/isn't," for a case (non-populated
footprints) where the right answer is simply not to raise the finding
as a decision at all. Don't narrate the reasoning for staying in scope;
just apply it -- see "cut self-referential process narration" below.

**Status**: Design boundary; not a checker/fixer pipeline entry itself,
not yet enforced by any checker, worth keeping in mind as new PCB-side
checks are built.

---

### Doctrine: Cut self-referential process narration from reports

**Overview**: A report should state facts and, where a decision is
genuinely needed, the options -- not explain kDoctor's own reasoning
process, philosophy, or scope boundaries inline. Sentences like "this
check has no way to know which applies" or "our job is to surface the
disagreement, not decide which side is right" are about the tool, not
the project, and read as padding even when factually accurate.

**Empirical evidence (Step-05 pathfinding, 2026-07-27)**: a draft
report's footprint-drift section included a full paragraph explaining
that the checker "has no way to know" why a difference exists and that
"our job is to surface... not decide" -- called out directly as
"pedantic blathering and pontification that doesn't belong." Once the
underlying findings were correctly reclassified as Benign (see the
report-shape doctrine above), the paragraph had nothing left to justify
and was simply deleted, not trimmed -- the fix for over-explaining a
non-decision is to stop presenting it as a decision, not to shorten the
explanation.

**Reporting habit**: if a sentence is about kDoctor's own scope,
process, or uncertainty rather than the project's actual state, cut it.
If a finding doesn't need a decision, don't write a paragraph justifying
why it's hard to decide -- reclassify it instead.

**Status**: Editorial discipline; not a checker/fixer pipeline entry.

---

### Doctrine: "Accept and exclude" is always a legitimate option, never a last resort

**Overview**: Every findings report's Options list should include an
explicit, neutrally-worded "accept this and exclude it (with a
rationale comment)" option -- consistent with kDoctor's existing
exclusion-hygiene doctrine (Power modeling section) -- rather than
framing "leave it as-is" as something a competent designer would never
do.

**Empirical evidence (Step-05 pathfinding, 2026-07-27)**: a draft
report's options list for embedded-worksheet drift ended with "Leave
the stale embed -- never correct; this is exactly the kind of silent
gap this check exists to close," called out directly as "simply bad
advice." The corrected framing lists it neutrally alongside the other
options: update from the original, switch to a live link, or leave it
as-is and exclude the finding.

**Reporting habit**: never write an option as "never do this" unless
it's actually unsafe (e.g. leaving a real electrical defect
unaddressed) -- a designer choosing to formally accept a known,
documented deviation is a legitimate outcome this whole exclusion
mechanism exists to support.

**Status**: Editorial discipline; not a checker/fixer pipeline entry
itself, though already partially enforced mechanically by
exclusion-hygiene checking (an exclusion without a comment is
flagged), which is the right place to enforce it, not by discouraging
exclusion as a choice in the first place.

---

### Doctrine: Give concrete, step-by-step remediation instructions, not vague GUI hand-waving

**Overview**: When a fix option requires a GUI action, spell out the
actual menu path and steps (per platform, if it differs) rather than a
generic "use the GUI to re-select/re-apply X."

**Empirical evidence (Step-05 pathfinding, 2026-07-27)**: a draft
report's embedded-worksheet fix option said "KiCad GUI: re-select/
re-apply the page layout file so it re-snapshots" -- vague enough that
a less experienced user has to go rediscover the exact steps
themselves. The corrected version gives the literal path (File > Page
Settings > Page layout description file), what to clear/select to
switch between an external reference and an embedded one, and a
fallback (edit `.kicad_pro`/layout files directly in a text editor if
the GUI misbehaves).

**Reporting habit**: for every GUI-driven fix option, either give the
exact steps or explicitly note that they still need to be worked out --
don't present vague guidance as if it were already a complete
instruction.

**Status**: Editorial discipline; not a checker/fixer pipeline entry,
but a good target for a shared per-platform "how to do X in KiCad"
snippet library once enough of these accumulate to be worth
deduplicating.

---
