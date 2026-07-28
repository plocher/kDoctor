# Step-05 Fixture Calibration Catalog

Tracks which check family each of the two calibration fixtures currently
exercises, so a future session can tell at a glance whether the pair is
still calibrated without re-deriving it from scratch. This is the tracking
artifact called for by `docs/plans/step05-pcb-development.md` Section 7.2/7.3
(item B5) -- the fixture reconciliation's own root-cause finding was that no
such catalog existed, which is why the pair drifted out of calibration in
the first place.

Populated directly from a ground-truth re-run of every checker against both
repos on 2026-07-28, at tag `step-05-pcb-development-checkpoint` in all
three repos. Re-run the listed command for any row before trusting it if
either repo has moved since that tag.

## `cpNode-IOX` ("good") -- target: zero findings everywhere, every zero real

| Check family | Command | Result | Real zero? |
|---|---|---|---|
| Schematic ERC | `poc/erc_drc_summary.py sch <sch>` | total: 0 | Yes -- real schematic content exists |
| PCB DRC + parity | `poc/erc_drc_summary.py drc <pcb> --parity` | unconnected items: 0; parity issues: 0 | Yes -- real, routed PCB content (ported from `-broken` at `ef9f234`) |
| Metadata conventions | `poc/check_metadata_conventions.py --project-dir <dir>` | findings=0 (errors=0, warnings=0) | Yes |
| Local symbol overrides | `poc/check_local_symbol_overrides.py --schematic <sch> --deep` | checked_prefixed_symbols=25, drift_findings=0 | Yes |
| Footprint-library drift | `poc/check_footprint_library_drift.py --pcb <pcb>` | checked_placed_footprints=21, drift_findings=0 | Yes -- real placed footprints, not vacuous |
| Embedded-wks drift | `poc/check_embedded_wks_drift.py --project-file <sch> --embedded-name SPCoast.kicad_wks` | state=matches_canonical | Yes |
| Embedded-wks canonical-source versioning | (same command as above) | canonical_under_version_control=False | N/A -- informational only, not a pass/fail target for this fixture (see FIELD-NOTES.md) |
| Design blocks | `poc/check_design_blocks.py --schematic <sch>` | linked_groups=0, findings=0 | Yes, by deliberate design -- blocks were unlinked during Step-05 pre-work (see plan Section 6.1), not a gap |

## `cpNode-IOX-broken` ("broken") -- target: exactly one deliberate, catalogued finding per exercised check family

| Check family | Command | Result | Intentional finding |
|---|---|---|---|
| Schematic ERC | `poc/erc_drc_summary.py sch <sch>` | total: 0 | Deliberately zero, per Step-05 pre-work rationale (plan Section 6.1) -- not a gap |
| PCB DRC -- active violations | `poc/erc_drc_summary.py drc <pcb> --parity` | 2 ACTIVE `footprint_symbol_mismatch` (`J_{I2C-OUT}1`, `U3`) | User-introduced during fixture reconciliation to exercise the ACTIVE-finding path (Phase B3) |
| PCB DRC -- unconnected items | (same command) | 73 unconnected items | Real, retained routing-incomplete state |
| PCB DRC -- benign/excluded (commented) | (same command) | `courtyards_overlap` EXCLUDED x1; `pth_inside_courtyard` EXCLUDED x1; `unconnected_items` EXCLUDED x1 with a real (if terse) rationale comment | Pre-existing, documented in `FIELD-NOTES.md`'s PCB doctrine entries |
| PCB DRC -- HYGIENE (uncommented exclusion) | (same command) | `unconnected_items` EXCLUDED x1, no comment | User-introduced during fixture reconciliation to exercise the HYGIENE path (Phase B1) |
| Metadata conventions | `poc/check_metadata_conventions.py --project-dir <dir>` | findings=4: `comment9_mismatch` (error), `summary_mismatch` (error), `sch_revision_format` (warning), `pcb_revision_relation` (warning) | Pre-existing, documented (Comment9 `experimental`/`experimantal` typo etc.) |
| Local symbol overrides | `poc/check_local_symbol_overrides.py --schematic <sch> --deep` | drift_findings=1: `SPCoast-eagle:+5V` symbol block missing in schematic or library | Pre-existing, open (blocked on a real 2.54mm pin-offset remap decision) -- **not** `DRIFTED_LOCAL_COPY`; that state is explicitly not required this step (see plan Section 6.1 clarification) |
| Footprint-library drift | `poc/check_footprint_library_drift.py --pcb <pcb>` | drift_findings=4 | Pre-existing, documented (real-component drift on `D1X8K`/`Connector_I2C-0.100_L` plus board-outline/silkscreen attribute differences) |
| Embedded-wks drift | `poc/check_embedded_wks_drift.py --project-file <sch> --embedded-name SPCoast.kicad_wks` | state=drifted (`generator_version` 9.0->10.0, several `tbtext` position shifts, a new `${COMMENT9}` block) | Pre-existing, documented |
| Embedded-wks canonical-source versioning | (same command as above) | canonical_under_version_control=False | Same underlying canonical file as `cpNode-IOX` -- not fixture-specific, informational only |
| Design blocks | `poc/check_design_blocks.py --schematic <sch>` | linked_groups=0, findings=0 | Deliberately zero, same rationale as `cpNode-IOX` -- not a gap |

## Maintenance note

If a future session fixes one of `-broken`'s catalogued findings (forward or
via reconciliation with `cpNode-IOX`), update this table in the same commit
-- don't let it go stale the way the earlier, uncatalogued state did.
