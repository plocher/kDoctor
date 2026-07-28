"""Service primitives for embedded worksheet (.kicad_wks) drift detection.

KiCad 9/10 can embed a referenced resource file (worksheet templates,
fonts, etc.) directly inside a `.kicad_sch`/`.kicad_pcb` file whenever the
project's `page_layout_descr_file` uses a `kicad-embed://<name>` URI. The
embedded copy is a snapshot taken at embed time -- if the canonical
template file is edited afterward, the embedded copy silently goes stale
with no warning from KiCad itself (ERC/DRC have no visibility into
worksheet content).

Embedding format (reverse-engineered empirically against a real project;
not from KiCad documentation, since none was found describing it):
- `(data |...|)` holds standard base64 (line-wrapped with tabs/newlines
  for sexp-file readability; whitespace must be stripped before
  decoding).
- The base64-decoded bytes are a Zstandard-compressed stream, confirmed by
  the `28 B5 2F FD` Zstd magic number at the start of the decoded bytes.
- The recorded `(checksum "...")` field's algorithm was not identified --
  it does not match MD5/SHA1/SHA256 of either the compressed or
  decompressed bytes. Decompressing and diffing content directly is used
  instead of trying to reproduce or verify that checksum.

Requires the external `zstd` CLI (e.g. `brew install zstd` on macOS)
since no zstandard bindings are a project dependency -- consistent with
this project's existing pattern of shelling out to `kicad-cli` rather
than adding library dependencies.
"""

from __future__ import annotations

import base64
import difflib
import re
import shutil
import subprocess
from dataclasses import dataclass
from enum import Enum
from pathlib import Path


class EmbeddedWksState(str, Enum):
    """Drift classification for an embedded worksheet vs. its canonical source."""

    MATCHES_CANONICAL = "matches_canonical"
    DRIFTED = "drifted"
    NOT_EMBEDDED = "not_embedded"
    CANONICAL_MISSING = "canonical_missing"
    DECODE_ERROR = "decode_error"


@dataclass(frozen=True)
class EmbeddedWksRecord:
    """Drift details for one embedded file vs. its canonical source."""

    file_name: str
    state: EmbeddedWksState
    reason: str
    diff_summary: str
    canonical_under_version_control: bool | None = None
    """Whether `canonical_path` resolves inside a git work tree.

    None when the canonical file's existence was never confirmed (NOT_EMBEDDED,
    CANONICAL_MISSING) -- there's nothing to check version control status of.
    This is an independent, additive signal, not a replacement for `state`:
    a file can simultaneously match/drift *and* be unversioned. Detection
    only -- no requirement (and no mechanism here) to move a canonical
    source under version control; see FIELD-NOTES.md's embedded-wks entry.
    """


def _extract_balanced_block(text: str, key: str, start_pos: int = 0) -> tuple[str, int] | None:
    start = text.find(key, start_pos)
    if start < 0:
        return None
    depth = 0
    i = start
    begun = False
    while i < len(text):
        c = text[i]
        if c == "(":
            depth += 1
            begun = True
        elif c == ")":
            depth -= 1
            if begun and depth == 0:
                return text[start : i + 1], i + 1
        i += 1
    return None


def _iter_balanced_blocks(text: str, key: str) -> list[str]:
    blocks: list[str] = []
    pos = 0
    while True:
        result = _extract_balanced_block(text, key, pos)
        if result is None:
            break
        block, pos = result
        blocks.append(block)
    return blocks


def _find_embedded_file_block(project_text: str, file_name: str) -> str | None:
    """Return the `(file (name "file_name") ...)` block from `(embedded_files ...)`, if any."""
    section = _extract_balanced_block(project_text, "(embedded_files")
    if section is None:
        return None
    embedded_section = section[0]
    for file_block in _iter_balanced_blocks(embedded_section, "(file"):
        name_match = re.search(r'\(name\s+"([^"]+)"\)', file_block)
        if name_match and name_match.group(1) == file_name:
            return file_block
    return None


def _extract_data_blob(file_block: str) -> str | None:
    match = re.search(r"\(data \|(.*?)\|\s*\n\s*\)", file_block, re.DOTALL)
    if not match:
        return None
    return re.sub(r"\s+", "", match.group(1))


