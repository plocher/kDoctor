# kdoctor — KiCad project health checker

Structural and electrical health auditing for KiCad 9/10 projects:
run ERC/DRC headlessly, group and explain findings, detect latent
defects no built-in check covers (orphan sheets, duplicate references,
pad/pin parity, off-grid artifacts, exclusion hygiene), verify that
edits changed only what they were supposed to change, and apply
provably-safe fixes.

Born from a real cleanup session (2026-07-02/03) that took
`cpNode-Xiao-68x90` from 16 ERC violations and undocumented DRC
exclusions to fully clean — and surfaced a half-mil Eagle-import wire
break, a floating FET thermal pad, and silent BOM-field regressions
along the way. See [`docs/CONTEXT.md`](docs/CONTEXT.md) for the full
case study.

## Status

**Phase 0 — scope capture.** This repo is the baseline: context,
check inventory, fix doctrine, and architecture recommendation.
No implementation yet. Next steps follow the house methodology:

- Phase 1 — analysis (jBOM service reuse map for doctor checks)
- Phase 2 — grilling / glossary lock
- Phase 3 — PRD + architecture proposal
- Phase 4+ — adversarial review, issue breakdown, TDD implementation

## Ecosystem placement

kdoctor is the third audit domain in a small tool family:

- **jBOM** (`~/Dropbox/KiCad/jBOM`, MIT, PyPI) — BOM/inventory/fab;
  owns library-quality KiCad file readers, project resolution, and the
  `audit` → findings → `annotate --repairs` pattern
- **kproj** (`~/Dropbox/KiCad/kproj`, MIT) — Jekyll publisher; already
  plans to surface audit + DRC/ERC on version pages, never blocking
- **kdoctor** (this) — structural/electrical health

Recommended implementation home is **inside jBOM as BOM-free
services** plus a `jbom doctor` CLI subcommand, with an agent skill as
the judgment layer, and an eventual `kicad-core` extraction once three
consumers prove the API shape. Rationale and constraints in
[`docs/ARCHITECTURE.md`](docs/ARCHITECTURE.md).

## Documents

- [`docs/CONTEXT.md`](docs/CONTEXT.md) — founding case study, discovered
  workflow, KiCad 10 file-format and CLI facts learned the hard way
- [`docs/CHECKS.md`](docs/CHECKS.md) — check inventory: session-proven
  and planned, with detection methods
- [`docs/DOCTRINE.md`](docs/DOCTRINE.md) — the fix doctrine: what
  correct schematics do, and what should have been done at design time
- [`docs/ARCHITECTURE.md`](docs/ARCHITECTURE.md) — where the code
  lives, skill design, model economics, KiCad 11 API strategy
- [`poc/`](poc/) — session-proven prototype scripts (reference
  material for Phase 6, not production code)

## License

MIT — see [`LICENSE`](LICENSE).
