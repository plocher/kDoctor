#!/usr/bin/env python3
"""Check KiCad project metadata/worksheet conventions for Spike-1."""

from __future__ import annotations

import argparse
import json
import re
from dataclasses import dataclass
from pathlib import Path

KNOWN_COMPANIES = {"mrcs", "spcoast"}
EXPECTED_PAPER = "USLetter"
COMMENT9_TAXONOMY = {"experimental", "active", "retired", "broken", "private"}
COMMENT9_REPLACED_BY_RE = re.compile(r"^replaced-by:\S+$")
CONDITIONAL_REQUIRED_STATES = {"active", "retired"}
DATE_RE = re.compile(r"^\d{4}\.\d{2}$")
SCH_REV_RE = re.compile(r"^\d+\.\d+(?:\.\d+)?$")


@dataclass(frozen=True)
class TitleBlock:
    title: str
    company: str
    date: str
    revision: str
    comments: dict[int, str]


@dataclass(frozen=True)
class Finding:
    code: str
    message: str
    severity: str = "error"  # "error" or "warning" -- see _requires_conditional_fields


def _extract_balanced_block(text: str, key: str) -> str | None:
    start = text.find(key)
    if start < 0:
        return None
    depth = 0
    i = start
    begun = False
    while i < len(text):
        char = text[i]
        if char == "(":
            depth += 1
            begun = True
        elif char == ")":
            depth -= 1
            if begun and depth == 0:
                return text[start : i + 1]
        i += 1
    return None


def _extract_string_field(block: str, names: tuple[str, ...]) -> str:
    for name in names:
        match = re.search(rf'\({name}\s+"([^"]*)"\)', block)
        if match:
            return match.group(1).strip()
    return ""


def _parse_title_block(text: str) -> TitleBlock:
    block = _extract_balanced_block(text, "(title_block")
    if block is None:
        return TitleBlock(title="", company="", date="", revision="", comments={})
    comments: dict[int, str] = {}
    for match in re.finditer(r'\(comment\s+(\d+)\s+"([^"]*)"\)', block):
        comments[int(match.group(1))] = match.group(2).strip()
    return TitleBlock(
        title=_extract_string_field(block, ("title",)),
        company=_extract_string_field(block, ("company",)),
        date=_extract_string_field(block, ("date", "issue_date")),
        revision=_extract_string_field(block, ("rev", "revision")),
        comments=comments,
    )


def _parse_paper(text: str) -> str:
    match = re.search(r'\(paper\s+"([^"]+)"', text)
    if not match:
        return ""
    return match.group(1).strip()


def _parse_project_file(path: Path) -> tuple[str, str]:
    data = json.loads(path.read_text(encoding="utf-8"))
    sch_wks = str(data.get("schematic", {}).get("page_layout_descr_file", "") or "").strip()
    pcb_wks = str(data.get("pcbnew", {}).get("page_layout_descr_file", "") or "").strip()
    return sch_wks, pcb_wks


def _matches_company_worksheet(company: str, worksheet_path: str) -> bool:
    company_key = company.lower()
    worksheet_name = Path(worksheet_path).name.lower()
    if company_key == "mrcs":
        return "mrcs" in worksheet_name
    if company_key == "spcoast":
        return "spcoast" in worksheet_name
    return False


def _validate_comment9(value: str) -> bool:
    return value in COMMENT9_TAXONOMY or bool(COMMENT9_REPLACED_BY_RE.match(value))


def _requires_conditional_fields(value: str) -> bool:
    return value in CONDITIONAL_REQUIRED_STATES or bool(COMMENT9_REPLACED_BY_RE.match(value))


def _check_field_agreement(
    findings: list[Finding], code: str, label: str, sch_value: str, pcb_value: str
) -> None:
    """Flag when schematic and pcb both carry a value for a field but disagree.

    The common `sch_value or pcb_value` fallback pattern silently prefers
    whichever side is non-empty and never compares the two, so a genuine
    disagreement (e.g. a typo entered on only one side, such as Comment9
    'experimental' vs 'experimantal') produces zero signal as long as at
    least one side has any value. This performs the comparison the fallback
    skips, independent of which value ultimately gets used downstream.
    """
    if sch_value and pcb_value and sch_value.strip().lower() != pcb_value.strip().lower():
        findings.append(
            Finding(
                code,
                f"{label} disagrees between schematic ('{sch_value}') and pcb ('{pcb_value}')",
            )
        )


def _resolve_project_base_name(project_dir: Path) -> str:
    """Resolve the canonical project base name from its `.kicad_pro` file.

    Per jBOM ADR 0011 (project-centric design): the basename of the
    `.kicad_pro` file is the canonical project name, not the containing
    directory name. These commonly diverge -- e.g. a `-broken` companion
    copy whose directory was renamed but whose KiCad files were not.
    """
    pro_files = sorted(project_dir.glob("*.kicad_pro"))
    if len(pro_files) == 1:
        return pro_files[0].stem
    if len(pro_files) > 1:
        matching = [f for f in pro_files if f.stem == project_dir.name]
        if len(matching) == 1:
            return matching[0].stem
        return sorted(pro_files, key=lambda f: f.stem)[0].stem
    return project_dir.name  # no .kicad_pro found; fall back to directory name


