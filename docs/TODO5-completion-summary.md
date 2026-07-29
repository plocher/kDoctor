# TODO#5 Completion Summary

**Date**: 2026-07-21  
**Context**: Step-04 pre-work while user completes schematic design in cpNode-IOX-broken

## Problem Statement
From `Handoff-step04.md`:
> Fix `symbol_lineage_service._parse_sym_lib_table()`'s indirection gap: it doesn't follow KiCad 10's nested `(type "Table")` sym-lib-table entries, and doesn't expand `${KICAD10_SYMBOL_DIR}`-style variables in resolved URIs. This is why `Device`/`Diode`/`Regulator_Linear`/`power` show as "library not resolvable" false positives on every project that relies on KiCad's default bundled table (i.e. most projects).

## Root Cause
KiCad 10 introduced **nested library tables**: a user's `sym-lib-table` can contain:
```sexpr
(lib (name "KiCad") (type "Table") (uri "/Applications/.../template/sym-lib-table") ...)
```

This points to another sym-lib-table file containing KiCad's 225 default libraries, with URIs like:
```sexpr
(lib (name "Device") (type "KiCad") (uri "${KICAD10_SYMBOL_DIR}/Device.kicad_sym") ...)
```

The old `_parse_sym_lib_table()` implementation:
1. Only parsed direct `(type "KiCad")` entries
2. Didn't recursively follow `(type "Table")` references
3. Didn't expand `${KICAD10_SYMBOL_DIR}` variables

Result: Standard KiCad libraries appeared "not resolvable" even though they worked fine in KiCad.

## Solution Implemented

### 1. Variable Expansion (`_expand_kicad_variables()`)
New helper function expands KiCad environment variables:
- `${KICAD10_SYMBOL_DIR}` → `/Applications/KiCad/KiCad.app/Contents/SharedSupport/symbols`
- `${KICAD10_FOOTPRINT_DIR}` → footprints path
- `${KICAD10_3DMODEL_DIR}` → 3D models path
- `${KICAD10_TEMPLATE_DIR}` → template path

Tries environment variable first, falls back to macOS platform defaults.

### 2. Recursive Table Parsing
Updated `_parse_sym_lib_table()` to:
- Detect `(type "Table")` entries
- Recursively parse the referenced nested table file
- Merge nested entries into the result
- Track visited tables to prevent infinite recursion on circular references
- Handle both absolute and relative paths correctly

### 3. Path Resolution
Properly resolves:
- Absolute paths: used as-is
- Relative paths: made relative to the current table's directory
- Variable-containing paths: expanded before resolution

## Verification Results

Test script (`poc/test_symlib_fix.py`) confirms:

### Variable Expansion
```
✓ ${KICAD10_SYMBOL_DIR}/Device.kicad_sym → /Applications/.../symbols/Device.kicad_sym
✓ ${KICAD10_SYMBOL_DIR}/power.kicad_sym → /Applications/.../symbols/power.kicad_sym
```

### Nested Table Parsing
```
✓ Device: resolvable and exists
✓ Diode: resolvable and exists
✓ Regulator_Linear: resolvable and exists
✓ power: resolvable and exists
✓ SPCoast: resolvable and exists (user library)
✓ Seeed_Studio_XIAO_Series: resolvable and exists (user library)

Summary: 6/6 test libraries resolved successfully
Total libraries in merged table: 225
```

### Real Project Test
Against `cpNode-IOX-broken`:
```
Found 26 local symbols in schematic
✓ 4xxx_IEEE:4511: matches_parent
✓ Device:C_Polarized_US: matches_parent
✓ Diode:BAT54A: matches_parent
⚠ Display_Character:D1X8K-14BL: drifted_local_copy
⚠ Jumper:SolderJumper_2_Bridged: drifted_local_copy
```

**Zero "unresolved_library" errors** — the false positives are eliminated!

## Files Changed

1. **`poc/services/symbol_lineage_service.py`**:
   - Added `_expand_kicad_variables()` helper (28 lines)
   - Rewrote `_parse_sym_lib_table()` with recursion (59 lines, was 9)
   - Added type hints, docstrings, circular-reference protection

2. **`docs/DOCTRINE.md`**:
   - Updated "Library operations" section
   - Changed title to "~~Known limitation~~: ... (fixed 2026-07-21)"
   - Documented the fix and verification results
   - Changed status to "Resolved (complete)"

3. **`docs/Handoff-step04.md`**:
   - Struck through TODO#5
   - Added **COMPLETE** marker with date
   - Added reference to updated DOCTRINE section

4. **`poc/test_symlib_fix.py`** (new):
   - Verification test script demonstrating the fix works
   - Can be run to re-verify after future changes

## Git Commit
```
commit bf9bc9e
fix(symbol_lineage): implement TODO#5 - parse nested sym-lib-table and expand variables
```

## Status
✅ **COMPLETE** — Ready for use in Step-04 discovery/check/fix cycle.

## Next Steps
When user completes schematic design in `cpNode-IOX-broken`, we'll:
1. Run all checks including symbol lineage checks (now working correctly)
2. Discover and document any new findings from the complete schematic
3. Apply fixes in `cpNode-IOX` (the sandbox)
4. Create exit document for Step-04
5. Tag all three repos at `step-04-complete-schematic-checkpoint`
