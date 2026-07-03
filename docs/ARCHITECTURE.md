# Architecture recommendation

## The three audit domains

Three sibling audit efforts now exist, sharing one engine shape
(scan → typed findings → report → optional repair):

1. **BOM/field quality** — jBOM `audit` / `annotate --repairs` (shipped)
2. **Metadata hygiene** — kproj phase-1 prototype
   (`kproj/docs/phase1/audit-rerun/`), seed of kproj's `--dry-run` lint
3. **Structural/electrical health** — kdoctor (this effort)

## Where the code lives: jBOM services + `jbom doctor`

Implement kdoctor's deterministic layer **inside jBOM** as new
adapter-neutral services plus a `doctor` CLI subcommand, not as a
standalone package. Rationale:

- jBOM already owns the primitives (verified in kproj's reuse map,
  `kproj/docs/phase1/jbom-reuse-map.md`): pure-Python sch/pcb readers
  (`sexpdata`, no SWIG — CI-safe), project resolution
  (`resolve_pcb_input`, `ProjectContext` with hierarchical sheet
  enumeration and `is_locked`), `sexp_parser`, the `Diagnostic` type,
  a kicad-cli locator, frozen request/result dataclass conventions,
  mature pytest+behave+semantic-release infra.
- kproj *consumes* DRC/ERC/audit findings for its version pages
  ("surfaced, never blocking") — jBOM produces, kproj publishes.
  This resolves kproj open question #7 (who generates drc/erc.json).
- License is uniform **MIT** across jBOM/kproj/kdoctor
  (jBOM's stale AGPL metadata corrected in plocher/jBOM#335), so
  import/vendor/extract decisions carry no copyleft constraints.

New services needed (gaps in jBOM today):

- ERC/DRC runner + JSON report parser (subprocess `kicad-cli`,
  pattern already established by `gerber_service`)
- Netlist exporter/parser (nets + components sections)
- `.kicad_pro` JSON reader — jBOM currently has zero `.kicad_pro`
  code; this same reader closes kproj's `text_variables`/`${STATUS}`
  gap (reuse-map §4.2). One reader, two consumers.
- Structure audits per CHECKS.md
- Public `find_kicad_cli()` extraction (also kproj open question #4)

## The one non-negotiable discipline

**Doctor services must be BOM-free**: zero imports from inventory,
fabricator, or supplier modules. Enforce with an import-linter rule in
CI from the first commit. This keeps the latent two-package structure
honest and makes the eventual split mechanical.

## The future split: `kicad-core`

jBOM's `services/` + `common/` layers are already a de-facto KiCad
file API wearing an application's name. Do **not** extract
preemptively — extract when the third consumer's usage evidence
(jBOM-domain, kproj, doctor) has proven the API surface. At split
time: choose the core library's license deliberately (all-MIT now
makes this easy), and keep frozen request/result dataclasses as the
stable contract so the split is a package rename, not a redesign.

## KiCad 11 official API

Design core services as a **facade**: implemented today by file
parsing + `kicad-cli` subprocess; individual operations re-backed by
the official IPC API when KiCad 11 lands, without changing contracts.
File parsing never becomes obsolete (CI containers, historical files,
corpus audits). What the IPC API uniquely adds is live-GUI
interaction — the founding session's entire "user drives eeschema,
agent verifies" loop is the automation target: doctor's growth path is
driving those GUI edits itself.

## The agent skill (judgment layer)

Thin skill (planned home: `~/.agents/skills/kicad-doctor/`) that:

- runs `jbom doctor` (or, until it exists, the raw `kicad-cli` +
  `poc/` recipes) and interprets grouped findings
- carries DOCTRINE.md as its knowledge base
- orchestrates the baseline → edit → diff → verify → advance loop,
  choosing GUI-for-geometry vs script-for-cosmetic per the doctrine
- knows the diagnosis quirks (marker anchoring, orphan-exclusion echo,
  v10 pad-net format) that make raw reports misleading

## Model economics

Structure beats model choice: keep token load in compact script
output. Report/audit relay runs: efficient tier. Interactive
diagnose-and-fix sessions: sonnet-class (the founding session's
profile). Reserve top-tier models for forensic anomalies.

## CI endgame

The same doctor checks as a CI gate (KiCad docker images run
`kicad-cli` headless): every commit gets ERC/DRC/health findings,
consistent with kproj's never-blocking philosophy — report, don't
reject, until the project opts in to stricter gating.