def run(project_dir: Path) -> list[Finding]:
    findings: list[Finding] = []
    base = _resolve_project_base_name(project_dir)
    sch_path = project_dir / f"{base}.kicad_sch"
    pcb_path = project_dir / f"{base}.kicad_pcb"
    pro_path = project_dir / f"{base}.kicad_pro"

    sch_text = sch_path.read_text(encoding="utf-8") if sch_path.exists() else ""
    pcb_text = pcb_path.read_text(encoding="utf-8") if pcb_path.exists() else ""
    sch_tb = _parse_title_block(sch_text)
    pcb_tb = _parse_title_block(pcb_text)
    sch_paper = _parse_paper(sch_text)
    pcb_paper = _parse_paper(pcb_text)
    sch_wks, pcb_wks = _parse_project_file(pro_path) if pro_path.exists() else ("", "")

    _check_field_agreement(findings, "company_mismatch", "Company", sch_tb.company, pcb_tb.company)
    company = (sch_tb.company or pcb_tb.company).strip()
    company_key = company.lower()

    if company_key not in KNOWN_COMPANIES:
        findings.append(Finding("company_unknown", "Company not MRCS or SPCoast"))
        return findings

    for domain, worksheet_path in (("schematic", sch_wks), ("pcb", pcb_wks)):
        if not worksheet_path:
            findings.append(
                Finding(
                    "worksheet_missing",
                    f"{domain} worksheet file is empty and must match company '{company}'",
                )
            )
            continue
        if not _matches_company_worksheet(company_key, worksheet_path):
            findings.append(
                Finding(
                    "worksheet_company_mismatch",
                    f"{domain} worksheet '{worksheet_path}' does not match company '{company}'",
                )
            )

    if sch_paper != EXPECTED_PAPER:
        findings.append(
            Finding("paper_size_sch", f"schematic paper is '{sch_paper or '(missing)'}', expected '{EXPECTED_PAPER}'")
        )
    if pcb_paper != EXPECTED_PAPER:
        findings.append(
            Finding("paper_size_pcb", f"pcb paper is '{pcb_paper or '(missing)'}', expected '{EXPECTED_PAPER}'")
        )

    _check_field_agreement(
        findings,
        "comment9_mismatch",
        "Comment9",
        sch_tb.comments.get(9, ""),
        pcb_tb.comments.get(9, ""),
    )
    comment9 = (sch_tb.comments.get(9) or pcb_tb.comments.get(9) or "").strip().lower()
    if not _validate_comment9(comment9):
        findings.append(
            Finding(
                "comment9_taxonomy",
                "Comment9 must be one of {experimental, active, retired, broken, private, replaced-by:<X>}",
            )
        )

    # Release-completeness checks always run -- they scale in severity rather
    # than being silently skipped pre-release. A project that's still
    # "experimental" gets these as warnings (fixable technical debt, worth
    # knowing about now); "active"/"retired"/"replaced-by:<X>" gets them as
    # errors (release-blocking). Silence pre-release would let this debt
    # accumulate invisibly until release day -- exactly what a mentor tool
    # should not do.
    released = _requires_conditional_fields(comment9)
    severity = "error" if released else "warning"

    _check_field_agreement(findings, "issue_date_mismatch", "Issue Date", sch_tb.date, pcb_tb.date)
    issue_date = (sch_tb.date or pcb_tb.date).strip()
    sch_rev = sch_tb.revision.strip()
    pcb_rev = pcb_tb.revision.strip()
    _check_field_agreement(
        findings,
        "designer_mismatch",
        "Comment1 (Designer)",
        sch_tb.comments.get(1, ""),
        pcb_tb.comments.get(1, ""),
    )
    designer = (sch_tb.comments.get(1) or pcb_tb.comments.get(1) or "").strip()
    _check_field_agreement(
        findings,
        "summary_mismatch",
        "Comment2 (Summary)",
        sch_tb.comments.get(2, ""),
        pcb_tb.comments.get(2, ""),
    )
    summary = (sch_tb.comments.get(2) or pcb_tb.comments.get(2) or "").strip()

    if not DATE_RE.match(issue_date):
        findings.append(
            Finding(
                "issue_date_format",
                f"Issue Date must be YYYY.MM; found '{issue_date or '(missing)'}'",
                severity,
            )
        )

    if not SCH_REV_RE.match(sch_rev):
        findings.append(
            Finding(
                "sch_revision_format",
                f"Schematic revision must be x.y or x.y.z; found '{sch_rev or '(missing)'}'",
                severity,
            )
        )

    if not sch_rev or not pcb_rev or not re.fullmatch(rf"{re.escape(sch_rev)}[A-Z]+", pcb_rev):
        findings.append(
            Finding(
                "pcb_revision_relation",
                f"PCB revision must be schematic revision + ALPHA suffix (e.g. {sch_rev or '3.0'}A); found '{pcb_rev or '(missing)'}'",
                severity,
            )
        )

    if not designer:
        findings.append(
            Finding("comment1_required", "Comment1 (Designer Name) must be non-empty before release", severity)
        )
    if not summary:
        findings.append(
            Finding("comment2_required", "Comment2 (short description) must be non-empty before release", severity)
        )

    return findings


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--project-dir", required=True, help="Path to KiCad project directory")
    args = parser.parse_args()

    findings = run(Path(args.project_dir))
    errors = sum(1 for f in findings if f.severity == "error")
    warnings = sum(1 for f in findings if f.severity == "warning")
    print(f"findings={len(findings)} (errors={errors}, warnings={warnings})")
    for finding in findings:
        print(f"- [{finding.severity}] [{finding.code}] {finding.message}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
