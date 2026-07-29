# Step-06 Handoff (Phase 1 Proof-of-Concept Spike -- Start)
This is the **entry document** for Step-06. It is terse by design. The
agent must read the existing kDoctor repository documentation and
findings. Then the agent refines this document into a
[`Step 06 Project Plan`](plans/step06-TBD.md). This plan guides the
activities of the step, through its own `/grill-me` session.

## Current checkpoint
All three repositories used by the pathfinding effort are committed,
git-status-clean, and tagged `step-05-pcb-development-checkpoint`. Each
pathfinding step tags all three repositories with a stepXX tag. This
makes it easy to recreate the test environment for that step.
- **`kDoctor`**: the main repository for this session.
- **`cpNode-IOX-broken`**: dirty KiCad project design content. It
  deliberately and verifiably exercises every check family built so
  far.
- **`cpNode-IOX`**: clean KiCad project design content, derived from
  `-broken`. It has zero findings across every checker. Each zero is
  confirmed against real placed content, not vacuous content.

**Read the following in full before planning**:
- Read `docs/plans/stepXX*.md` and `docs/Pathfinding.md`. These
  describe the pathfinding efforts that explored real use cases for a
  KiCad project.
- Also read `docs/ARCHITECTURE.md`, `docs/CHECKS.md`, and
  `docs/FIELD-NOTES.md`. These documents give details, context, and
  conclusions of interest.

## Session entry process
### 1. Start with `/grill-me` to clarify scope of the session
Use `/grill-me`, based on this handoff document, to clarify scope
boundaries, find open questions, show assumptions, and set a
Definition of Done for this session. This handoff document stops at
context and open questions on purpose. It does not select scope or
sequence in advance.

### 2. Create the project plan document
After the `/grill-me` session, invoke the `/design-doc-template` skill
to create `docs/plans/step06-*.md`. Write Sections 1 through 5 (the
plan) at step entry. Add Section 6 and later (execution evidence)
after the session completes. Section 6 maps each Definition of Done
criterion to real evidence.

### 3. Execute per the plan
Execute the plan once it is approved. As the session meets plan
objectives, add them as evidence to the `# 6. Execution Evidence`
section of the plan.

## Focus for this session
### Core objective
Begin kDoctor's Phase 1 proof-of-concept spike (`docs/ARCHITECTURE.md`).
This session builds on the use-case foundation that the Phase 0
pathfinding series (Steps 1-5) created.

### Considerations during planning
- Much of the scope and context in `ARCHITECTURE.md` applies to this
  session.
- The spike's MVP deliverables may span more than one session. Part of
  this session's planning is to set the scope of work for the full
  MVP.
- Open questions carry forward from Pathfinder Step-05's Parking Lot
  (`docs/plans/step05-pcb-development.md`, Section 8).
  - 8.1. KiCad's own DRC/ERC output is organized into several genuinely distinct categories, not just violations vs. unconnected_items
Confirmed this step: `kicad-cli`'s DRC JSON reports `violations` (rule-engine pass) and `unconnected_items` (ratsnest/connectivity pass) as separate top-level keys by KiCad's own design, and there is at least one more distinct category (SPICE/simulation-model-related checks) beyond those two. `erc_drc_summary.py` was built up incrementally, category by category, as each was hit in practice (`unconnected_items` most recently) -- worth generalizing to recognize this as a pattern (multiple structurally distinct check categories, each needing its own excluded/severity semantics) rather than continuing to special-case one category at a time as new ones are discovered.
  - 8.2. Explore integrating kDoctor's non-ERC/DRC checks into KiCad's own ERC/DRC tooling
kDoctor has built several checks this step that live entirely outside KiCad's native ERC/DRC surface (`check_metadata_conventions.py`, `check_footprint_library_drift.py`, `check_embedded_wks_drift.py`, `check_local_symbol_overrides.py`). Worth exploring whether it's useful/desirable to fold these into KiCad's own ERC/DRC tooling (e.g. as custom DRC rules, a plugin, or another native extension point) rather than leaving them as separate standalone kDoctor scripts a user has to know to run -- versus the alternative of keeping kDoctor deliberately external/independent of KiCad's own extension mechanisms. Not scoped or investigated this step; a real design question for later, not a quick add-on.


This session decides its own scope, sequence, and other details during
its own planning.

## Methodology
You can find general skills in `~/.agents/skills/`.

## Standing rules from previous steps
- Entry process: reset to a clean baseline before you add new content,
  per `docs/plans/README.md`'s step lifecycle.
- Validation: re-run the actual checker or tool before you state its
  behavior in a report. Ground truth beats memory.
- Commits: write detailed messages, and use synchronized checkpoint
  tags across every repository involved.

## Session exit process
- Fill in the evidence part of the project plan created at entry.
- File GitHub issues using `docs/agents/issue-tracker.md`. Going
  forward, use the `/wayfinder` skill.
