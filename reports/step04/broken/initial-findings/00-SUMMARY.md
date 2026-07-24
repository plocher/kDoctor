# Step-04 Initial Findings Summary

**Date**: 2026-07-21  
**Project**: cpNode-IOX-broken  
**Schematic State**: Logically complete (64 components vs 65 in reference)

## Overview

Ran all available kDoctor checks against the completed schematic design to capture the initial error surface before fixes are applied. This represents the authentic "designer at work" state with naturally accumulated defects.

## Check Results Summary

| Check | Findings | Status |
|-------|----------|--------|
| Metadata Conventions | 0 | ✅ Clean |
| Design Blocks | 2 | ⚠️ Metadata issues |
| Local Symbol Overrides | 4 | ⚠️ Drift + missing |
| ERC | 25 | ⚠️ Warnings |
| DRC | 1 | ⚠️ Board outline |

**Total findings: 32**

---

## Detailed Findings

### 1. Metadata Conventions Check ✅
**File**: `01-metadata-conventions.txt`  
**Result**: `findings=0`

All worksheet/title block metadata meets conventions. Step-2 cleanup carried forward successfully.

---

### 2. Design Block Check ⚠️
**File**: `02-design-blocks.txt`  
**Result**: `linked_groups=4`, `findings=2`

#### Design Blocks Present:
- ✅ `Power Supply` (SPCoast:Power Supply) — 86 members
- ✅ `I2C-5v` (SPCoast:I2C-5v) — 42 members
- ⚠️ `IOX_Plugin_Footprint` (MRCS_IOX_Plugin:IOX_Plugin_Footprint) — 8 members (2 instances)

#### Findings:
1. **`design_block_metadata_missing`** (x2): Both instances of `IOX_Plugin_Footprint` block have empty/placeholder descriptions
   - **Impact**: Teammate placing this block later has no record of what it does or why
   - **Root cause**: Block metadata not filled in during creation
   - **Fix**: Edit `MRCS_IOX_Plugin:IOX_Plugin_Footprint.json` to add description

---

### 3. Local Symbol Overrides Check ⚠️
**File**: `03-local-symbol-overrides.txt`  
**Result**: `checked_prefixed_symbols=26`, `drift_findings=4`

#### Findings:

1. **`Display_Character:D1X8K-14BL`**: Drifted local copy
   - Local has 10 input pins, parent library has 0 pins
   - **Likely cause**: Library symbol deleted or path changed
   - **Fix**: Investigate library path or restore from backup

2. **`Jumper:SolderJumper_2_Bridged`**: Drifted local copy
   - Pins match (1:passive, 2:passive) but other content differs
   - **Likely cause**: Minor property/graphic differences
   - **Fix**: Update from parent library if differences matter

3. **`SPCoast-eagle:+5V`**: Symbol block missing in schematic or library
   - **Likely cause**: EAGLE import artifact or library reference issue
   - **Impact**: Symbol may not resolve correctly
   - **Fix**: Remap to `power:+5V` or verify SPCoast-eagle library path

4. **`SPCoast:Conn_01x02`**: Drifted local copy
   - Pins match (1:passive, 2:passive) but other content differs
   - **Likely cause**: Minor property/graphic differences
   - **Fix**: Update from parent library if differences matter

**Note**: TODO#5 fix verified working — no false positives for Device/Diode/Regulator_Linear/power libraries! ✅

---

### 4a. ERC Summary ⚠️
**File**: `04a-erc-summary.txt`  
**Total**: 25 warnings

#### Active ERC Violations (3 warnings):

1. **`multiple_net_names`** (x1): 
   - Both `V_{I2C}` and `+5V` attached to same items
   - `V_{I2C}` will be used in netlist
   - **Location**: Global Label 'V_{I2C}'; Symbol #P+02 Pin 1 [+5V]
   - **Impact**: Net name ambiguity
   - **Fix**: Choose one net name convention

