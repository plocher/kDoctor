# Check inventory

Status legend: **proven** = executed successfully in the founding
session; **planned** = derived from session findings, not yet built.

## Proven

### 1. ERC run + grouping
`kicad-cli sch erc --format json --severity-all <sch>` → group by
`(type, severity, excluded)`; list items with positions. Distinguish
active vs excluded vs orphaned-excluded (see CONTEXT: orphan echo).

### 2. DRC run + grouping + parity
`kicad-cli pcb drc --format json --severity-all --schematic-parity
<pcb>` → three sections: `violations`, `unconnected_items`,
`schematic_parity`. Parity is where footprint/field/net drift shows up
after schematic edits.

### 3. Netlist snapshot + two-section diff
`kicad-cli sch export netlist --format kicadsexpr` → diff the
`(nets …)` section for connectivity AND the `(components …)` section
for value/footprint/field regressions. The components diff caught two
silent BOM regressions the nets diff could not see.

### 4. Duplicate reference detection
Grep `(property "Reference" "…")` occurrences, `sort | uniq -d`;
cross-check the `(instances … (reference …))` blocks. Cheap corroborer:
netlist export's "annotation errors" stdout warning.

### 5. Orphan sheet-file detection
Referenced set: `Sheetfile` properties walked from the root sheet.
Disk set: `*.kicad_sch` in the project dir. Candidates = disk − referenced.
Before declaring dead: grep the whole projects tree for the filename;
bare-filename refs resolve against the *referencing* project's folder,
so a same-named file elsewhere does not protect the local orphan.

### 6. Exclusion hygiene
Every entry in `.kicad_pro` `erc_exclusions`/`drc_exclusions` must
carry a non-empty comment (2nd array element). Flag stale exclusions
(present in the file but matching no live violation).

### 7. Power-reference renumbering (safe auto-fix)
Per-prefix series (`#PWR`, `#3V`, `#FLG`, …), sorted by symbol
position X-then-Y, renamed to KiCad-native `#PWR0<n>` style.
Single-pass mapped regex replacement over exact quoted tokens so
overlapping old/new names cannot cascade; skips digit-less cache
templates. Updates both the property line and the instances line.
Verification: diff shows exactly 2 lines/symbol; zero duplicates;
ERC unchanged; netlist byte-identical. See `poc/renumber_power_refs.py`.

### 8. Pad-without-pin parity (EP / NC audit)
Compare footprint pad numbers against symbol pin numbers per
component. Classes: exposed pads (should be stacked same-net pins in
the symbol — real electrical/thermal risk) vs genuine NC pins (benign;
symbol should carry an `unconnected`-type pin to silence F8 warnings).
Signal source today: F8 update report warnings; direct detection:
netlist `libparts` pins vs board pad lists.

## Planned

### 9. Off-grid artifact detection
Wire segments shorter than a threshold (the 0.0127 mm sliver class);
wire endpoints / pin positions not on the 50 mil grid. Primary victim
population: Eagle imports.

### 10. Library dependency audit
Collect `lib_id` prefixes from the schematic; verify each against the
configured sym-lib-table(s). Detects the cache-only "works until it
doesn't" state (Group 1 of the founding session).

### 11. sch↔pcb title-block drift
Already prototyped in kproj `docs/phase1/audit-rerun/audit.py`
(rev/date/title disagreement, placeholder detection, convention
checks). Merge candidate — same engine, different domain.

### 12. Preconditions
Refuse (or warn) when the project is open in KiCad: lock-file
detection exists in jBOM (`ProjectContext.is_locked`). File edits with
the GUI open risk silent overwrite.

### 13. Symbol-swap safety pre-check
Before a Change Symbol operation: compare pin count/positions between
the embedded cache copy and the replacement library symbol. Identical
geometry → zero wire risk; differing geometry → warn that wires will
detach (the GND-swap lesson).
