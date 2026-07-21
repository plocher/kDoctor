# Step-04 Handoff (Design Blocks → Repeat & Extend)
This is the **entry document** for Step-04 -- terse by design. Full rationale lives in the **exit document**: [`docs/plans/step03-design-block-checks.md`](plans/step03-design-block-checks.md). Don't restate its methodology here; link to it.

## Current checkpoint
All three repos are committed, git-status-clean, and tagged
`step-03-design-block-checkpoint`:
- **kDoctor**: design-block check family added (referenced-block registration hygiene, broken reference, instance drift) -- see `docs/CHECKS.md` #14-15/#18, `docs/DOCTRINE.md` "Design blocks"/"Metadata and worksheet conventions"/"Library operations", and the exit document above.
- **`cpNode-IOX-broken`**: `SPCoast:Power Supply` design block adopted; step-2 debt (stale connector/MOSFET pin typing, missing PWR_FLAGs, unfixed metadata) retired. Left untouched as step-03's permanent before-state -- see `docs/plans/README.md`'s "Step lifecycle" for why this repo is never fixed in place.
- **`cpNode-IOX`**: synced from `-broken`'s content (the corrected exit process -- see below) since step 3 introduced zero new defects, so `-broken` and `clean` correctly converge to identical content.
- Both real projects: design-block/ERC/metadata checks all `findings=0`.

## Step-04 entry (do this first, per the corrected lifecycle)
See `docs/plans/README.md` "Step lifecycle" for the full rule. Concretely for Step-04:
1. Copy `cpNode-IOX`'s current `.kicad_sch`/`.kicad_pro`/`.kicad_pcb` content over the corresponding files in `cpNode-IOX-broken` (file content only) -- this resets `-broken` to Step-3's clean baseline before any I2C content is added. (In this case the files are already identical after the Step-3 correction, so this step is a no-op verification, not an actual copy -- confirm with a diff before assuming so.)
2. All new I2C-block content goes into `-broken` only, via the KiCad GUI.
3. When fixing is needed, copy `-broken`'s content into `cpNode-IOX` and run kDoctor's fixers there (the sandbox) -- never fix `-broken` in place.

## Next-wave TODOs for Step-04
1. Build the I2C design block: repeat the create/check/fix cycle applying the entry process above from the start, plus the standing methodology (scoping principle, reporter pattern) from the exit document -- don't re-derive either.
2. Then Expander and Connector blocks, same process.
3. Revisit schematic↔PCB design-block parity once the schematic side is considered "complete" (explicitly deferred from Step-03, not forgotten).
4. Keep pass/fail checks + policy classifier + synchronized checkpoint tags, per the standing `Spike1.md` contract.
5. Fix `symbol_lineage_service._parse_sym_lib_table()`'s indirection gap (root cause fully diagnosed, see `docs/DOCTRINE.md` "Library operations"): it doesn't follow KiCad 10's nested `(type "Table")` sym-lib-table entries, and doesn't expand `${KICAD10_SYMBOL_DIR}`-style variables in resolved URIs. This is why `Device`/`Diode`/`Regulator_Linear`/`power` show as "library not resolvable" false positives on every project that relies on KiCad's default bundled table (i.e. most projects) -- should be resolvable now that the exact gap is known.

## Methodology
See [`docs/plans/step03-design-block-checks.md`](plans/step03-design-block-checks.md) for the division-of-labor rule, the scoping principle, and the reporter pattern (real-world problem/consequence/root-cause + reproduction recipe per doctrine entry). Every future exit document (`docs/plans/stepNN-topic.md`) should follow the same structure -- see `docs/plans/README.md`.
