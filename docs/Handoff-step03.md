# Step-03 Handoff (Power → Design Block)
## Current checkpoint
- kDoctor tag: step-02-metadata-worksheet-checkpoint
- cpNode-IOX tag: step-02-metadata-worksheet-checkpoint
- cpNode-IOX-broken tag: step-02-metadata-worksheet-checkpoint

## Completed in Step-02
- Added metadata/worksheet policy checker:
  - `poc/check_metadata_conventions.py`
- Normalized `cpNode-IOX` metadata/page attributes:
  - `Comment9` -> `experimental`
  - SCH/PCB paper -> `USLetter`
  - SCH/PCB worksheet refs -> `kicad-embed://SPCoast.kicad_wks`
- Validation result:
  - `findings=0` on `cpNode-IOX` metadata checker

## Next wave TODOs
1. Convert power supply in `cpNode-IOX-broken` into reusable design block.
2. Re-run current checks and capture reports.
3. Add design-block checks to kDoctor check family.
4. Repeat create/check/fix cycle for:
   - I2C block
   - Expander block
   - Connector block
5. Continue rinse-and-repeat into larger design blocks.
6. Keep pass/fail checks + policy classifier + synchronized checkpoint tags.

## Step-03 exit criteria
- Broken/good repos updated as before/after exemplars
- Reports captured in both repos
- kDoctor docs/check scripts updated
- New synchronized checkpoint tag across repos