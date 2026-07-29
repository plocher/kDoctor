# Step-05 Handoff (PCB Development Pathfinding)
This is the **entry document** for Step-05, and is terse by design. 
The expectation is that the agent will consume the existing kDoctor repo documentation and findings, 
and then refine this document into a [`Step 05 Project Plan`](plans/step05-TBD.md)
that will guide the activities of this step.

## Current checkpoint
All three repos used by the pathfinding effort are committed, git-status-clean, and tagged `step-04-complete-schematic-checkpoint`:
- **`kDoctor`**: DOCTRINE.md extended with 4 new ERC error patterns (duplicate refdes, unannotated symbols, mixed label scope, design block parameterization limitation). Automation boundaries documented: `manual-mechanical` fixers for annotation/labels; `manual-thinking`/unsafe-to-automate for design block library edits. Spike 2 investigation scope identified (KiCad API access, spatial-aware tooling).
- **`cpNode-IOX-broken`**: Schematic complete (64 components, I2C + expander + connectors); 28 ERC violations preserved as permanent "before" fixture. **No PCB started yet.**
- **`cpNode-IOX`**: Schematic clean (0 ERC errors/warnings); fix workflow validated. **No PCB started yet.**

## Step-05 entry process
**IMPORTANT**: Before executing Step-05, create the plan using proper methodology:

### 1. Start with /grill-me
When starting a new step, the handoff document provides scope but **not execution details**. Use `/grill-me` based on this handoff document to:
- Clarify scope boundaries (what's in vs out for Step-05)
- Identify open questions about PCB pathfinding approach
- Surface assumptions that need validation
- Establish Definition of Done criteria

### 2. Create Step-05 plan document
After `/grill-me` session, invoke the `/design-doc-template` skill to create `docs/plans/step05-pcb-development.md` (or similar name). The plan document must include:

**Sections 1-5 (THE PLAN)**:
1. Introduction (name, author, date, **purpose**)
2. Project Summary (description, **problem statement** — not task list)
3. Proposed Changes (technical approach, interfaces including poc/* services)
4. Technical Considerations (constraints, compatibility, architecture questions)
5. Scope (in/out/dependencies/**Definition of Done**)

**Section 6+ (EXECUTION EVIDENCE)** added post-completion:
- Map each DoD criterion to validation evidence
- Report findings as facts, not chronological story
- Include actual measurements, tool outputs, test results

**Framing**: Plan document sets expectations (future-looking, active authorative voice). The future evidence section (created at the end of the step activities) validates that met them using specifics and metrics.

### 3. Execute Step-05 per the plan
Once plan is approved:
- PCB development by human in `cpNode-IOX-broken` only (never start in sandbox)
- Discover DRC error surface, document in DOCTRINE.md and CHECKS.md
- auto- and manual-guided-Fix in `cpNode-IOX` sandbox (never fix `-broken` in place)
- Validate fixes, extend poc/* tooling as needed

## Focus for Step-05
**Core objective**: Discover PCB-specific error patterns and extend kDoctor's problem domain from schematic-only to schematic↔PCB workflows.

**Expected activities** (refine during planning):
1. Start PCB layout in `cpNode-IOX-broken` (board outline, component placement, routing)
2. Run DRC checks, discover PCB-specific error surface
3. Document new error patterns (examples: pad-without-pin, courtyard violations, clearance issues, trace width conventions, etc.)
4. Investigate schematic↔PCB design block parity (deferred from Step-03, now executable).  Areas of concern:  
  * ERC and DRC are now both error sources, and may have internal relationships and conflicting or overlapping remediations
  * update-pcb-from-schematic, refdes drift, annotations, footprint patterns, drift
  * conventions: grid alignment of components, connectors.  Silk screen notations, Name/RefDes/Value display [silkscreen or fab layers?], font sizes, alignment
5. Fix ERC and DRC violations in `cpNode-IOX` sandbox, validate
6. Extend poc/* tooling for DRC checks as needed

**Open questions to address during /grill-me**:
- How complete should PCB layout be?  Is there a scale of importance or order of operations?
   - usual order:  Board outline, major components by relationships (i.e, minimize inter-component trace lengths), connectors (may be prescribed by external constraints), then routing, silkscreen, then cleanup/optimization/tweeking
- While we desire to address ALL, what are the common/confusing/high value DRC error classes to explore?  Do we know enough to answer this question?
- When does schematic↔PCB block parity checking make sense? (always? wen would we not want this?)
- What's the Definition of Done for Step-05? 

## Methodology
See [`Step 03`](plans/step03-design-block-checks.md) and [`Step 04`](plans/step04-complete-schematic.md) for examples of the design-doc-template structure. Every exit document follows the same pattern:
- Sections 1-5: THE PLAN (future-looking, written at step entry, sets expectations)
- Section 6+: EXECUTION EVIDENCE (retrospective, written at step-end, validates DoD with facts/measurements)

**Critical**: Create the plan BEFORE executing. Use `/grill-me` to clarify scope, then `/design-doc-template` skill to structure the plan document. This prevents reactive "here's what we did" documentation and ensures intentional pathfinding.

## Standing rules from previous steps
- Entry process: copy clean sandbox (cpNode-IOX) → `-broken` to reset a clean baseline for this next step
- Error discovery: work in `-broken` only
- Fixing: copy `-broken` → sandbox, fix there, never fix `-broken` in place, as it remains as a test validation example
- Validation: ERC/DRC clears, netlist/parity unchanged, visual inspection
- Commits: detailed messages, synchronized checkpoint tags across all three repos
