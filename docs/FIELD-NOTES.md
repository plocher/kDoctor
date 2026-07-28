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

**The rule**: Every power net requires exactly one `power_out` pin
(e.g. a regulator VO) or a `PWR_FLAG`. Passive pins never drive power
nets.

**Design-time habit**: Drop a PWR_FLAG the moment you draw power entry
through connectors, fuses, diodes, FETs, or module socket pins — all
break the driver chain by construction.

**Detection**:
- ERC violation: `power_pin_not_driven`
- Detector exists: `kicad-cli sch erc` (CHECKS.md #1)

**Classification** (problem shape):
- Power net name (e.g. `+3V3`, `GND`, `+VDC`)
- Entry mechanism: connector pin / passive component / FET / regulator
- Existing drivers count: 0 (missing) / 1 (correct) / 2+ (conflict)
- Net topology: simple / split across sheets / mixed local+global

**Fix options** (fixer marketplace):
1. **Add PWR_FLAG** (safe, recommended for passive entry points)
   - Confidence: HIGH when entry is connector/passive/FET
   - Risk: none (PWR_FLAG is declaration only)
   - Placement policy (net-reuse-first, per Step-03/04 pathfinding):
     a. Export the netlist (`kicad-cli sch export netlist`) and find
        the net containing the undriven pin.
     b. If any *other* member of that net is already a power-type
        symbol (ref matching `#PWR*`/`#FLG*`/`#V*`, or `lib_id`
        starting `power:`), anchor the new PWR_FLAG at that symbol's
        own `(at x y)` -- power symbols place their pin at local
        origin, so this needs **no** geometry transform and is fully
        mechanical today.
     c. If no existing power symbol is on the net, do **not** guess a
        placement. Absolute pin-position resolution for an arbitrary
        multi-pin symbol (instance `(at x y rotation, mirror)` composed
        with the library pin's local `(at x y rotation)`) is a real,
        unbuilt primitive -- the finding should instead carry the net
        name and every other member (ref, pin, lib_id) as candidate
        anchor points, so a future arbiter/fixer-voting mechanism can
        present the choice to a human rather than the checker guessing.
   - User action (until (c)'s arbiter exists): Inform the user to
     manually edit the sch and give them the full context and rationale
     to help them understand what to do and why
2. **Change pin type to power_out** (requires library edit)
   - Confidence: MEDIUM when entry is true source (barrel jack center)
   - Risk: affects sibling projects using same symbol
   - User action: edit library symbol, Update Symbol in project
3. **Add power_out pin to existing component** (for regulators)
   - Confidence: LOW (wrong if this isn't a regulator)
   - Risk: pin type conflict if multiple drivers
   - User action: verify component is power source first

**Validation**:
- ERC violation clears
- Netlist unchanged (PWR_FLAG doesn't appear in netlist)
- No new pin conflicts introduced -- specifically, confirm the target
  net had **zero** existing drivers before adding a PWR_FLAG. Empirically
  observed failure mode (Step-04 pathfinding): placing a PWR_FLAG on an
  *already-driven* net (e.g. a regulator's `VO`/output pin, which is
  correctly `power_out`) doesn't fix anything -- it creates a new ERC
  `pin_to_pin` conflict (two `Power output`-type pins tied together).
  See CHECKS.md #18 for the detector this implies.

**Automation status**: Tier 2/3 (detector exists; classifier needs
power topology understanding; fixer marketplace needs voting logic;
add-PWR_FLAG could be Tier 2 guided fix)

---

### Doctrine: PWR_FLAG marks power entry, not a hack

**The rule**: Exclusions are the wrong tool for power errors. They
silence the checker; if the real source is later removed, ERC stays
quiet. PWR_FLAG documents intent on the schematic itself.

**Detection**:
- Exclusion hygiene check: `power_pin_not_driven` violations that are
  excluded rather than fixed
- Detector gap: need to cross-reference ERC exclusions with power nets

**Classification**:
- Excluded violation: UUID, net name, pin location
- Exclusion comment quality: empty / vague / specific

**Fix options**:
1. **Remove exclusion + add PWR_FLAG** (recommended)
   - Confidence: HIGH
   - Risk: ERC will show violation until PWR_FLAG placed
2. **Improve exclusion comment** (temporary, not recommended)
   - Confidence: LOW (doesn't fix root cause)
   - Risk: masks real problem

**Validation**:
- Exclusion removed from `.kicad_pro`
- ERC clears via PWR_FLAG, not exclusion

**Automation status**: Tier 3 (requires understanding why exclusion
was used instead of proper fix)

---

## Pin electrical types

### Doctrine: Connector pins are Passive

**The rule**: A connector doesn't drive; whatever is plugged into it
does. Eagle `sup`/`out` directions must be normalized to Passive
during/after import.

**Design-time habit**: Set all connector pins to Passive unless
representing a true embedded source. Fix in the library, not per
instance.

**Detection**:
- Pin type audit: connector symbols with `power_out`/`output` pins
- Detector gap: need symbol library + footprint correlation to
  identify connectors

**Classification**:
- Symbol type: connector / true source (barrel jack) / other
- Pin types found: passive / power_out / output / etc.
- Usage context: power entry / signal / mixed

**Fix options**:
1. **Change pin type to Passive in library** (recommended)
   - Confidence: HIGH for connectors
   - Risk: minimal (Update Symbol afterwards moves no pins)
   - Side effect: sibling projects show `lib_symbol_mismatch` until
     they update
2. **Keep as power_out for true sources** (exception)
   - Confidence: MEDIUM for barrel jack center pin
   - Risk: pin conflict if multiple drivers tied together
3. **Override per instance** (wrong, don't do this)
   - Confidence: NONE
   - Risk: library fix doesn't propagate

**Validation**:
- Library symbol updated
- Update Symbol in project shows no pin movement
- ERC violations clear or convert to expected mismatches

**Automation status**: Tier 2 (detector needs library+footprint
analysis; fixer requires library edit workflow; validation exists)

---

## Symbols vs footprint pads

### Doctrine: Every copper pad needs a symbol pin

**The rule**:
- **Exposed pads (EP)**: Add a pin numbered like the pad (e.g. `9`),
  named for its net function (e.g. `D` for drain), type Passive,
  **stacked** on an existing same-net pin so no schematic rewiring
  needed.
- **True NC pins**: Add an `Unconnected`-type pin (may be hidden) so
  pad↔pin association exists and ERC polices accidental wiring.

**Design-time habit**: Check F8 update warnings for "No net found for
component X pad N" — these are real defects.

**Detection**:
- F8 update warnings: "No net found for component X pad N (no pin N in
  symbol)"
- Direct: compare footprint pad numbers vs symbol pin numbers
- Detector: CHECKS.md #8 (manual today, needs netlist libparts parser)

**Classification** (requires component knowledge):
- **Exposed pad**: thermal/electrical pad that should be connected
  - Indicators: FET/regulator packages, pad 9/EP/EPAD naming, no NC
    marking in datasheet
  - Risk: HIGH (floating power pad, thermal failure)
- **Genuine NC**: intentionally unconnected pin
  - Indicators: datasheet says NC, BAT54 pad 2 pattern
  - Risk: LOW (cosmetic warning only)

**Fix options**:
1. **Add stacked EP pin** (for exposed pads)
   - Confidence: requires datasheet confirmation
   - User action: edit symbol, add pin, stack on existing drain/power
     pin, Update Symbol, route copper
   - Validation: F8 warning clears, netlist shows new pin, DRC clears
2. **Add unconnected-type pin** (for genuine NC)
   - Confidence: requires datasheet confirmation
   - User action: edit symbol, add pin type=Unconnected, Update Symbol
   - Validation: F8 warning clears, pad remains unconnected by design
3. **Ignore** (wrong unless datasheet proves safe)
   - Confidence: NONE without datasheet evidence

**Validation**:
- F8 update warning clears
- For EP: netlist shows pin, DRC shows pad connected
- For NC: netlist shows pin type unconnected, pad unnetted

**Automation status**: Tier 3 (detector exists manual; classifier
requires component datasheet knowledge or user confirmation; fix
requires library edit + schematic rewiring for EP; NC is Tier 2)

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

**Automation status**: Tier 1 (deterministic parser fix, complete as of
2026-07-21)

---

### Doctrine: Change Symbol with all checkboxes unchecked

**The rule**: Leave every update/reset-fields checkbox unchecked when
using Change Symbol. Verify value + footprint survive using netlist
components diff.

**Design-time habit**: Prefer "change symbols matching library
identifier" for bulk remaps. Always diff the netlist components
section afterwards.

**Detection**:
- Netlist components diff shows value/footprint changes after symbol
  remap
- Detector: CHECKS.md #3 (netlist diff — exists in POC)

**Classification**:
- Change type: value lost / footprint lost / both / fields added
- Scope: single component / bulk remap

**Fix options**:
1. **Undo and re-run with checkboxes off** (if caught immediately)
2. **Manual restoration** (inspect netlist diff, restore from backup)
3. **Prevention check** (future: warn before Change Symbol if
   checkboxes are enabled)

**Validation**:
- Netlist components section unchanged except for lib_id
- Value, footprint, critical fields preserved

**Automation status**: Tier 2 (detector exists; classifier trivial;
fixer is prevention warning + manual restoration recipe)

---

### Doctrine: Update Symbol preserves instance fields by default

**The rule**: Update Symbol (from library) preserves instance fields
by default, but library default fields can still overwrite. Always
verify with netlist components diff.

**Detection**: Same as Change Symbol — netlist components diff

**Automation status**: Tier 2 (same detector/validator as Change
Symbol)

---

### Doctrine: Promoting a cached symbol

**The rule**: Open embedded copy (Ctrl+E), File → Save As into target
library. Identical geometry = zero risk remap afterwards.

**Automation status**: Tier 2 (recipe for user; detector for
cache-only symbols exists in CHECKS.md #10 design)

---

### Doctrine: After Eagle import, remap + align to grid

**The rule**: Remap symbols to maintained libraries promptly and run
Align Items to Grid. Half-mil offsets surface years later as phantom
opens.

**Detection**:
- Off-grid artifacts: CHECKS.md #9
- Library dependency audit: CHECKS.md #10

**Automation status**: Tier 1/2 (off-grid detection is Tier 1;
library remap is Tier 2 guided workflow)

---

## Exclusions

### Doctrine: Legitimate only for physical design intent

**The rule**: Exclusions are legitimate only for **physical design
intent** DRC cannot know: socketed modules stacking courtyards, edge
connectors overhanging board outline. **Always with a comment**.

**Detection**:
- Exclusion hygiene: CHECKS.md #6
- Missing/empty comments in `.kicad_pro` exclusions

**Classification**:
- Exclusion type: ERC vs DRC
- Violation type: power / pin conflict / courtyard / clearance / etc.
- Comment quality: empty / generic / specific design intent
- Staleness: matches live violation / orphaned

**Fix options**:
1. **Add specific comment** (for legitimate design intent)
   - Confidence: requires user to articulate intent
   - Validation: comment is non-empty and specific
2. **Remove exclusion + fix root cause** (for non-physical issues)
   - Confidence: depends on violation type
3. **Remove stale exclusion** (no matching violation)
   - Confidence: HIGH
   - Validation: exclusion gone, no new violations

**Automation status**: Tier 2 (detector exists in CHECKS.md #6; stale
removal is safe auto-fix Tier 1; comment prompting is Tier 2)

---

## Annotation

### Doctrine: Every component needs a unique reference designator

**The rule**: No two components may share the same reference
designator. Duplicates break netlist export, BOM generation, and PCB
synchronization.

**Design-time habit**: Re-annotate (Tools → Annotate Schematic) after
adding design blocks, copying subcircuits, or importing content.
KiCad's auto-increment during placement prevents most duplicates, but
block/paste operations bypass this safety.

**Detection**:
- ERC violation: `duplicate_reference`
- Detector exists: `kicad-cli sch erc` (CHECKS.md #4)
- Corroborator: `kicad-cli sch export netlist` emits "annotation
  errors" warning to stdout

**Reproduction (failure injection)**: Place a design block containing
components whose reference designators collide with existing
components in the schematic; or manually copy/paste a subcircuit
without re-annotating.

**Classification** (problem shape):
- Collision type: different symbols sharing same refdes (e.g. J13 =
  Conn_01x02 + Conn_01x04) vs identical symbols
- Scope: single collision / multiple collisions
- Source: design block placement / manual copy-paste / hierarchical
  sheet flattening

**Fix options**:
1. **Run Tools → Annotate Schematic** (recommended, safe)
   - Confidence: HIGH
   - KiCad resolves all duplicates automatically
   - Risk: reference designators change (BOM/assembly line numbers
     shift)
   - Validation: ERC clears, netlist exports without warnings, BOM
     shows correct component count
2. **Manual renumbering** (for preserving specific refdes assignments)
   - Confidence: MEDIUM (error-prone for large collision sets)
   - User action: identify which instance should keep the original
     refdes, manually renumber conflicting instances
   - Validation: same as option 1

**Validation**:
- ERC `duplicate_reference` violations cleared
- Netlist export produces no "annotation errors" warning
- BOM component count matches schematic symbol count
- PCB update (if PCB exists) shows no spurious deletions/additions

**Automation status**: Tier 1 (detector exists, deterministic); fixer
is Tier 2 (requires KiCad GUI's Annotate Schematic tool or equivalent
API when available — mechanical algorithm exists but not exposed via
CLI today)

---

### Doctrine: Complete annotation before schematic finalization

**The rule**: Symbols must have concrete reference designators (e.g.
`R5`, `U3`) before netlist export. Question-mark suffixes (e.g.
`J_{I2C-IN}?`, `R?`) indicate incomplete annotation.

**Design-time habit**: Run Tools → Annotate Schematic before saving
the schematic as "complete" or exporting to PCB. Question marks are
KiCad's placeholder for "user hasn't assigned a number yet."

**Detection**:
- ERC violation: `unannotated`
- Pattern: reference designator ending in `?` character
- Detector exists: `kicad-cli sch erc`

**Reproduction (failure injection)**: Place a symbol and leave its
reference designator field as the default placeholder (e.g. `J?`,
`U?`); or manually edit a symbol's reference to append `?`.

**Classification** (problem shape):
- Unannotated symbols typically result from:
  - New component placement without annotation
  - Design block containing placeholder refdes
  - Manual editing that reverted a concrete refdes to placeholder

**Fix options**:
1. **Run Tools → Annotate Schematic** (recommended, safe)
   - Confidence: HIGH
   - KiCad assigns concrete numbers to all `?`-suffixed symbols
   - Risk: none (only affects placeholders)
   - Validation: ERC clears, all refdes have concrete numbers
2. **Manual assignment** (for specific numbering requirements)
   - Confidence: MEDIUM
   - User action: edit symbol properties, replace `?` with specific
     number
   - Validation: same as option 1

**Validation**:
- ERC `unannotated` violations cleared
- No reference designators contain `?` suffix
- Netlist exports successfully with all components numbered

**Automation status**: Tier 1 (detector exists, deterministic); fixer
is Tier 2 (requires KiCad GUI's Annotate Schematic tool or manual
field edit)

---

### Doctrine: One numbering style per project

**The rule**: KiCad-native power style is `#PWR0<n>`. `#`-prefixed
refs are invisible to netlist/PCB/BOM, so unification is safe — but
duplicates still break annotation and netlist export.

**Detection**:
- Power reference style audit: multiple styles detected
- Duplicate reference detection: CHECKS.md #4
- Detector exists: `poc/renumber_power_refs.py`

**Classification**:
- Reference prefix: `#PWR`, `#FLG`, `#3V`, `#GND`, etc.
- Numbering style: `01` vs `1` vs `001`
- Duplicates present: yes/no

**Fix options**:
1. **Renumber to unified style** (safe auto-fix)
   - Confidence: HIGH (proven in POC)
   - Validation: netlist byte-identical, ERC unchanged, no duplicates
   - Automation exists: `poc/renumber_power_refs.py`

**Automation status**: Tier 1 (complete detector→fixer→validator in POC)

---

## Net labeling

### Doctrine: Use consistent label scope per net

**The rule**: A net should use either global labels or local labels
consistently, not both. Mixing local and global labels on the same
net is legal but creates confusion about scope intent — KiCad warns
via `same_local_global_label` ERC violations.

**Design-time habit**: When placing design blocks (which use global
labels at boundaries) near other subcircuits, use global labels
throughout. Convert local labels to global labels when they connect
to design block nets.

**Detection**:
- ERC violation: `same_local_global_label`
- Pattern: same net name appears as both a global label and a local
  label
- Detector exists: `kicad-cli sch erc`

**Reproduction (failure injection)**: Place a design block with global
labels (e.g. I2C block with global `SCL`/`SDA`), then wire those nets
to a component using local labels (e.g. MCP23017 with local `SCL`/`SDA`).

**Classification** (problem shape):
- **Design block + subcircuit boundary**: Global labels from design
  block meet local labels from hand-placed components (most common,
  observed in Step-04 pathfinding)
- **Accidental scope mismatch**: Designer used local label when global
  was intended, or vice versa
- **Legacy import artifact**: Eagle/other tool imports may create
  mixed label types

**Fix options**:
1. **Convert local labels to global** (recommended when design blocks
   are involved)
   - User action: in KiCad, edit each local label, change type to
     global
   - Confidence: HIGH — preserves net connectivity, only changes scope
     declaration
   - Rationale: design blocks inherently use global labels (flat
     namespace); extending global scope to connected nets is consistent
   - Validation: ERC clears, netlist unchanged (same net, just
     consistent labeling)
2. **Convert global labels to local** (only if net is truly local-scope)
   - Confidence: MEDIUM — only valid if the net doesn't cross sheet
     boundaries or connect to other global-label subcircuits
   - Risk: if the global label was intentional (e.g. connects to other
     sheets), this breaks connectivity
3. **Leave as-is if intentional** (rare)
   - Confidence: LOW — rarely the right answer; the ERC warning exists
     for a reason
   - Only valid if there's a specific design intent for mixed scope

**Validation**:
- ERC `same_local_global_label` violations cleared
- Netlist export: same net name appears in same net, connectivity
  unchanged
- Visual inspection: wires still connected

**Automation status**: Tier 2 (detector exists, deterministic);
fixer requires **label ancestry analysis** to determine which labels
are from design blocks (must stay global) vs hand-placed (can be
converted). Safe guided fix: present user with list of local labels
on the affected net, suggest converting them to global, user confirms.

**Empirical fix (Step-04 pathfinding, 2026-07-22)**:
- SCL and SDA nets had global labels (from I2C design block) + local
  labels (from MCP23017 expander wiring)
- Fix: converted local labels to global
- Result: ERC warnings cleared, connectivity preserved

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

**The rule**: Conventions can only be checked for companies kDoctor
knows: `MRCS` and `SPCoast`. Any other `Company` value (including
empty) short-circuits every other metadata rule -- there's no template
to check against.

**Design-time habit**: Set `Company` to `MRCS` or `SPCoast` immediately
when starting a new project; don't leave it as a KiCad default/empty.

**Detection**: `Company` not in `{mrcs, spcoast}` (case-insensitive).
Detector exists: `poc/check_metadata_conventions.py` (`company_unknown`).

**Fix options**:
1. **Add Company=MRCS** or **Add Company=SPCoast** (present both as
   suggested-fixer choices; kDoctor cannot infer which company a project
   belongs to)
   - Confidence: requires the user to pick -- this is exactly a
     fixer-marketplace "present choices" case, not a mechanical default
   - Each choice also sets the paper size to `USLetter` and the
     `page_layout_descr_file` to that company's `.kicad_wks`:
     `MRCS` → `~/Dropbox/KiCad/SPCoast_KiCad_Library/templates/MRCS/MRCS.kicad_wks`;
     `SPCoast` → `~/Dropbox/KiCad/SPCoast.kicad_wks`

**Automation status**: Tier 2 (detector exists; fix requires a
two-choice human decision, no voting/arbiter mechanism built or planned
for the pathfinder sequence -- present the choice directly).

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

**Detection**: `poc/check_metadata_conventions.py`
(`comment9_taxonomy`, `issue_date_format`, `sch_revision_format`,
`pcb_revision_relation`, `comment1_required`, `comment2_required`),
each `Finding` now carrying a `severity` of `error` or `warning`.

**Fix options**:
1. **Set Comment9 directly** when the correct status is known (e.g.
   `experimental` for an in-progress project) -- mechanical, safe.
2. **Fill in author/date/revision** incrementally, even pre-release --
   requires the user to supply real values; no safe default exists,
   but there's no reason to wait until release day to start.

**Automation status**: Tier 1 for setting a known-correct `Comment9`
value directly; Tier 2 for detection (always-on, severity-scaled);
Tier 3 for the release-completeness fields themselves (author/date/
revision), which need real human-supplied content, not a fixer.

---

### Doctrine: Sch/PCB title-block fields should usually agree -- but not all divergence is the same kind of finding

**The rule**: Company, `Comment9` (status), Issue Date, `Comment1`
(designer), and `Comment2` (summary/tagline) are each read from *both*
the schematic and PCB title blocks, with the common `sch_value or
pcb_value` fallback silently preferring whichever side is non-empty and
never comparing the two -- so a real disagreement (e.g. a typo entered
on only one side) produced zero signal as long as at least one side had
any value. Detection now explicitly compares both sides and flags a
mismatch finding whenever they disagree and both are non-empty.

**Empirical evidence (Step-05 pathfinding, 2026-07-25)**: on
`cpNode-IOX-broken`, this immediately caught `Comment9` disagreeing
(schematic `experimental` vs. PCB `experimantal` -- a genuine typo) and
`Comment2` disagreeing (schematic and PCB carry two different
descriptive sentences).

**Open question (flagged 2026-07-26, needs a future spike)**: all five
fields currently raise the same finding shape (default `error`
severity, no release-status scaling). That's likely right for
Company/`Comment9`/Issue Date -- project-wide facts that have no
legitimate reason to differ by domain. It's less clearly right for
`Comment2` (and possibly `Comment1`): kproj's model treats `Comment2`
as a tagline, and there may be legitimate reasons for a schematic's
tagline and a PCB's tagline to genuinely differ (e.g. describing
electrical function vs. a physical board variant/revision note) rather
than one side simply being stale or mistyped. Needs investigation before
assuming every `Comment2`/`Comment1` disagreement is a bug rather than
intentional per-domain content -- possibly a different severity, a
different check shape entirely (e.g. informational rather than error),
or per-field opt-out, once real-world usage patterns are understood.

**Detection**: `poc/check_metadata_conventions.py`
(`_check_field_agreement`, findings: `company_mismatch`,
`comment9_mismatch`, `issue_date_mismatch`, `designer_mismatch`,
`summary_mismatch`).

**Automation status**: Tier 2 (detector exists, deterministic); the
fix side is a human decision (which value is correct, or whether
divergence is intentional) -- not a mechanical fixer candidate.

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

**The rule**: A schematic `group`'s `lib_id` (e.g. `SPCoast:Power
Supply`) must resolve to a block registered in a `design_block_lib_table`
that actually exists on disk.

**Design-time habit**: Don't rename or move a `.kicad_blocks` library
directory, or edit `design-block-lib-table`, without checking what
projects reference it first.

**Detection**:
- A group carries a `lib_id` that doesn't match any registered
  library name, or the matching library's `<Block>.kicad_block/`
  directory doesn't exist on disk.
- Detector exists: `poc/services/design_block_service.py`
  (`check_broken_references`)

**Reproduction (failure injection)**: rename or delete the block's
`.kicad_block/` directory; or remove/rename the library's entry in
`design-block-lib-table`; or hand-edit the group's `lib_id` string in
the `.kicad_sch` to a nonexistent name.

**Classification** (problem shape):
- This is the design-block analog of the founding session's
  `lib_symbol_issues` finding: the placed content still works today
  (it was copied into the document at placement, not live-linked), so
  nothing breaks *now*. But the instance is a silently orphaned copy
  -- it can no longer be diffed against or updated from its source,
  and drift accumulates unnoticed.
- Root cause is almost always a moved/renamed/deleted block folder or
  a `design-block-lib-table` edit, not a schematic-side mistake.

**Fix options**:
1. **Re-register the missing library** (if the library moved, not
   deleted)
   - Confidence: HIGH if the library directory still exists somewhere
2. **Re-point the group's `lib_id`** to the block's new name/location
   - Confidence: MEDIUM -- requires confirming it's still the same
     subcircuit
3. **Knowingly accept the orphaned copy** (the block was intentionally
   retired)
   - Confidence: requires explicit user confirmation; this is a
     judgment call, not a mechanical fix

**Validation**:
- `lib_id` resolves to a registered, existing library/block again
- ERC/DRC unchanged (this fix never touches placed content)

**Automation status**: Tier 1 (detector exists, deterministic); fixer
is Tier 2/3 (requires a human decision among the three options above).

---

### Doctrine: A referenced block must carry usable metadata

**The rule**: Every design block a project actually places must have a
non-empty, non-placeholder `description` in its `<Name>.json`, a
present sibling `.kicad_sch`, and a well-formed name. Never audit
blocks a project *doesn't* reference -- a robust library will contain
many blocks irrelevant to any one project, and reporting on all of
them is not actionable (the "287 unused library symbols" problem).

**Design-time habit**: Fill in the description when saving a block
("Save As Design Block"), the same way you'd write a commit message --
it's the only record a teammate has of what the block does and why.

**Detection**:
- For every group with a resolvable `lib_id`: empty/placeholder
  `description`, missing `<Name>.kicad_sch`, or a malformed block name.
- Detector exists: `poc/services/design_block_service.py`
  (`check_referenced_block_hygiene`)

**Reproduction (failure injection)**: blank out (or set to a
placeholder like `"TODO"`) a referenced block's `<Name>.json`
`description`; or delete its sibling `.kicad_sch` file.

**Classification**:
- An incomplete block library entry looks reusable but silently fails
  downstream -- discovered broken only when someone actually tries to
  place or update it.

**Fix options**:
1. **Add a specific description** (recommended)
   - Confidence: requires the user to articulate intent
2. **Restore the missing sibling schematic** from backup/version control
   - Confidence: HIGH if a backup exists

**Validation**:
- `description` is non-empty and specific
- Sibling `.kicad_sch` exists and is the correct content

**Automation status**: Tier 1 (detector exists, deterministic); fixer
is manual (user edits `.json`/restores the file directly).

---

### Doctrine: A placed block instance must stay in sync with its source

**The rule**: A placed group's content (symbol set, values, footprints,
internal wiring) should match its canonical block's `.kicad_sch` unless
a divergence was deliberate and is tracked.

**Design-time habit**: If you need to hand-edit something inside a
placed block group, either push that change back into the shared block
(so every instance benefits) or consciously accept the instance is now
a one-off variant -- don't let it drift silently.

**Detection**:
- Resolve a group's member UUIDs to their symbol content, and diff
  that multiset against the canonical block's own `.kicad_sch` content.
- Detector exists: `poc/services/design_block_service.py`
  (`check_instance_drift`, `compare_instance_to_block`) -- the
  group-granularity analog of `symbol_lineage_service.py`'s
  single-symbol drift detection.

**Reproduction (failure injection)**: hand-edit a value, footprint, or
`lib_id` on a symbol inside a placed group without re-syncing; or add
/remove a symbol from inside the group boundary.

**Classification**:
- Catches silent local edits never pushed back to (or pulled from) the
  shared block -- a "looks fine, quietly wrong" defect, exactly the
  class of problem kdoctor exists to catch.
- The diff itself is deterministic; deciding *which side is correct*
  (the instance's edit, or the shared block) is a judgment call.

**Fix options**:
1. **Re-sync the instance from the block** (discard the local edit)
   - Confidence: HIGH if the local edit was accidental
2. **Promote the local edit back into the shared block**
   - Confidence: MEDIUM -- affects every other project using this block

**Validation**:
- Re-diffing the instance against the block shows no drift
- ERC/DRC unchanged; reference/footprint parity restored

**Automation status**: Tier 1/2 (detector exists, deterministic diff);
fixer is Tier 2 guided workflow (re-sync or promote), same GUI-driven
shape as `restore_link`/`update_from_parent` in symbol lineage.

---

### Doctrine: Design block library edits risk wire detachment

**The rule**: Editing a design block library file (changing labels,
component positions, or internal wiring) and then updating placed
instances via KiCad's "Update from Library" can cause **wire geometry
to shift unpredictably**, detaching connections. Until kDoctor has
spatial-aware net update tooling, design block fixes must remain
manual with guidance and validation only — no auto-fixers.

**Design-time habit**: Test block library changes in an isolated test
schematic first. Verify all wires stay connected after "Update from
Library" before updating production designs. Treat block library edits
as high-risk geometry operations.

**Empirical failure mode (Step-04 pathfinding, 2026-07-22)**:
- Edited `I2C-5v.kicad_block/I2C-5v.kicad_sch` to change global label
  `V_{I2C}` → `+5V`
- Used KiCad's "Update from Library" on a placed instance in
  `cpNode-IOX.kicad_sch`
- **Result**: wires physically moved from their original positions,
  breaking connectivity at the power connector
- **Root cause hypothesis**: label text width change (10 chars → 3
  chars) shifted label bounding box; KiCad's geometry reconciliation
  algorithm moved wire endpoints during update
- **Fix required**: manual rewiring in KiCad GUI

**Detection**:
- Design block drift detector (CHECKS.md #15) can identify when a
  placed instance differs from its library source
- **Cannot detect**: whether a proposed block library edit *will* cause
  wire movement when instances are updated — this requires geometric
  diffing + KiCad's internal reconciliation algorithm knowledge

**Classification** (problem shape):
- Design blocks embed **absolute geometry** (wire endpoints, label
  positions, component placements)
- Changing block library spatial properties creates a **geometry
  reconciliation problem** when updating instances
- KiCad's "Update from Library" algorithm is not exposed via CLI/API;
  we cannot predict or validate its behavior programmatically
- Wire detachment risk exists for any edit that changes:
  - Label text (affects text bounding box width)
  - Component positions
  - Wire routing
  - Junction locations

**Fix options**:
1. **Manual block library edit + manual instance update** (current safe
   path)
   - User action: edit block `.kicad_sch` in KiCad, save, open
     project schematic, use "Update from Library", manually verify
     wires, rewire if needed
   - Confidence: LOW for wire preservation; HIGH for final correctness
     after manual verification
   - Risk: wire detachment requires manual rewiring
2. **Avoid parameterization in design blocks** (design pattern change)
   - For voltage-parameterized blocks: create concrete variants
     (e.g. `I2C-3v3`, `I2C-5v`, `I2C-12v`) instead of trying to make
     one generic block work for all voltages
   - Confidence: HIGH — avoids the need to edit blocks post-placement
   - Rationale: design blocks use global labels (flat namespace),
     not hierarchical ports (parameterizable); they cannot support
     voltage parameterization cleanly
3. **Convert to hierarchical sheets** (for complex parameterized
   subcircuits)
   - Hierarchical sheets use ports (true boundaries) and can be
     parameterized via port connections
   - Confidence: MEDIUM — requires design pattern change, not a
     simple fix

**Validation**:
- After any block library edit + instance update:
  - Visual inspection: all wires connected
  - ERC: no new unconnected-pin violations
  - Netlist diff: nets unchanged (connectivity preserved)
  - F8 schematic-to-PCB update (if PCB exists): no spurious
    disconnections

**Automation status**: **Tier 3+** — design block auto-fixers are
**too fragile** until Spike 2 investigation provides:
1. KiCad API access to "Update from Library" with wire preservation
   guarantees, or
2. Spatial-aware net update primitives that can detect/prevent wire
   detachment, or
3. Geometric diff tooling that can predict which block edits are safe

Until then: kDoctor detector→reporter→**manual fix with
guidance**→validator only. No auto-fixers for design block library
edits or instance updates.

**Spike 2 investigation scope**:
- Can `kicad-cli` or Python scripting API expose geometry-preserving
  block update operations?
- Can we fork KiCad to expose wire-connectivity validation hooks?
- What does KiCad's "Update from Library" source code actually do?
- Can we build spatial diff tooling to flag dangerous block edits
  before attempting updates?

---

### Doctrine: Duplicate design-block groups can exist silently and get rewritten without notice

**The rule**: A design block placed more than once in a project can
end up with **duplicate group entries** for the same placed instance
-- byte-identical `uuid`, `lib_id`, and `members` list declared twice
in the schematic file. ERC/DRC give no indication anything is wrong.
The user-visible symptom is functional, not diagnostic: wires won't
reliably connect to pins inside the affected group, and "enter group"
to move labels/symbols/wires inside it doesn't work correctly.

**Design-time habit**: After any design-block workflow involving
repeated placement, deletion/re-placement, or library/symbol updates
across multiple sessions, treat wire-connection or enter-group
misbehavior on a design-block instance as a signal to inspect the raw
`.kicad_sch` for duplicate `(group ...)` entries sharing a
`uuid`/`lib_id`/`members` -- not just to retry the GUI operation.

**Empirical evidence (Step-05 pathfinding, 2026-07-24)**:
- Found two byte-identical `(group "IOX_Plugin_Footprint" ...)` blocks
  (same `uuid`, `lib_id`, 8-member list) in a schematic with exactly
  two real placed instances of that block -- one instance's group was
  duplicated, the other's was correct and singular.
- Discovered while unlinking (Ungrouping) a *different*, unrelated
  design block elsewhere in the same schematic: saving after that
  unrelated Ungroup caused KiCad to silently collapse the duplicate
  pair down to one, and change its `uuid` (last two hex digits
  incremented) -- no dialog, warning, or ERC/DRC message.
- Reported upstream: [GitLab #25026](https://gitlab.com/kicad/code/kicad/-/work_items/25026).

**Detection**:
- Parse the schematic's `(group ...)` blocks; flag any two (or more)
  sharing an identical `uuid` (or identical `lib_id` + `members` set).
- Not yet built as a poc/* detector.

**Classification**:
- Taxonomy: error (silent data duplication + unannounced
  identity/uuid churn, not a style or convention concern).
- Root cause unconfirmed -- KiCad's own group/design-block
  bookkeeping, not anything project-side. Likely tied to some sequence
  of repeated placement/deletion/re-placement or library updates
  across multiple sessions, but we couldn't isolate a minimal
  from-scratch repro.

**Fix options**:
1. **De-duplicate by hand in a text editor** (delete one of the two
   identical group blocks)
   - Confidence: HIGH, mechanical once identified, but requires the
     human to have found the duplicate first (see Detection)
2. **Let KiCad's own save path silently fix it**
   - Works empirically (observed twice), but happens with zero
     notification and a uuid change that other tooling may not expect
   - Not recommended as a deliberate strategy
3. **Wait for upstream fix** -- tracked at GitLab #25026

**Validation**:
- After de-duplication (either method): exactly one `(group ...)`
  entry per real placed instance; ERC/DRC unchanged; wire connection
  and enter-group behavior restored for the affected instance.

**Automation status**: **Anti-finding** for automated *unlinking* as a
general design-block fixer strategy. A narrow, cross-validated
sexp-based unlink tool (`poc/unlink_design_block.py`) was built and
matched KiCad's own GUI Ungroup output exactly on a clean case -- but
discovering this duplicate-bookkeeping bug, on a feature with no
independent confirmation of its full internal state model, was reason
enough to retire it as a research artifact rather than productionize
it. The one untested scenario (repeated instances) is exactly the
class of case most likely to be unstable.

---

### Doctrine: PCB Design Blocks are a dead end for this initial kDr effort, not just the schematic-side unlink fixer

**The rule**: KiCad 10's PCB-side Design Blocks feature is too
fragile/immature to be a supported feature for kDoctor's initial
pathfinding effort -- a deliberate scope decision, not an oversight or
something merely deprioritized.

**Rationale (Step-05 pathfinding, 2026-07-27)**: the same
repeated-instance/annotation-collision fragility evidence that
grounded the schematic-side design-block-unlink fixer's retirement as
an anti-finding (see the duplicate-bookkeeping doctrine above) applies
at least as strongly to PCB Design Blocks, which are newer and have had
far less real-world hardening than their schematic counterpart. A
"PCB Design Blocks usage advisory" detector was scoped in the original
Step-05 plan (CHECKS.md #-candidate) but deliberately never built for
exactly this reason.

**Automation status**: Dead end, not a discovery target for this
effort. Revisit only if/when KiCad's own PCB Design Blocks feature
matures -- see `docs/CHECKS.md`'s "PCB-domain checks explicitly pruned
or deferred" section for the full catalog entry.

---

## PCB

### Doctrine: Zone fills go stale after routing changes

**The rule**: A filled copper zone (e.g. a GND pour) only reflects the
board state at the moment it was last filled. Adding or moving
vias/tracks on other nets afterward, without re-filling, leaves the
zone's copper shape blind to them -- DRC then reports
`clearance`/`hole_clearance` violations against the zone at 0.0000mm
actual clearance, even though nothing is really touching once the
zone is refreshed.

**Design-time habit**: Re-fill all zones (`B` hotkey, or Edit -> Fill
All Zones) after any routing session that adds/moves copper near a
filled zone, before running DRC. Treat a large burst of
`clearance`/`hole_clearance` violations all naming the same zone as a
first-check-this signal, not 15+ individual problems.

**Empirical evidence (Step-05 pathfinding, 2026-07-25)**: 22 of 25
total DRC findings in one checkpoint (15 `clearance` + 7
`hole_clearance`) were all non-GND vias/tracks (`/A0`, `/A1`, `/A2`,
`+5V`) against the same `Ground` zone on `B.Cu`, all at exactly
0.0000mm actual clearance -- the signature of a stale fill, not 22
distinct routing mistakes.

**Detection**:
- Group DRC `clearance`/`hole_clearance` violations by which zone they
  name; a large cluster against one zone is the pattern.
- Not yet built as a poc/* detector -- straightforward to add as a
  grouping pass over `kicad-cli pcb drc` JSON output.

**Classification**:
- Taxonomy: error (DRC-flagged), but the *fix* is a single mechanical
  action, not per-violation judgment.

**Fix options**:
1. **Fill All Zones** (`B` hotkey / Edit menu)
   - Confidence: HIGH, this is the expected fix
2. **Investigate individually** if the cluster doesn't fully clear
   after a refill
   - Signals a real clearance problem, not staleness

**Validation**: re-run DRC after refill; the clustered violations
against that zone should be gone (any that remain are real).

**Automation status**: Tier 2 -- detector is straightforward
(grouping); fixer is a known GUI action (KiCad's zone-fill routine
isn't exposed via `kicad-cli`/API today, so not scriptable).

---

### Doctrine: Footprint courtyards can encode real mechanical keepouts, not just placement hints

**The rule**: A footprint's courtyard isn't always just "this
component's own body, don't overlap it" -- it can deliberately encode
a *mechanical* keepout for hardware that exists outside the PCB
itself (an enclosure, a mounting frame, a clip). `courtyards_overlap`
against such a shape is a real mechanical constraint, not a false
positive to silence reflexively.

**Empirical evidence (Step-05 pathfinding, 2026-07-25)**: `Board1`'s
two large `B.CrtYd` polygons along the top and bottom edges (found two
checkpoints earlier as a library-vs-instance divergence) mark
clearance for a Tyco mounting frame's clip-on features along those
edges -- not leftover data. Once `J6` (a straight-through barrel jack)
was placed near one, DRC correctly reported `courtyards_overlap`.

**Classification**:
- Taxonomy: best-practice/design-intent judgment call, not a pure
  error -- resolving it requires knowing the mechanical context
  (mounting frame clearance), which DRC has no way to know.
- The reference design (`cpNode-expander-23017`) carries this exact
  violation class as one of its only two DRC findings, excluded
  without comment -- a strong signal this is a recurring, expected
  pattern for this board family already accepted in practice.

**Fix options**:
1. **Right-angle barrel jack instead of straight-through** -- moves
   the connector body away from the mounting-clip zone
   - Confidence: LOW in practice -- field-tested and *rejected*:
     vertical clearance in the product enclosure didn't accommodate
     it. Customers instead notch the plastic Tyco rail to clear the
     straight-through connector. Still a valid candidate fix to
     record, not a recommended one.
2. **DRC exception with rationale in the description** -- matches the
   existing exclusion-hygiene doctrine (comment required, physical
   design intent only), generalized from schematic ERC to PCB DRC
   - Confidence: HIGH -- matches both the reference design's own
     precedent and the field history above

**Validation**: exclusion (if used) carries a specific, non-empty
comment describing the mounting-frame clearance rationale; DRC report
shows it as excluded, not silently absent.

**Automation status**: Tier 3 -- detection is deterministic (DRC
already flags it), but choosing among fix options requires
mechanical/field-usage knowledge no detector has access to. Best
kDoctor can do today: surface the reference design's precedent as
context when reporting this violation class.

**Follow-up (Step-05 pathfinding, 2026-07-25)**: `pth_inside_courtyard`
(x2) fired alongside `courtyards_overlap` for the same `Board1`/`J6`
situation -- same root cause (J6's plated through-hole pins sitting
inside the Tyco-mount keepout zone), caught by a second DRC rule at
the pad level rather than the footprint-body level. Excluded the same
way, with the same rationale; not a separate finding to re-litigate.

---

### Doctrine: Silkscreen shouldn't overhang the board edge -- use a non-silk layer for intentional overhang

**The rule**: `silk_edge_clearance` (silkscreen clipped by the board
edge) usually means exactly what it says -- but when the overhang is
*intentional* (e.g. a connector body drawn wider than the board to
show real-world overhang for panel-mount clearance), the right fix is
moving that graphic to a non-silkscreen layer (e.g. `F.Fab`), not
deleting it or just excluding the warning. Silkscreen ink can't print
past a physical board edge; a documentation/fab layer can carry the
same visual information without that constraint.

**Empirical evidence (Step-05 pathfinding, 2026-07-25)**: `J6`'s
silkscreen clips against `Board1`'s edge (unchanged across two
checkpoints). RJ 6-/8-pin connector footprints commonly draw their
edge-overhanging body outline on a non-silk layer for exactly this
reason -- established convention worth matching here.

**Fix options**:
1. **Move the overhanging graphic to a non-silk layer** (e.g.
   `F.Fab`), matching RJ-connector convention
   - Confidence: HIGH -- preserves the design intent (visible
     overhang, panel-mount clearance) while removing the
     manufacturing-artifact concern
   - Requires a footprint library edit
2. **DRC exception with rationale**
   - Confidence: MEDIUM -- faster, but discards the
     visual-communication benefit of option 1

**Validation**: DRC `silk_edge_clearance` clears; visual inspection
confirms the overhang is still represented (just not on silkscreen).

**Automation status**: Tier 2 -- detection deterministic
(DRC-flagged); fixer is a guided footprint-library edit (layer
reassignment on a graphic item), lower risk than design-block library
edits since no group/geometry-reconciliation concern applies.

---

### Doctrine: PCB footprint-vs-library drift is a live geometry diff, not the same as schematic symbol lineage

**The rule**: Every footprint placed in a `.kicad_pcb` is a fully
expanded standalone copy of its footprint-library master. Unlike
schematic symbols, there is no shared `lib_symbols` cache that
distinguishes "still linked to library" from "locally overridden".
PCB-side footprint drift detection must therefore compare the placed
copy's effective geometry against the current `.pretty` library master,
not infer provenance.

**Empirical evidence (Step-05 pathfinding, 2026-07-25)**:
- `Board1`'s previously hand-found `lib_footprint_mismatch` became a
  mechanical finding once `poc/check_footprint_library_drift.py` was
  prototyped: the placed `SPCoast:Board_068x110` carries
  `exclude_from_bom`/`exclude_from_pos_files` attrs that are absent
  from the library master.
- Naive pad comparison produced a false positive on every rotated
  footprint: KiCad composes the footprint placement rotation into each
  pad's own `(at x y angle)` field while leaving pad `x/y` in the
  footprint-local frame. The detector must subtract the parent
  footprint rotation from pad angles before comparing to library
  masters.
- `dimension`/`gr_text` objects inside a footprint block store
  board-absolute coordinates, unlike pads and `fp_*` graphics. They
  must be excluded from local-geometry comparison or every non-origin
  board-outline footprint looks falsely drifted.
- A new real library inconsistency surfaced:
  `SPCoast:SILK_Label-Power_CP` has `(fill none)` on an `fp_circle` in
  the library master, while the placed copy has `(fill no)`. That is a
  fill-keyword mismatch, not a placement artifact.

**Detection**:
- Prototype exists: `poc/check_footprint_library_drift.py`
- Compares pads, footprint-local drawing primitives, and attrs against
  native KiCad `.pretty` masters.
- Does not yet support Eagle `.lbr` footprint libraries; unsupported
  formats are reported explicitly rather than silently misread as
  missing.

**Classification**:
- `exclude_from_bom`/`exclude_from_pos_files`/`dnp` differences on a
  footprint that has no real placeable/orderable component (board
  outlines, silkscreen-only graphics, solder jumpers -- anything that
  is not something a pick-and-place machine or a purchasing order
  touches) are **Benign by default**, not drift needing a decision.
  These attributes being set on such footprints is the *expected*
  state, not an anomaly.
- The same attribute differences on a real, populated component are a
  different matter -- worth surfacing distinctly (see the
  Fabrication/Supply-chain-notes report shape in the Reporting
  section), since a real part silently marked DNP/excluded is a much
  more meaningful signal than a board-outline footprint being excluded
  from BOM.
- Geometry drift (pads, graphics) is the higher-risk category and
  should be described by primitive type/count and, eventually,
  specific differing shapes.
- Library syntax normalization mismatches (`fill none` vs `fill no`)
  are Informational, not actionable by the user -- see the corrected
  note below.

**Corrected (Step-05 pathfinding, 2026-07-27)**: an earlier pass
treated all 4 attribute/graphics differences on this project as
equal-weight findings needing an Options/Specifics writeup. Re-checked
against `kicad-cli pcb drc`'s own `lib_footprint_mismatch` rule (real,
configured, and it *did* fire earlier in this project's history for a
genuine geometry mismatch -- see the empirical evidence above): it does
not fire for any of these 4 differences. That's not just a scope
footnote -- it's actual signal from KiCad's own DRC engine that these
specific differences aren't considered problems. Reclassified: the 3
attribute-only differences (board outline, silkscreen label, solder
jumper) are Benign; the 1 fill-keyword difference is Informational.
Zero of the 4 are Severe.

**Validation**:
- Re-run `poc/check_footprint_library_drift.py`; the specific drift
  finding should clear.
- Re-run DRC if any copper, courtyard, or edge-cut geometry changed.

**Automation status**: Tier 2 detector prototype. It is read-only and
library-format-limited today; fixer decisions require intent
classification (stale instance vs library master missing desired attrs
vs serialization cleanup).

**Corrected (Step-05 pathfinding, 2026-07-27)**: an earlier report
claimed placed-footprint drift gets "zero warning from DRC" -- checked
and that's too strong. `lib_footprint_mismatch` is a real, configured
DRC rule (confirmed in this project's own `.kicad_pro`,
`"lib_footprint_mismatch": "warning"`) that did fire earlier in this
project's history for `Board1` (see the empirical evidence above).
Running `kicad-cli pcb drc` against the *current* 4 findings, though,
it fires for none of them -- its scope appears to be pad/graphics/3D-
model geometry, not attribute-level settings like `exclude_from_bom`/
`exclude_from_pos_files` (3 of the 4 findings), and it treats the
fourth (`(fill none)` vs `(fill no)`) as equivalent internally. Always
run the actual tool and check before asserting what it does or doesn't
catch -- see the new Reporting section's "verify before asserting"
doctrine below.

Also corrected: `exclude_from_bom`/`exclude_from_pos_files` are
supply-chain/procurement decisions, not electro-mechanical ones --
kDoctor's own domain boundary (jBOM exists specifically to own that
space) means this checker should surface the disagreement, not decide
which side is "stale." And "promote the instance's setting into the
library" only makes sense for a locally-maintained library (e.g. this
project's own `SPCoast` library) -- never suggest editing a
third-party/vendor library to match one project's local choice.

**Housekeeping applied (Step-05 pathfinding, 2026-07-27)**: the SPCoast
library's `Board_*` (all sizes), `SILK_*`, and `Tag-Connect_*_NL`
("no legs" pogo-pin programming footprints -- pads only, no real
connector component ever populated) footprint masters were updated to
carry `(attr exclude_from_pos_files exclude_from_bom)`, matching what
every placed instance of these already needed. Verified:
`Board_068x110` and `SILK_BoardID` drift findings cleared entirely
after the library edit. This is the preferred fix over teaching the
checker to guess "is this a real component" -- fixing the shared
library once removes the drift at its source for every project that
places these footprints, rather than suppressing a symptom per-project.

**New wrinkle this surfaces**: updating a library after a footprint is
already placed does not retroactively update that placed instance --
footprints are copied from the library at placement time, so
`SPCoast:SILK_Label-Power_CP` (already placed before its library master
was updated) now shows the *mirror-image* finding: library has the
attrs, placed instance doesn't. The fix is KiCad's own **Update
Footprints from Library** (Tools menu, or right-click a footprint >
Update Footprint), with the **"Update/reset fabrication attributes"**
checkbox enabled specifically (verified against KiCad's own dialog
source -- separate checkboxes exist for text layers/sizes/positions/
content, fabrication attributes, clearance overrides, and 3D models, so
only the fabrication-attributes one is needed here). This is the
designed tool for exactly this situation, not a workaround needing
explanation.

**Fill-keyword synonym -- root cause verified, not asserted**: an
earlier version of this entry speculated the `(fill none)` vs
`(fill no)` difference was "likely from an older KiCad version or an
Eagle-import path" -- called out directly for not being evidence-based.
Actually checked, rather than guessed:
- Imported a real Eagle board (`MRCS-ATSN.brd`) via `kicad-cli pcb
  import --format eagle` on current KiCad (10.0.1): 18 fills written,
  all `(fill no)`, zero `(fill none)`. Eagle import is not the source.
- Checked every `(fill none)` occurrence findable across SPCoast's
  library and five other Eagle-import-descended project footprint
  libraries (`Brakeman-BLUE`, `Core-ESP32-Devkit`, `cpOD`,
  `LEDStripDriver`, `Signal-ColorLight-Dwarf`): **100% of them** carry
  `(generator_version "8.0")`, with zero exceptions. Zero occurrences
  exist anywhere in KiCad's own current bundled footprint libraries.
- Conclusion: `(fill none)` is what KiCad 8.0's footprint save path
  wrote for "no fill"; later versions write `(fill no)`. It's a
  version-based serialization change, not an Eagle-import artifact --
  any footprint untouched since a KiCad 8.0 save carries it, regardless
  of whether the underlying design started in Eagle or was authored
  natively in KiCad.

Neither the user nor kDoctor can meaningfully "fix" this per-project --
normalizing one library file doesn't prevent the same version-era
artifact from appearing in the next untouched-since-8.0 footprint.
`check_footprint_library_drift.py`'s `_normalize_fill_synonyms()` now
treats `none`/`no` as equivalent before comparing, so this class of
difference is no longer flagged at all.

**Not a current KiCad bug -- no upstream report needed**: since current
KiCad (10.0.1) already only ever writes `(fill no)` (confirmed above --
zero `(fill none)` in KiCad's own bundled libraries or in a live Eagle
import), the inconsistency was already resolved somewhere between
version 8.0 and 10.0. There's nothing left to report; a bug report
would describe behavior that no longer exists in the current release.
The checker-side normalization above is the complete, correct fix --
no further action needed on this specific finding.

---

### Doctrine: An embedded worksheet is a frozen snapshot, not a live link -- it can drift silently and invisibly

**The rule**: When `page_layout_descr_file` is a `kicad-embed://<name>`
URI, KiCad has copied the referenced `.kicad_wks` bytes directly into
the `.kicad_sch` at embed time. Editing the canonical template file
afterward does not update the embedded copy, and nothing in ERC/DRC
checks worksheet content -- so the drift is both silent and invisible
to every existing quality gate.

**Empirical evidence (Step-05 pathfinding, 2026-07-25)**: both
`cpNode-IOX` and `cpNode-IOX-broken` embed the same stale
`SPCoast.kicad_wks` snapshot (`generator_version "9.0"`, five `tbtext`
position values that have since moved in the canonical template, and
critically a completely *missing* `${COMMENT9}` `tbtext` block). The
rendered title block on this project cannot show the Comment9 status
field at all, no matter what `check_metadata_conventions.py` finds
about its value -- a metadata-correctness finding and a
worksheet-rendering finding are two different failure modes that look
identical from inside the schematic's own text fields.

**Reverse-engineered embedding format** (no KiCad documentation found
describing it): `(data |...|)` is standard base64 (whitespace-wrapped
for sexp-file readability) of a Zstandard-compressed stream (confirmed
by the `28 B5 2F FD` Zstd magic number after decoding). The recorded
`(checksum "...")` field's algorithm was not identified -- it matches
neither MD5/SHA1/SHA256 of the compressed or decompressed bytes.

**Detection**:
- Prototype exists: `poc/check_embedded_wks_drift.py` /
  `poc/services/embedded_wks_service.py`
- Decodes the embedded blob and diffs it byte-for-byte against the
  canonical source (inferred from the SPCoast/MRCS company convention,
  or explicit `--canonical`), rather than trusting the unidentified
  checksum field.
- Requires the external `zstd` CLI (no zstandard Python dependency
  added), matching this project's existing pattern of shelling out to
  `kicad-cli`.

**Fix options**:
1. **Re-embed the worksheet from the current canonical file** (KiCad
   GUI: re-select/re-apply the page layout file so it re-snapshots)
   - Confidence: HIGH -- this is exactly what embedding is for
   - Validation: re-run the checker; state should become
     `matches_canonical`
2. **Switch back to a live file reference** instead of embedding, if
   the project doesn't need to travel without the canonical file
   present
   - Confidence: MEDIUM -- trades portability for staying live

**Validation**: `poc/check_embedded_wks_drift.py` reports
`matches_canonical`; visually confirm the rendered title block now
shows all expected fields (e.g. Comment9/status).

**Automation status**: Tier 2 detector prototype (read-only, one
embedded file + one canonical path per run). Fixer is a known KiCad
GUI action (re-embedding), not yet scriptable via `kicad-cli`.

**Related, additive finding (Step-05 closeout, 2026-07-28)**: whether
the canonical `.kicad_wks` source itself is under version control is a
different question from drift, and was originally left as an open
"unversioned external file dependency" item in this step's own plan
(`docs/plans/step05-pcb-development.md` Section 3.1) -- confirmed
out of scope to *fix* (moving external KiCad libraries/templates into
git is not this pathfinding effort's job), but a real, previously
unbuilt detection gap. Built as an additive, independent signal on
`EmbeddedWksRecord` (`canonical_under_version_control`) rather than a
new drift state, since a file can simultaneously match/drift *and* be
unversioned. Confirmed empirically against the real canonical source:
`~/Dropbox/KiCad/SPCoast.kicad_wks` (the file both `cpNode-IOX`'s and
`cpNode-IOX-broken`'s `page_layout_descr_file` resolve to, via a symlink
at `SPCoast_KiCad_Library/resources/SPCoast.kicad_wks`) has no `.git`
anywhere in its parent chain -- `canonical_under_version_control=False`
for both fixtures, correctly, since they share the same canonical file.
See `CHECKS.md` #23.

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

**Automation status**: Design-only / data-gathering pass, no detector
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

**The rule**: Both genuine hardware finds of the founding session came
from warnings most people skip.

**Automation status**: Educational content; detectors covered in other
sections

---

### Doctrine: GUI-for-geometry, script-for-cosmetic

**The rule**: Any edit that can move or detach copper/wires goes
through the GUI with diff verification. File-level edits reserved for
provably-safe changes (reference renames, exclusion comments,
metadata).

**Automation status**: Design principle for fixer safety classification

---

### Doctrine: Never edit project files while KiCad has them open

**The rule**: Lock-file detection (CHECKS.md #12).

**Automation status**: Tier 1 precondition check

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

**Automation status**: Design-only, not yet built. A `poc/*.py` helper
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

**The rule**: A report leads with a severity-bucketed summary, not a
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

**Automation status**: Design pattern for any reporter that ingests a
list of findings and presents them to a human; not yet a shared
template/renderer in `poc/*.py` -- each checker's CLI currently prints
its own ad hoc format, and none of them currently classify findings by
this severity model (they emit raw MATCHES/DRIFTED-style states).

---

### Doctrine: Report what's true, not what you presume should be true

**The rule**: A cross-field/cross-document comparison finding (e.g.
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

**Automation status**: Design correction for report-writing; the
underlying checker (`check_metadata_conventions.py`) still treats all
five field-agreement checks as equal-severity findings -- narrowing
`Comment9`'s severity/framing specifically is flagged but not yet
implemented (see the existing "future spike" open question in the
Metadata section above, which this doctrine sharpens).

---

### Doctrine: Don't invent downstream consequences you haven't verified

**The rule**: Describing *why a finding might matter* must stick to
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

**Automation status**: Editorial discipline, not automatable --
applies to every future hand-written or LLM-generated report section.

---

### Doctrine: Verify tool behavior empirically before asserting it in a report

**The rule**: Claims about what a KiCad tool does or doesn't detect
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

**Automation status**: Editorial discipline; also a good candidate for
a standing pre-publish check on any generated report ("does this report
assert any tool behavior that wasn't captured in a command run this
session?").

---

### Doctrine: Stay inside kDoctor's own domain boundary when framing options

**The rule**: kDoctor's job is electro-mechanical correctness and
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

**Automation status**: Design boundary, not yet enforced by any
checker; worth keeping in mind as new PCB-side checks are built.

---

### Doctrine: Cut self-referential process narration from reports

**The rule**: A report should state facts and, where a decision is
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

**Automation status**: Editorial discipline, not automatable.

---

### Doctrine: "Accept and exclude" is always a legitimate option, never a last resort

**The rule**: Every findings report's Options list should include an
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

**Automation status**: Editorial discipline; already partially enforced
mechanically by exclusion-hygiene checking (an exclusion without a
comment is flagged), which is the right place to enforce it, not by
discouraging exclusion as a choice in the first place.

---

### Doctrine: Give concrete, step-by-step remediation instructions, not vague GUI hand-waving

**The rule**: When a fix option requires a GUI action, spell out the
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

**Automation status**: Editorial discipline; a good target for a
shared per-platform "how to do X in KiCad" snippet library once enough
of these accumulate to be worth deduplicating.

---