2. **`same_local_global_label`** (x2):
   - `SCL`: Global Label 'SCL' conflicts with Local Label 'SCL'
   - `SDA`: Global Label 'SDA' conflicts with Local Label 'SDA'
   - **Impact**: Confusing net connectivity
   - **Fix**: Use only global labels for I2C bus signals, remove local labels

#### Library Mismatch Warnings (22 warnings):

- **`lib_symbol_mismatch`** (x22): Local embedded symbols differ from parent library
  - **Expected**: This is the natural state after design work
  - **Action**: Part of symbol lineage check findings above (items 2-4)

---

### 4b. DRC Summary ⚠️
**File**: `04b-drc-summary.txt`  
**Total**: 1 error

#### Findings:

1. **`invalid_outline`** (error): Board has malformed outline (no edges found on Edge.Cuts layer)
   - **Location**: PCB
   - **Cause**: PCB layout not yet started (expected for schematic-complete milestone)
   - **Fix**: Will be addressed in Step-05 (PCB creation)

**Also noted**:
- `unconnected items: 0` ✅
- `parity issues: 0` ✅

---

## Analysis & Next Steps

### Expected vs Surprising Findings

**Expected** (natural schematic-design errors):
- Design block metadata gaps (new blocks need descriptions)
- Symbol drift (natural after placing/editing)
- Net naming conflicts (I2C bus labeling)
- Missing board outline (PCB not started yet)

**Surprising** (worthy of deeper investigation):
- Display driver (`D1X8K-14BL`) showing 0 parent pins — library issue?
- `SPCoast-eagle:+5V` symbol block missing — EAGLE import artifact?

### Findings by Severity

**Must Fix** (blocks ERC clean):
1. Net name conflicts (`V_{I2C}` vs `+5V`, SCL/SDA label duplication)
2. Design block metadata (IOX_Plugin_Footprint description)

**Should Fix** (quality/maintainability):
3. Symbol drift resolution (D1X8K-14BL library path, SPCoast-eagle:+5V remap)
4. Symbol lineage updates (Jumper, Conn_01x02 drift)

**Defer to Step-05**:
5. Board outline (PCB creation milestone)

### Coverage Assessment

**Checks available**: ✅
- Metadata conventions
- Design blocks (registration, references, drift)
- Symbol lineage (drift detection)
- ERC/DRC summary

**Checks missing** (from CHECKS.md, not yet implemented):
- Power reference renumbering
- Duplicate reference detection
- Orphan sheet detection
- Exclusion hygiene
- Pad-without-pin audit (EP/NC)
- Off-grid artifact detection
- PWR_FLAG-on-driven-net conflict detection

---

## Reproduction Recipe

To reproduce these findings:

```bash
cd ~/Dropbox/KiCad/projects/MRCS/cpNode-IOX-broken

# Metadata check
python3 ~/Dropbox/KiCad/kDoctor/poc/check_metadata_conventions.py --project-dir .

# Design blocks check
python3 ~/Dropbox/KiCad/kDoctor/poc/check_design_blocks.py --schematic cpNode-IOX.kicad_sch

# Symbol lineage check
python3 ~/Dropbox/KiCad/kDoctor/poc/check_local_symbol_overrides.py --schematic cpNode-IOX.kicad_sch

# ERC check
python3 ~/Dropbox/KiCad/kDoctor/poc/erc_drc_summary.py sch cpNode-IOX.kicad_sch

# DRC check
python3 ~/Dropbox/KiCad/kDoctor/poc/erc_drc_summary.py drc cpNode-IOX.kicad_pcb
```

---

## Next Phase: Fixing in Sandbox

Per Step-04 lifecycle:
1. Copy `cpNode-IOX-broken` content → `cpNode-IOX` (sandbox)
2. Apply fixes in sandbox (never touch `-broken` again this step)
3. Re-run all checks to verify `findings=0` state
4. Document fixes applied in exit document
5. Commit and tag all three repos at `step-04-complete-schematic-checkpoint`
