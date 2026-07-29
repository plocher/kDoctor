# Architecture recommendation

## kdoctor's mission: internal KiCad project quality

kdoctor is a **quality mentorship tool** for KiCad PCB designers. It
improves the source quality of KiCad projects in three ways:

- **Policy enforcement**: projects should not have unaddressed ERC/DRC
  items. Exclusions must be minimal and well justified.
- **Domain knowledge**: kdoctor teaches users about root causes, so
  they do not repeat mistakes.
- **Mechanical remediation**: kdoctor automates high-confidence fixes,
  and guides users through recipes for issues that need judgment.

A designer who never makes mistakes gets no value from kdoctor. For
the rest of us, kdoctor is a tool that helps us act like one.

## The quality dependency chain

kdoctor validates **upstream** of jBOM and kproj:

```
kdoctor (optional, for messy projects)
   ↓ produces clean KiCad source files
jBOM (needs clean component attributes for fab/inventory)
   ↓ produces inventory/fabrication data
kproj (publishes high-quality project views)
```

Once a project is clean, jBOM and kproj benefit. They no longer
**need** kdoctor's help. kdoctor's scope is internal KiCad project
correctness. Poor source quality causes poor downstream results.

## Phased evolution
### Phase 0: Pathfinding

**Goal**: Develop real-world use cases that contain issues. Develop
tooling and methods to find them. Explore how reporting the issues
affects user understanding. Develop options to address the findings.
Implement recipes and automated fixers for them. Just as important,
reveal dead ends and anti-patterns to guide kDoctor's next phases.

**Deliverables**:
- `CHECKS.md` and `Pathfinder-FIELD-NOTES.md` list the use-case activities,
  analysis, conclusions, checks, and fixers from this work. They also
  hold per-step project plans and reports.
- The kDoctor repository (`~/Dropbox/KiCad/kDoctor/`) holds `poc/*`
  example code that implements simple issue detectors, checkers, and
  fixers.  This example code is fragile and not robust.  As such, it
  must not be uncritically reused in this spike.
- Two git-managed KiCad project repositories, each tagged per step:
  one holds "broken" items that trigger checks, and the other holds
  the same items fixed, either automatically or by hand, using the
  recipes.
  - `~/Dropbox/KiCad/projects/MRCS/cpNode-IOX` and `cpNode-IOX-broken`

**Status**: 5 steps complete.
1. Create an empty KiCad design project as a baseline.
2. Add a subsystem to the schematic: power supply, worksheet.
3. Explore KiCad design blocks.
4. Add other subsystems to the schematic's netlist: I2C, expander,
   connectors. Remove the design blocks.
5. Create a PCB from the schematic.

### Phase 1: Proof-of-concept spike

**Goal**: Validate that the mentorship model works. Discover what
primitives are truly needed. Measure how far deterministic tooling can
go before it hits the "need an LLM" wall or the "KiCad tooling is not
enough" wall.

**Implementation**: The Pathfinder phase will leave standalone POC
scripts in `poc/`, plus the knowledge in `Pathfinder-FIELD-NOTES.md` and
`CHECKS.md`.

**Use kicad-cli, the KiCad API, jBOM, kproj, and EagleLib2KiCad
services**: Writing robust sexpdata manipulators is hard, so
understand and reuse existing tools for this POC spike. Use functional
abstractions and service API patterns, so future maintainers can
refactor and improve these choices more easily. Do not spend too much
time on integration details.

**Non-goals**: DRY obsession, heavy TDD scaffolding, formal project
management, and production packaging. This is a spike. Focus on
whether these goals are reachable in a simple, scalable, maintainable
form.

**Success criteria**:
1. Build an interactive tool that exercises every part of kDoctor's
   design intent:
   1. It checks the project and finds design problems.
   2. It reports each problem, with context and best practices, so the
      user understands what is wrong and why it matters.
   3. It suggests options for resolution.
   4. It applies the resolution the user chooses, or an automated one,
      through a fixer marketplace.
   5. It validates that the resolution worked.
2. Build a CLI version that checks a KiCad project, reports the
   issues, and suggests options.
3. Prove the model against real, messy projects.
4. Record the results in `docs/FIELD-NOTES.md`, and update
   `CHECKS.md` with status.

**Approach**: Use vertical tracer bullets, per the Matt Pocock
methodology. Build complete detector→reporter→fixer→validator slices
end-to-end, and refine the pattern as you go. Let real, messy KiCad
projects (starting with `~/Dropbox/KiCad/projects`) drive priorities,
rather than a fixed feature list set in advance.

**Do not get stuck on big-project process**: Standard project rules
require TDD, and require that tests pass before every commit. These
rules fit a mature project that must avoid regressions and keep
backward compatibility. This session is an MVP development spike. It
does **not** share those constraints.

**Open questions**:
1. What runtime environment? Consider these options: a plugin inside
   KiCad, a standalone interactive application alongside KiCad, or a
   command-line batch `lint` mode.
2. Does the detector→reporter→options→fixer→validator pattern
   generalize?
3. Can you classify problem shapes mechanically?
4. Does a fixer marketplace (multiple options, plus voting) work?
5. What percentage of findings can `auto` fixers resolve, versus
   `manual-mechanical` or `manual-thinking` fixers?
