#!/usr/bin/env python3
"""Test script for TODO#5: verify nested sym-lib-table parsing and variable expansion."""

from pathlib import Path
import sys

# Add poc directory to path
sys.path.insert(0, str(Path(__file__).parent))

from services.symbol_lineage_service import _parse_sym_lib_table, _expand_kicad_variables


def test_variable_expansion():
    """Test that ${KICAD10_SYMBOL_DIR} variables are expanded correctly."""
    print("Testing variable expansion...")
    
    test_cases = [
        ("${KICAD10_SYMBOL_DIR}/Device.kicad_sym", 
         "/Applications/KiCad/KiCad.app/Contents/SharedSupport/symbols/Device.kicad_sym"),
        ("${KICAD10_SYMBOL_DIR}/power.kicad_sym",
         "/Applications/KiCad/KiCad.app/Contents/SharedSupport/symbols/power.kicad_sym"),
        ("/absolute/path.kicad_sym",
         "/absolute/path.kicad_sym"),  # No variable, should pass through
    ]
    
    for uri, expected in test_cases:
        result = _expand_kicad_variables(uri)
        status = "✓" if result == expected else "✗"
        print(f"  {status} {uri} -> {result}")
        if result != expected:
            print(f"     Expected: {expected}")
    
    print()


def test_nested_table_parsing():
    """Test that nested (type 'Table') entries are followed and merged."""
    print("Testing nested sym-lib-table parsing...")
    
    # Use the actual user sym-lib-table
    user_table = Path("/Users/jplocher/Library/Preferences/kicad/10.0/sym-lib-table")
    
    if not user_table.exists():
        print(f"  ✗ Test sym-lib-table not found: {user_table}")
        return
    
    result = _parse_sym_lib_table(user_table)
    
    # Expected libraries that should be resolved from the nested KiCad default table
    expected_libs = ["Device", "Diode", "Regulator_Linear", "power"]
    
    # Also expected from the user's direct entries
    expected_libs.extend(["SPCoast", "Seeed_Studio_XIAO_Series"])
    
    found_count = 0
    missing_count = 0
    
    for lib_name in expected_libs:
        if lib_name in result:
            lib_path = result[lib_name]
            exists = lib_path.exists()
            status = "✓" if exists else "⚠"
            print(f"  {status} {lib_name}: {lib_path}")
            if exists:
                found_count += 1
            else:
                print(f"     Warning: path doesn't exist")
        else:
            print(f"  ✗ {lib_name}: NOT RESOLVED (false positive bug)")
            missing_count += 1
    
    print(f"\n  Summary: {found_count} libraries resolved successfully")
    if missing_count > 0:
        print(f"  {missing_count} libraries still not resolvable (TODO#5 incomplete)")
    
    print(f"\n  Total libraries in merged table: {len(result)}")
    print()


def test_real_project():
    """Test against the actual cpNode-IOX-broken project."""
    print("Testing against cpNode-IOX-broken project...")
    
    project_dir = Path("/Users/jplocher/Dropbox/KiCad/projects/MRCS/cpNode-IOX-broken")
    schematic = project_dir / "cpNode-IOX.kicad_sch"
    
    if not schematic.exists():
        print(f"  ✗ Schematic not found: {schematic}")
        return
    
    # Import the service
    from services.symbol_lineage_service import SymbolLineageService
    
    # Use the global sym-lib-table
    sym_lib_table = Path("/Users/jplocher/Library/Preferences/kicad/10.0/sym-lib-table")
    
    service = SymbolLineageService(schematic, sym_lib_table)
    symbols = service.list_local_prefixed_symbols()
    
    print(f"  Found {len(symbols)} local symbols in schematic")
    
    if symbols:
        print("\n  Classifying first 5 symbols to check for 'library not resolvable' errors...")
        for i, sym in enumerate(symbols[:5]):
            record = service.classify_symbol(sym)
            status_map = {
                "matches_parent": "✓",
                "drifted_local_copy": "⚠",
                "unresolved_library": "✗",
                "missing_local_or_parent": "✗"
            }
            status = status_map.get(record.state, "?")
            print(f"    {status} {sym}: {record.state}")
            if record.state == "unresolved_library":
                print(f"       {record.reason}")
    
    print()


if __name__ == "__main__":
    print("=" * 70)
    print("TODO#5 Fix Verification: Nested sym-lib-table + Variable Expansion")
    print("=" * 70)
    print()
    
    test_variable_expansion()
    test_nested_table_parsing()
    test_real_project()
    
    print("=" * 70)
    print("Test complete")
    print("=" * 70)
