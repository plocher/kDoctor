"""Unit tests for `services.design_block_service`.

Uses small synthetic sexpr fixtures (not the real Dropbox project files),
per docs/plans/step03-design-block-checks.md. Uses `unittest` rather than
`pytest`, since `pytest` is not installed in this environment.
"""

from __future__ import annotations

import json
import sys
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from services.design_block_service import DesignBlockService  # noqa: E402


def _symbol_instance(lib_id: str, uuid: str, value: str = "", footprint: str = "") -> str:
    return (
        "\t(symbol\n"
        f'\t\t(lib_id "{lib_id}")\n'
        "\t\t(at 0 0 0)\n"
        f'\t\t(uuid "{uuid}")\n'
        f'\t\t(property "Value" "{value}"\n\t\t\t(at 0 0 0)\n\t\t)\n'
        f'\t\t(property "Footprint" "{footprint}"\n\t\t\t(at 0 0 0)\n\t\t)\n'
        "\t)\n"
    )


def _group(name: str, uuid: str, lib_id: str | None, member_uuids: list[str]) -> str:
    members = " ".join(f'"{m}"' for m in member_uuids)
    lib_id_line = f'\t\t(lib_id "{lib_id}")\n' if lib_id else ""
    return (
        f'\t(group "{name}"\n'
        f'\t\t(uuid "{uuid}")\n'
        f"{lib_id_line}"
        f"\t\t(members {members})\n"
        "\t)\n"
    )


def _schematic(*parts: str) -> str:
    return "(kicad_sch\n\t(version 20260306)\n" + "".join(parts) + ")\n"


class DesignBlockLibTableTests(unittest.TestCase):
    def test_list_registered_libraries_parses_multiple_entries(self) -> None:
        with TemporaryDirectory() as tmp:
            table_path = Path(tmp) / "design-block-lib-table"
            table_path.write_text(
                '(design_block_lib_table\n\t(version 7)\n'
                '\t(lib (name "SPCoast") (type "KiCad") (uri "/x/SPCoast.kicad_blocks") (options "") (descr "d"))\n'
                '\t(lib (name "MRCS") (type "KiCad") (uri "/y/MRCS.kicad_blocks") (options "") (descr "d"))\n'
                ")\n",
                encoding="utf-8",
            )
            service = DesignBlockService(schematic_path=Path("/dev/null"), design_block_lib_table_path=table_path)
            libraries = service.list_registered_libraries()
            self.assertEqual({lib.name for lib in libraries}, {"SPCoast", "MRCS"})

    def test_missing_lib_table_returns_empty_list(self) -> None:
        service = DesignBlockService(
            schematic_path=Path("/dev/null"),
            design_block_lib_table_path=Path("/nonexistent/design-block-lib-table"),
        )
        self.assertEqual(service.list_registered_libraries(), [])


class LinkedGroupDetectionTests(unittest.TestCase):
    def test_finds_only_groups_with_lib_id(self) -> None:
        sch_text = _schematic(
            _group("Plain Selection", "aaaa", None, ["u1"]),
            _group("Power Supply", "bbbb", "SPCoast:Power Supply", ["u1", "u2"]),
        )
        with TemporaryDirectory() as tmp:
            sch_path = Path(tmp) / "proj.kicad_sch"
            sch_path.write_text(sch_text, encoding="utf-8")
            service = DesignBlockService(
                schematic_path=sch_path,
                design_block_lib_table_path=Path("/nonexistent"),
            )
            groups = service.find_linked_groups()
            self.assertEqual(len(groups), 1)
            self.assertEqual(groups[0].name, "Power Supply")
            self.assertEqual(groups[0].lib_id, "SPCoast:Power Supply")
            self.assertEqual(groups[0].member_uuids, ("u1", "u2"))


