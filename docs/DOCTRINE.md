# Fix doctrine

The judgment layer: given a finding, what is the *correct* remedy, and
what should have been done at design time. This is the content the
agent skill carries; the checks in CHECKS.md only detect.

## Power modeling

- **Every rail needs exactly one driver**: a `power_out` pin (e.g. a
  regulator VO — the +5V net passed ERC "for free" this way) or a
  `PWR_FLAG`. Passive pins never drive.
- **PWR_FLAG marks power entry**, not a hack: place one wherever power
  arrives through connectors, fuses, diodes, FETs, or module socket
  pins — all of which break the driver chain by construction.
  Design-time habit: drop the PWR_FLAG the moment you draw the entry.
- **Exclusions are the wrong tool for power errors.** They silence the
  checker; if the real source is later removed, ERC stays quiet.
  PWR_FLAG documents intent on the schematic itself.

## Pin electrical types

- **Connector pins are Passive.** A connector doesn't drive; whatever
  is plugged into it does. Eagle `sup`/`out` directions must be
  normalized to Passive during/after import.
- A deliberate exception: a true source's output pin (barrel-jack
  center pin as `power_out`) is acceptable and self-documenting —
  but never two driving types tied together.
- **Fix pin types in the library, not the instance.** Pin *type*
  changes don't move pins, so Update Symbol afterwards carries zero
  connectivity risk. Expect sibling projects using the symbol to show
  `lib_symbol_mismatch` until they update too — that's the cost of
  fixing at the source, where it belongs.

## Symbols vs footprint pads

- **Every copper pad needs a symbol pin.** Exposed pads: add a pin
  numbered like the pad (e.g. `9`), named for its net function (`D`),
  type Passive, **stacked** on an existing same-net pin so no
  schematic rewiring is needed. True NC pins: add an
  `Unconnected`-type pin (may be hidden) so the pad↔pin association
  exists and ERC polices accidental wiring.

## Library operations

- **Change Symbol**: leave every update/reset-fields checkbox
  unchecked; verify value + footprint survive (netlist components
  diff). Prefer "change symbols matching library identifier" for bulk
  remaps.
- **Update Symbol** (from library): preserves instance fields by
  default but *library default fields can still overwrite* — verify.
- **Promoting a cached symbol** into a maintained library: open the
  embedded copy (`Ctrl+E` from the schematic), File → Save As into the
  target library. Identical geometry = zero risk remap afterwards.
- **After any Eagle import**: remap symbols to maintained libraries
  promptly and run Align-Items-to-Grid — half-mil offsets surface
  years later as phantom opens.

## Exclusions

- Legitimate only for **physical design intent** DRC cannot know:
  socketed modules stacking courtyards, edge connectors overhanging a
  board-outline footprint. **Always with a comment** (the `.kicad_pro`
  exclusion entries carry a comment field — use it).

## Annotation

- One numbering style per project. KiCad-native power style is
  `#PWR0<n>`. `#`-prefixed refs are invisible to netlist/PCB/BOM, so
  unification is safe — but duplicates still break annotation and
  netlist export.

## Process

- Read Update-PCB-from-Schematic (F8) reports; run DRC with
  `--schematic-parity` after schematic changes. Both genuine hardware
  finds of the founding session came from warnings most people skip.
- GUI-for-geometry, script-for-cosmetic: any edit that can move or
  detach copper/wires goes through the GUI with diff verification;
  file-level edits are reserved for changes whose safety is provable
  (reference renames, exclusion comments, metadata).
- Never edit project files while KiCad has them open.
