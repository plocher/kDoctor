# Architecture recommendation

## kdoctor's mission: internal KiCad project quality

kdoctor is a **quality mentorship tool** for KiCad PCB designers. It
improves the source quality of KiCad projects through:

- **Policy enforcement**: projects shouldn't have unaddressed ERC/DRC
  items; exclusions should be minimal and well-justified
- **Domain knowledge**: mentor users on root causes so they don't
  repeat mistakes
- **Mechanical remediation**: automate high-confidence fixes, guide
  users through recipes for judgment-requiring issues

With a "good" designer who doesn't make mistakes, kdoctor adds no
value. For the rest of us, it's a tool to help pretend to be one.

## The quality dependency chain

kdoctor validates **upstream** of jBOM and kproj:

```
kdoctor (optional, for messy projects)
   ↓ produces clean KiCad source files
jBOM (needs clean component attributes for fab/inventory)
   ↓ produces inventory/fabrication data
kproj (publishes high-quality project views)
```

Once a project is clean, jBOM and kproj benefit; they no longer
**need** kdoctor's help. kdoctor's scope is internal KiCad project
correctness — poor source quality makes for poor downstream outcomes.

## Phased evolution

### Phase 1: Proof-of-concept spike

**Goal**: Validate the mentorship model works; discover what
primitives are actually needed; measure how far deterministic tooling
can go before hitting the "need an LLM" wall.

**Implementation**: Standalone POC scripts in `poc/` + agent skill
wrapping them + DOCTRINE.md knowledge. **Reuse jBOM services
opportunistically when easy** (sexpdata, project resolution,
kicad-cli locator, etc.); avoid getting stuck on integration details.

**Non-goals**: DRY obsession, heavy TDD scaffolding, formal project
management, production packaging. This is a spike — focus on
discovering if these aspirations are reachable in simple, scalable,
maintainable forms.

**Success criteria**:
1. Maximize deterministic coverage (auto-fixes + guided workflows)
2. Document the judgment boundary (where checks require LLM/human)
3. Prove the model against real messy projects
4. Plot foundation for extensible detection/remediation system
5. Extract lessons learned → inform Phase 2 design

**Approach**: Vertical tracer bullets (per Matt Pocock methodology).
Build complete detector→reporter→fixer→validator slices end-to-end,
refining the pattern as we go. Let real messy KiCad projects
(starting with `~/Dropbox/KiCad/projects`) drive priorities rather
than pre-committing to a feature list.

**Deliverable**: Working tool (not just scripts) demonstrating
[check → choose → evaluate → fix → verify] loop on multiple check
types.

**Proof points** (must demonstrate, not just document):
A. Interactive issue tracker showing current state across multiple check types
B. KiCad integration (plugin/IPC/file-based) applying fixes
C. Fixer marketplace with multiple options + confidence scoring

**Decision questions** (must answer definitively):
1. Can kdoctor run alongside KiCad and fix open projects, or batch-only?
2. Plugin viable, or standalone app required?
3. Does detector→reporter→fixer→validator pattern generalize?
4. Can problem shapes be classified mechanically?
5. Does fixer marketplace (multiple options + voting) work?
6. What % of checks reach Tier 1 auto-fix vs. stuck at Tier 2/3?
7. Can new checks be added without modifying core engine?
8. What primitives needed from jBOM vs. built in kdoctor?

**Completion criteria**: Working tool exists + definitive answers to
questions 1-8 documented in `docs/SPIKE1-FINDINGS.md` + CHECKS.md
updated with automation status.

**Not success**: Collection of standalone poc/ scripts without
integrated [check/choose/evaluate/fix/verify] process.

### Phase 2: Shared primitives library

**Trigger**: When Phase 1 proves the model works and kdoctor/jBOM/kproj
usage reveals stable primitive contracts.

**Action**: Extract jBOM's `services/` + `common/` layers into a
neutral **`kicad-primitives`** library. Then:
- jBOM becomes "kicad-primitives + fab/inventory focus"
- kproj becomes "kicad-primitives + publishing focus"
- kdoctor becomes "kicad-primitives + quality mentorship focus"

**License**: Uniform MIT across all three (jBOM's stale AGPL metadata
corrected in plocher/jBOM#335), so extraction carries no copyleft
constraints.

**Timing**: Do **not** extract preemptively. Wait for third-consumer
usage evidence to prove the API surface.

## Primitives kdoctor will need

Gaps in jBOM today that kdoctor Phase 1 will discover requirements for:

- ERC/DRC runner + JSON report parser (subprocess `kicad-cli`)
- Netlist exporter/parser (nets + components sections)
- `.kicad_pro` JSON reader (also closes kproj's `text_variables` gap)
- Structure audits per CHECKS.md
- Public `find_kicad_cli()` extraction

Phase 1 validates these needs; Phase 2 decides where they live.

## The three tiers of automation

Phase 1's key research question: **How far can deterministic tooling
go before requiring LLM judgment?**

**Tier 1: Deterministic detection + safe auto-fix**
- Power reference renumbering (proven in `poc/renumber_power_refs.py`)
- Duplicate reference detection
- Orphan sheet detection
- Off-grid artifact detection
- Trace cleanup (overlapping segments)

**Tier 2: Deterministic detection + user-guided fix**
- ERC/DRC grouping + reporting (proven in `poc/erc_drc_summary.py`)
- Missing exclusion comments (detection only)
- Pad-without-pin audit (needs component knowledge: EP vs NC)
- Library dependency audit
- Parity drift reporting

**Tier 3: Requires judgment (the "agent wall")**
- "Why is this power pin not driven?" → understanding power topology
- "Should I use PWR_FLAG or fix the pin type?" → doctrine knowledge
- "Is this exclusion legitimate?" → design intent understanding
- Root cause explanation + prevention education

Phase 1 pushes Tier 1 and Tier 2 as far as possible; measures where
Tier 3 begins. Additional Tier 1 opportunities will emerge from using
the spike tools on real projects (e.g. existing KiCad tools users
often overlook).

## KiCad 11 official API

Design core services as a **facade**: implemented today by file
parsing + `kicad-cli` subprocess; individual operations re-backed by
the official IPC API when KiCad 11 lands, without changing contracts.
File parsing never becomes obsolete (CI containers, historical files,
corpus audits). What the IPC API uniquely adds is live-GUI
interaction — the founding session's entire "user drives eeschema,
agent verifies" loop is the automation target: doctor's growth path is
driving those GUI edits itself.

## Agent wrapper vs. LLM-in-the-loop (Phase 1 open question)

The founding case study used **agent-wrapped tooling**: Warp agent +
kicad-cli + manual judgment. This worked but was expensive and not
scalable to other users.

Phase 1 will discover whether kdoctor becomes:

**Model A: Agent-wrapped tool**
- kdoctor = deterministic CLI (POC scripts)
- Warp agent skill reads DOCTRINE.md + invokes kdoctor
- Agent provides judgment/interpretation
- User interacts with agent, agent drives tool

**Model B: LLM-in-the-loop tool**
- kdoctor = application hosting local LLM internally
- Tool makes judgment calls using model + DOCTRINE.md
- User interacts directly with kdoctor CLI

**Model C: Hybrid / deferred**
- Push deterministic tooling (Tier 1/2) as far as possible
- Discover where judgment is actually needed
- Defer LLM integration decision until evidence shows ROI

Phase 1 does not pre-commit to a model. The spike will reveal when
judgment is needed, what the token budget is, and what UX makes sense.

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