class _FixtureLibrary:
    """Builds a temp design-block library + lib-table for hygiene/drift tests."""

    def __init__(self, tmp: Path) -> None:
        self.tmp = tmp
        self.library_dir = tmp / "SPCoast.kicad_blocks"
        self.library_dir.mkdir()
        self.table_path = tmp / "design-block-lib-table"
        self.table_path.write_text(
            "(design_block_lib_table\n\t(version 7)\n"
            f'\t(lib (name "SPCoast") (type "KiCad") (uri "{self.library_dir}") (options "") (descr "d"))\n'
            ")\n",
            encoding="utf-8",
        )

    def add_block(self, name: str, description: str, sch_body: str, write_schematic: bool = True) -> None:
        block_dir = self.library_dir / f"{name}.kicad_block"
        block_dir.mkdir()
        (block_dir / f"{name}.json").write_text(
            json.dumps({"description": description, "keywords": "", "fields": {}}),
            encoding="utf-8",
        )
        if write_schematic:
            (block_dir / f"{name}.kicad_sch").write_text(_schematic(sch_body), encoding="utf-8")


class ReferencedBlockHygieneTests(unittest.TestCase):
    def test_placeholder_description_is_flagged(self) -> None:
        with TemporaryDirectory() as tmp_str:
            tmp = Path(tmp_str)
            library = _FixtureLibrary(tmp)
            library.add_block("Power Supply", description="", sch_body=_symbol_instance("Device:C", "s1", "1uF"))

            sch_text = _schematic(_group("Power Supply", "g1", "SPCoast:Power Supply", ["s1"]))
            sch_path = tmp / "proj.kicad_sch"
            sch_path.write_text(sch_text, encoding="utf-8")

            service = DesignBlockService(schematic_path=sch_path, design_block_lib_table_path=library.table_path)
            findings = service.check_referenced_block_hygiene()
            self.assertTrue(any(f.code == "design_block_metadata_missing" for f in findings))

    def test_good_description_is_not_flagged(self) -> None:
        with TemporaryDirectory() as tmp_str:
            tmp = Path(tmp_str)
            library = _FixtureLibrary(tmp)
            library.add_block(
                "Power Supply",
                description="Reverse polarity protection, 5v/1A supply",
                sch_body=_symbol_instance("Device:C", "s1", "1uF"),
            )

            sch_text = _schematic(_group("Power Supply", "g1", "SPCoast:Power Supply", ["s1"]))
            sch_path = tmp / "proj.kicad_sch"
            sch_path.write_text(sch_text, encoding="utf-8")

            service = DesignBlockService(schematic_path=sch_path, design_block_lib_table_path=library.table_path)
            findings = service.check_referenced_block_hygiene()
            self.assertEqual(findings, [])

    def test_missing_sibling_schematic_is_flagged(self) -> None:
        with TemporaryDirectory() as tmp_str:
            tmp = Path(tmp_str)
            library = _FixtureLibrary(tmp)
            library.add_block("Power Supply", description="valid", sch_body="", write_schematic=False)

            sch_text = _schematic(_group("Power Supply", "g1", "SPCoast:Power Supply", ["s1"]))
            sch_path = tmp / "proj.kicad_sch"
            sch_path.write_text(sch_text, encoding="utf-8")

            service = DesignBlockService(schematic_path=sch_path, design_block_lib_table_path=library.table_path)
            findings = service.check_referenced_block_hygiene()
            self.assertTrue(any(f.code == "design_block_metadata_missing" for f in findings))


class BrokenReferenceTests(unittest.TestCase):
    def test_lib_id_not_registered_is_flagged(self) -> None:
        with TemporaryDirectory() as tmp_str:
            tmp = Path(tmp_str)
            sch_text = _schematic(_group("Power Supply", "g1", "SPCoast:Power Supply", ["s1"]))
            sch_path = tmp / "proj.kicad_sch"
            sch_path.write_text(sch_text, encoding="utf-8")

            service = DesignBlockService(
                schematic_path=sch_path,
                design_block_lib_table_path=tmp / "nonexistent-lib-table",
            )
            findings = service.check_broken_references()
            self.assertEqual(len(findings), 1)
            self.assertEqual(findings[0].code, "design_block_reference_broken")

    def test_resolvable_reference_is_not_flagged(self) -> None:
        with TemporaryDirectory() as tmp_str:
            tmp = Path(tmp_str)
            library = _FixtureLibrary(tmp)
            library.add_block("Power Supply", description="valid", sch_body=_symbol_instance("Device:C", "s1", "1uF"))

            sch_text = _schematic(_group("Power Supply", "g1", "SPCoast:Power Supply", ["s1"]))
            sch_path = tmp / "proj.kicad_sch"
            sch_path.write_text(sch_text, encoding="utf-8")

            service = DesignBlockService(schematic_path=sch_path, design_block_lib_table_path=library.table_path)
            self.assertEqual(service.check_broken_references(), [])