def _decode_embedded_data(blob: str) -> bytes:
    """Decode a KiCad embedded-file data blob to its original decompressed bytes."""
    missing_padding = len(blob) % 4
    if missing_padding:
        blob = blob + "=" * (4 - missing_padding)
    compressed = base64.b64decode(blob)

    zstd_path = shutil.which("zstd")
    if not zstd_path:
        raise RuntimeError(
            "zstd CLI not found; install it (e.g. `brew install zstd`) to decode embedded files"
        )
    result = subprocess.run(
        [zstd_path, "-d", "-c", "-q"],
        input=compressed,
        capture_output=True,
        check=True,
    )
    return result.stdout


def _is_under_version_control(path: Path) -> bool:
    """Return True if `path` resolves inside a directory tree with a `.git` entry.

    Walks up from the resolved (symlink-following) path's parent directory,
    checking for a `.git` file or directory at each level -- the same signal
    `git rev-parse --is-inside-work-tree` relies on, without shelling out.
    A `.git` *file* (not just a directory) is also accepted, since that's
    how git worktrees and submodules mark their working tree root.
    """
    current = path.resolve().parent
    for candidate in (current, *current.parents):
        if (candidate / ".git").exists():
            return True
    return False


class EmbeddedWksService:
    """Compare an embedded worksheet inside a KiCad project file against its canonical source."""

    def __init__(self, project_file_path: Path) -> None:
        self.project_file_path = project_file_path

    def check(self, file_name: str, canonical_path: Path) -> EmbeddedWksRecord:
        """Check one embedded file by name against a canonical source file on disk."""
        text = self.project_file_path.read_text(encoding="utf-8")
        file_block = _find_embedded_file_block(text, file_name)
        if file_block is None:
            return EmbeddedWksRecord(
                file_name=file_name,
                state=EmbeddedWksState.NOT_EMBEDDED,
                reason=f"no embedded file named '{file_name}' found in {self.project_file_path}",
                diff_summary="",
            )

        if not canonical_path.exists():
            return EmbeddedWksRecord(
                file_name=file_name,
                state=EmbeddedWksState.CANONICAL_MISSING,
                reason=f"canonical source file not found: {canonical_path}",
                diff_summary="",
            )

        canonical_under_version_control = _is_under_version_control(canonical_path)

        blob = _extract_data_blob(file_block)
        if blob is None:
            return EmbeddedWksRecord(
                file_name=file_name,
                state=EmbeddedWksState.DECODE_ERROR,
                reason="could not locate a (data |...|) blob in the embedded file block",
                diff_summary="",
                canonical_under_version_control=canonical_under_version_control,
            )

        try:
            embedded_bytes = _decode_embedded_data(blob)
        except Exception as exc:  # noqa: BLE001 - surface any decode failure as a finding
            return EmbeddedWksRecord(
                file_name=file_name,
                state=EmbeddedWksState.DECODE_ERROR,
                reason=f"failed to decode embedded data: {exc}",
                diff_summary="",
                canonical_under_version_control=canonical_under_version_control,
            )

        canonical_bytes = canonical_path.read_bytes()
        if embedded_bytes == canonical_bytes:
            return EmbeddedWksRecord(
                file_name=file_name,
                state=EmbeddedWksState.MATCHES_CANONICAL,
                reason="embedded copy matches canonical source byte-for-byte",
                diff_summary="",
                canonical_under_version_control=canonical_under_version_control,
            )

        diff_lines = list(
            difflib.unified_diff(
                embedded_bytes.decode("utf-8", errors="replace").splitlines(),
                canonical_bytes.decode("utf-8", errors="replace").splitlines(),
                fromfile=f"embedded:{file_name}",
                tofile=str(canonical_path),
                lineterm="",
            )
        )
        return EmbeddedWksRecord(
            file_name=file_name,
            state=EmbeddedWksState.DRIFTED,
            reason="embedded copy differs from canonical source",
            diff_summary="\n".join(diff_lines),
            canonical_under_version_control=canonical_under_version_control,
        )
