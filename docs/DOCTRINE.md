# Fix doctrine

The judgment layer: given a finding, what is the *correct* remedy, and
what should have been done at design time.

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
   - User action: place symbol on schematic at entry point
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
- No new pin conflicts introduced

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