class InstanceDriftTests(unittest.TestCase):
    def test_matching_instance_has_no_drift(self) -> None:
        with TemporaryDirectory() as tmp_str:
            tmp = Path(tmp_str)
            library = _FixtureLibrary(tmp)
            library.add_block(
                "Power Supply",
                description="valid",
                sch_body=_symbol_instance("Device:C", "block-s1", "1uF", "SPCoast:0603-CAP"),
            )

            sch_text = _schematic(
                _group("Power Supply", "g1", "SPCoast:Power Supply", ["proj-s1"]),
                _symbol_instance("Device:C", "proj-s1", "1uF", "SPCoast:0603-CAP"),
            )
            sch_path = tmp / "proj.kicad_sch"
            sch_path.write_text(sch_text, encoding="utf-8")

            service = DesignBlockService(schematic_path=sch_path, design_block_lib_table_path=library.table_path)
            self.assertEqual(service.check_instance_drift(), [])

    def test_hand_edited_value_is_flagged_as_drift(self) -> None:
        with TemporaryDirectory() as tmp_str:
            tmp = Path(tmp_str)
            library = _FixtureLibrary(tmp)
            library.add_block(
                "Power Supply",
                description="valid",
                sch_body=_symbol_instance("Device:C", "block-s1", "1uF", "SPCoast:0603-CAP"),
            )

            # Reproduction recipe: hand-edit a grouped symbol's value without re-syncing.
            sch_text = _schematic(
                _group("Power Supply", "g1", "SPCoast:Power Supply", ["proj-s1"]),
                _symbol_instance("Device:C", "proj-s1", "10uF", "SPCoast:0603-CAP"),
            )
            sch_path = tmp / "proj.kicad_sch"
            sch_path.write_text(sch_text, encoding="utf-8")

            service = DesignBlockService(schematic_path=sch_path, design_block_lib_table_path=library.table_path)
            findings = service.check_instance_drift()
            self.assertEqual(len(findings), 1)
            self.assertEqual(findings[0].code, "design_block_instance_drift")

    def test_added_and_removed_symbols_are_flagged_as_drift(self) -> None:
        with TemporaryDirectory() as tmp_str:
            tmp = Path(tmp_str)
            library = _FixtureLibrary(tmp)
            library.add_block(
                "Power Supply",
                description="valid",
                sch_body=(
                    _symbol_instance("Device:C", "block-s1", "1uF", "SPCoast:0603-CAP")
                    + _symbol_instance("Device:R", "block-s2", "10k", "SPCoast:0603-RES")
                ),
            )

            # Reproduction recipe: remove one member from the placed group and add a different one.
            sch_text = _schematic(
                _group("Power Supply", "g1", "SPCoast:Power Supply", ["proj-s1"]),
                _symbol_instance("Device:C", "proj-s1", "1uF", "SPCoast:0603-CAP"),
            )
            sch_path = tmp / "proj.kicad_sch"
            sch_path.write_text(sch_text, encoding="utf-8")

            service = DesignBlockService(schematic_path=sch_path, design_block_lib_table_path=library.table_path)
            groups = service.find_linked_groups()
            drift = service.compare_instance_to_block(groups[0])
            self.assertIsNotNone(drift)
            self.assertTrue(drift.is_drifted)
            self.assertEqual(drift.removed, ("Device:R|10k|SPCoast:0603-RES",))
            self.assertEqual(drift.added, ())


if __name__ == "__main__":
    unittest.main()
