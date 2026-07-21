# Step-04 Handoff (Design Blocks → Repeat & Extend)
This is the **entry document** for Step-04 -- terse by design. Full rationale lives in the **exit document**: [`docs/plans/step03-design-block-checks.md`](plans/step03-design-block-checks.md). Don't restate its methodology here; link to it.

## Current checkpoint
- kDoctor: design-block check family added (referenced-block registration hygiene, broken reference, instance drift) -- see `docs/CHECKS.md` #14-15, `docs/DOCTRINE.md` "Design blocks", and the exit document above.
- `cpNode-IOX-broken`: `SPCoast:Power Supply` design block adopted (GUI-driven, human); schematic carries `(group "Power Supply" (lib_id "SPCoast:Power Supply") ...)`. At hand-off time this was still uncommitted and the project was locked/open in KiCad -- re-check both before editing.
- `cpNode-IOX`: not yet adopted -- still the pre-block power section, last checkpoint `step-02-metadata-worksheet-checkpoint`.
- Checker validated read-only against both real projects: `cpNode-IOX-broken` → `linked_groups=1, findings=0`; `cpNode-IOX` → `linked_groups=0, findings=0`.

## Next-wave TODOs for Step-04
1. Once `cpNode-IOX-broken` is safe to edit (unlocked) and/or committed, re-run `poc/check_design_blocks.py` to confirm it still reports zero instance-drift findings, and capture that as the first committed report.
2. Human places/re-syncs the `SPCoast:Power Supply` block into `cpNode-IOX` (GUI-driven); afterward, re-run checks on both companions and capture before/after reports.
3. Repeat the create/check/fix cycle for the next design blocks: I2C, Expander, Connector -- apply the standing methodology (see exit document) from the start rather than re-deriving it.
4. Revisit schematic↔PCB design-block parity once the schematic side is considered "complete" (explicitly deferred from Step-03, not forgotten).
5. Keep pass/fail checks + policy classifier + synchronized checkpoint tags, per the standing `Spike1.md` contract.
6. Fix `symbol_lineage_service._parse_sym_lib_table()`'s indirection gap (root cause fully diagnosed, see `docs/DOCTRINE.md` "Library operations"): it doesn't follow KiCad 10's nested `(type "Table")` sym-lib-table entries, and doesn't expand `${KICAD10_SYMBOL_DIR}`-style variables in resolved URIs. This is why `Device`/`Diode`/`Regulator_Linear`/`power` show as "library not resolvable" false positives on every project that relies on KiCad's default bundled table (i.e. most projects) -- should be resolvable now that the exact gap is known.

## Methodology
See [`docs/plans/step03-design-block-checks.md`](plans/step03-design-block-checks.md) for the division-of-labor rule, the scoping principle, and the reporter pattern (real-world problem/consequence/root-cause + reproduction recipe per doctrine entry). Every future exit document (`docs/plans/stepNN-topic.md`) should follow the same structure -- see `docs/plans/README.md`.
