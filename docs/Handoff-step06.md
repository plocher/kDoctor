# Step-06 Handoff (Phase 1 Proof-of-Concept Spike -- Start)
This is the **entry document** for Step-06, and is terse by design.
The expectation is that the agent will consume the existing kDoctor repo
documentation and findings, and then refine this document into a
[`Step 06 Project Plan`](plans/step06-TBD.md) that will guide the
activities of this step -- via its own `/grill-me` session, not by
inheriting a pre-made plan from here.

## Current checkpoint
All three repos used by the pathfinding effort are committed,
git-status-clean, and tagged `step-05-pcb-development-checkpoint`:
- **`kDoctor`**: Step-05's plan of record, `docs/plans/step05-pcb-development.md`,
  is complete through Section 8 (execution evidence, fixture
  reconciliation, and a Next-Step Parking Lot). `docs/CHECKS.md` catalogs
  23 checks plus a "pruned or deferred" section; `docs/FIELD-NOTES.md`
  carries the full doctrine record. `reports/step05/fixture-catalog.md`
  tracks exactly which check family each of the two project fixtures
  exercises.
- **`cpNode-IOX-broken`**: real, routed PCB content; deliberately and
  verifiably exercises every check family built so far (see the fixture
  catalog above for the exact list).
- **`cpNode-IOX`**: real, routed PCB content ported from `-broken`;
  zero findings across every checker, each zero confirmed against real
  placed content (not vacuous).

**Read `docs/plans/step05-pcb-development.md` in full before planning** --
it is this step's exit document, and carries the evidence this handoff
only summarizes.

## Step-06 entry process
Same process Step-05's own entry document used -- this is a standing
pattern, not new for Step-06:

### 1. Start with `/grill-me`
Use `/grill-me` based on this handoff document to clarify scope
boundaries, identify open questions, surface assumptions, and establish
a Definition of Done for Step-06. This handoff intentionally stops at
context + open questions -- it does not pre-select scope or sequencing.

### 2. Create the Step-06 plan document
After the `/grill-me` session, invoke the `/design-doc-template` skill
to create `docs/plans/step06-*.md`. Sections 1-5 (the plan) are written
at step entry; Section 6+ (execution evidence) is added post-completion,
mapping each DoD criterion to real evidence -- the same pattern
`docs/plans/step05-pcb-development.md` followed.

### 3. Execute per the plan
Once approved.

## Focus for Step-06
**Core objective**: Begin kDoctor's Phase 1 proof-of-concept spike
(`docs/ARCHITECTURE.md`), drawing on the use-case foundation this
pathfinding series (Steps 1-5) built. Phase 1 itself has not started
yet -- this pathfinding series was the precursor to it, not Phase 1
under a different name.

**Expected activities**: start the kDoctor MVP spike --
`ARCHITECTURE.md`'s Phase 1 proof-of-concept spike. That's the
activity, not a hedge.

Related possibilities to weigh during planning (not commitments, and
not necessarily all in Step-06 alone):
- Finishing the MVP may span more than one step -- Step-06 shouldn't
  assume it closes in a single pass.
- The work likely concentrates on `ARCHITECTURE.md`'s three Phase-1
  proof points: (A) an interactive issue tracker across multiple check
  types, (B) KiCad integration actually applying a fix (plugin/IPC/
  file-based), (C) a fixer marketplace with multiple options and
  confidence scoring.
- Producing `docs/SPIKE1-FINDINGS.md` (answering `ARCHITECTURE.md`'s 8
  decision questions from this pathfinding series' accumulated
  evidence) is one candidate first move, not the only one.
- Work may diverge into building or improving KiCad-facing tooling
  itself (e.g. a real plugin/IPC integration, or contributions to
  `kicad-cli`), not just kDoctor-side scripts -- a real possibility
  proof point B could surface, not a decision made here.

Scope, sequencing, and which checks (of the 23 in `CHECKS.md`) to build
around are Step-06's own decisions to make during its own planning, not
this handoff's to presume.

## Open questions to address during `/grill-me`
- Should Step-06 answer `ARCHITECTURE.md`'s 8 decision questions upfront
  in `docs/SPIKE1-FINDINGS.md`, or let them fall out of building?
- Which of proof points A/B/C to target first, or in parallel?
- Which specific checks (of the 23 cataloged in `CHECKS.md`) belong in
  the initial scope?
- `ARCHITECTURE.md`'s Model A/B/C question: agent-wrapped tool vs.
  LLM-in-the-loop vs. hybrid/deferred?
- Proof point B's mechanism: standalone CLI + file-based fix, vs. a
  real KiCad plugin/IPC integration?
- A real tension needing an explicit ruling, not a silent default: the
  user's own standing project rules mandate TDD and "tests must pass
  before commit" for all functionality, while `ARCHITECTURE.md` names
  "heavy TDD scaffolding" and "production packaging" as explicit
  Phase-1 non-goals. Which posture governs MVP-spike code?
- Carried forward from Step-05's own Next-Step Parking Lot
  (`docs/plans/step05-pcb-development.md` Section 8): KiCad's DRC/ERC
  output has several genuinely distinct structural categories, not
  just `violations` vs. `unconnected_items` -- worth generalizing the
  reporting pattern rather than special-casing one category at a time.
  Also: should kDoctor's non-native checks eventually fold into KiCad's
  own ERC/DRC extension surface, or stay deliberately external? Neither
  was investigated in Step-05; both are relevant background for the
  proof-point-B decision above.
- What's the Definition of Done for Step-06?

## Methodology
See [`docs/plans/step05-pcb-development.md`](plans/step05-pcb-development.md)
for the design-doc-template structure this step should follow, the same
way Step-05's own entry document pointed to Step-03/04's exit documents.

## Standing rules from previous steps
- Entry process: reset to a clean baseline before introducing new
  content, per `docs/plans/README.md`'s step lifecycle.
- Validation: re-run the actual checker/tool before asserting its
  behavior in a report; ground-truth beats memory.
- Commits: detailed messages, synchronized checkpoint tags across every
  repo involved.
