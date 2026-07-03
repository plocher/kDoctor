# Context: the founding case study

Source session: interactive ERC/DRC cleanup of
`~/Dropbox/KiCad/projects/MRCS/cpNode-Xiao-68x90` (KiCad 10.0.1,
macOS), 2026-07-02/03. Everything in this repo generalizes from that
session.

## Starting state

- **16 ERC violations** in 4 groups:
  1. `lib_symbol_issues` ×6 — symbols referencing a
     `cpNode-ProMini-eagle-import` library absent from sym-lib-table
     (schematic worked only via embedded `lib_symbols` cache)
  2. `lib_symbol_mismatch` ×6 — embedded copies drifted from the
     `SPCoast` library versions
  3. `power_pin_not_driven` ×3 — **hidden behind exclusions** instead
     of fixed
  4. `pin_to_pin` ×1 — barrel-jack pins Output↔PowerOutput conflict,
     also excluded
- **5 DRC exclusions**, 3 with no explanatory comment
- Board/schematic parity drift (8 issues once measured)

## Root causes (all Eagle-import heritage or missing conventions)

- Eagle pin directions (`sup`/`out`) translated literally into KiCad
  driving pin types on connector symbols — `SPCoast:Conn_DC-POWER` had
  pin1=power_out, pin2=output, pin3=power_out. The bogus power_out on
  the GND sleeve *masked* the missing GND PWR_FLAG for years.
- No PWR_FLAGs at power entry points (+3V3 entering via passive Xiao
  socket pin; +VDC downstream of an all-passive P-FET).
- Eagle half-mil off-grid offsets: a **0.0127 mm wire sliver** left a
  net visually connected but electrically open after a symbol swap.

## Latent defects surfaced (none visible in the original ERC/DRC)

- TX0 cathode → GND break (the 0.5 mil sliver)
- Duplicate `#PWR1` reference (two numbering eras coexisting:
  `#PWR01`-style and `#PWR1`-style, plus Eagle-era `#GND`/`#3V`)
- Change Symbol dialog with reset-fields enabled silently wiped C4's
  value (`0.01uF`→`uF`) and footprint — caught only by netlist
  components-section diff
- Update Symbols overwrote TERM-TX1/RX1 instance footprints with
  library defaults
- **Q1 (AO4443 P-FET) exposed pad 9 had no net** — symbol lacked
  pin 9, so the thermal/drain slug was floating; fixed with a stacked
  drain pin in the symbol + copper. The one fix with real hardware
  consequence, found by reading F8 update warnings.
- D1 (BAT54) pad 2: genuine NC — distinguishing benign from real
  pad/pin mismatches requires component knowledge.
- Orphan `LevelShifters.kicad_sch` in the project folder: referenced
  by nothing (another project has its own copy; sheet references are
  bare filenames resolved against the *referencing* project's folder).

## End state

ERC 0. DRC 0 active, 5 exclusions all documenting physical intent
(socketed modules, edge-connector overhang) with comments. Parity 0.
Power refs unified (`#PWR01..019`, `#3V01..04` by X-then-Y position).
Eagle-import library fully retired; one symbol promoted into the
maintained SPCoast library.

## The verified workflow (the product's core loop)

1. **Baseline**: snapshot `.kicad_sch`, `.kicad_pro`, `.kicad_pcb`,
   and an exported netlist before any change.
2. **Edit**: user drives KiCad GUI for anything geometry-touching
   (symbol swaps, wires, placement); agent/script edits files directly
   only for provably-cosmetic changes (reference renumbering,
   exclusion comments) with the project **closed** in KiCad.
3. **Diff**: unified diff of the file(s) vs baseline; every changed
   line must be explainable.
4. **Verify**: re-run ERC (and DRC when board changes); export netlist
   and diff **both** the `(nets …)` section (connectivity) and the
   `(components …)` section (value/footprint/field regressions).
   Nets-only diffing misses BOM damage — proven twice.
5. **Advance** the baseline only after verification passes.

## KiCad 10 mechanics worth remembering (hard-won)

- `kicad-cli sch erc` / `pcb drc` with `--format json --severity-all`
  include excluded violations; **orphaned exclusions are echoed back**
  with refreshed item data (a passive/passive "conflict" gave it away).
  Exclusions live in `.kicad_pro` (`erc_exclusions`,
  `drc_exclusions`), keyed `type|x|y|uuid1|uuid2|paths`, with a
  trailing comment field.
- `power_pin_not_driven` markers anchor to one pin of a wire
  *subgraph*, not necessarily the offending power-input pin — an
  "Input" pin shown in a power error confused diagnosis twice
  (Q8 gate, U2 RE/).
- Power symbols carry hidden power-input pins; every rail demands a
  driver (power_out pin or PWR_FLAG). Passive pins never drive rails.
- A power symbol's reference (`#…`) appears in **two places** per
  instance: `(property "Reference" …)` and the `(instances … (reference
  …))` block. Both must change together. `#`-refs never reach netlist
  or PCB — renumbering is provably cosmetic (netlist byte-identical).
- KiCad annotate style for power refs is `#PWR0<n>` (literal `0` then
  the number: 10 → `#PWR010`); default ordering is X-position sort.
- KiCad 10 `.kicad_pcb` pad nets serialize as `(net "NAME")` —
  **name only, no net number** (v9 and earlier had numbers). Parsers
  written against the old format silently report every pad unnetted.
- Netlist export prints `Warning: schematic has annotation errors` to
  stdout — a cheap duplicate-reference detector.
- `Sheetfile` references are bare filenames resolved relative to the
  referencing project's directory — orphan detection must check
  cross-project referrers before declaring a file dead.
- Auto-generated unconnected-net names derive from pin names
  (`unconnected-(J1-Pin_4-Pad4)` vs `unconnected-(J1-Pad4)`), so
  library pin renames ripple into board parity as `net_conflict`s —
  cosmetic, cured by Update PCB from Schematic (F8).
- F8 update reports are a first-class defect source: both "No net
  found for component X pad N (no pin N in symbol)" warnings were real
  findings.