6. Can you add new checks without changing the core engine?
7. What primitives does kdoctor need from jBOM, versus what should it
   build itself?
8. Tooling to support both checkers and fixers may grow into its own
   project. Current tooling is spread across many places, which may
   prove hard to manage. KiCad's own API and `kicad-cli` are very
   limited. jBOM, kproj, and EagleLib2KiCad each provide separate
   services. KiCad's own source repository lives at
   `~/Dropbox/workspace/kicad`. A single, unified KiCad API service
   might help, or it might be a distraction.

### Phase 2: Shared primitives library

**Trigger**: Phase 1 proves the model works, and use of kdoctor,
jBOM, and kproj reveals stable primitive contracts.

**Action**: Extract jBOM's `services/` and `common/` layers into a
neutral `kicad-primitives` library. This library could become what
KiCad's own API should be.

Then:
- jBOM becomes "kicad-primitives, with a fab and inventory focus".
- kproj becomes "kicad-primitives, with a publishing focus".
- kdoctor becomes "kicad-primitives, with a quality-mentorship focus".

**License**: Use MIT across all three projects (jBOM's stale AGPL
metadata is corrected in plocher/jBOM#335). This means the extraction
carries no copyleft constraints.

**Timing**: Do not extract or optimize the library ahead of need. Wait
for evidence from a third consumer to prove the API surface.

## Primitives kdoctor will need

kdoctor's Phase 1 work will find gaps in jBOM's current primitives,
such as:

- An ERC/DRC runner and JSON report parser (subprocess `kicad-cli`)
- A netlist exporter and parser (nets and components sections)
- A `.kicad_pro` JSON reader (this also closes kproj's
  `text_variables` gap)
- Structure audits, per `CHECKS.md`
- A public `find_kicad_cli()` extraction

Phase 0 touched on these needs. Phase 1 confirms them. Phase 2 decides
where the primitives live.

## Checker/fixer capability model

Phase 0's key research question was: how far can automated checkers
and fixers go before a task needs human judgment? Phase 0 found that
checkers were easy to build with code. Options and fixers were more
complex.

**Some fixers were simple: the `auto` fixer**
- Power reference renumbering (proven in `poc/renumber_power_refs.py`)
- Duplicate reference detection
- Orphan sheet detection
- Off-grid artifact detection
- Trace cleanup (overlapping segments)

**Some fixers showed that simple automation was fragile: the
`manual-mechanical` fixer**
- ERC/DRC grouping and reporting (proven in `poc/erc_drc_summary.py`)
- Missing exclusion comments (detection only)
- Pad-without-pin audit (needs component knowledge: EP vs NC)
- Library dependency audit
- Parity drift reporting

**Some tasks needed `manual-thinking`**
- "Why is this power pin not driven?" needs an understanding of power
  topology.
- "Should I use PWR_FLAG or fix the pin type?" needs doctrine
  knowledge.
- "Is this exclusion legitimate?" needs an understanding of design
  intent.
- Root cause explanation and prevention education.

Phase 0 pushed the first two as far as possible. This Phase 1 spike
should find more examples, and address the robustness and complexity
issues found so far.

## KiCad 11 official API

Design core services as a **facade**. Today, file parsing and a
`kicad-cli` subprocess implement the facade. When KiCad 11 arrives,
the official IPC API can back individual operations, without changing
the contracts. File parsing never becomes obsolete: CI containers,
historical files, and corpus audits all still need it. The IPC API's
unique addition is live-GUI interaction. The founding session's "user
drives eeschema, agent verifies" loop is the automation target.
kdoctor's growth path is to drive those GUI edits itself.

## Agent wrapper vs. LLM-in-the-loop (Phase 1 open question)

The founding case study used agent-wrapped tooling: a Warp agent, plus
`kicad-cli`, plus manual judgment. This worked, but it was expensive
and did not scale to other users.

Phase 1 will discover whether kdoctor becomes one of the following.

**Agent-wrapped tool**
- kdoctor is a deterministic CLI (POC scripts).
- A Warp agent skill reads some artifacts and invokes kdoctor.
- The agent provides judgment and interpretation.
- The user interacts with the agent, and the agent drives the tool.
- Example: "Agent, help me diagnose and fix issues in my KiCad
  project."

**LLM-in-the-loop tool**
- kdoctor is an application that hosts a local LLM.
- The tool makes judgment calls using the model and some artifacts.
- The user interacts directly with kdoctor's interface.

**Standalone**
- Push automated checkers and `auto`/`manual-mechanical` fixer recipes
  as far as possible.
- Discover where judgment is truly needed.
- Abandon or defer the LLM integration decision until evidence shows a
  return on investment.

Phase 1 does not commit to a model in advance. The spike will show
when judgment is needed, what the token budget is, and what interface
makes sense.

## Model economics

Structure beats model choice: keep the token load in compact script
output. Use an efficient-tier model for report and audit relay runs.
Use a sonnet-class model for interactive diagnose-and-fix sessions
(the founding session's profile). Reserve top-tier models for forensic
anomalies.
