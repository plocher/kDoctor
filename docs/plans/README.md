# Plans: exit documents for pathfinding steps

Each unit of kDoctor pathfinding work produces a matched pair of artifacts:

- **Exit document** (`docs/plans/stepNN-topic.md`, this directory): closes out
  a unit of work. Durable -- never superseded. It carries the full design-doc
  structure (Introduction, Project Summary, Proposed Changes, Technical
  Considerations, Scope: In Scope / Out of Scope / Dependencies / Definition
  of Done). This is the record of *why* a check family or feature was scoped
  the way it was -- useful later when a similar unit of work wants to reuse
  the reasoning instead of re-deriving it.
- **Entry document** (`docs/Handoff-stepNN.md`, one level up in `docs/`):
  the terse kickoff prompt for the *next* step. Ephemeral -- each new entry
  document supersedes the last. It should link to the relevant exit
  document(s) for rationale rather than restate them inline.

## Step lifecycle (entry/during/exit)

Corrected during Step 3 after a sequencing mistake (design-block work
was built on top of `-broken`'s own already-fixed content instead of a
fresh reset from the prior step's clean baseline). This is the
standing process for every future step:

**Entry**: copy the *previous* step's `clean` file content (`.kicad_pro`,
`.kicad_pcb`, `.kicad_sch` -- file content only, never git history) over
the corresponding files in `-broken`. This resets `-broken` to a known-clean
foundation before any new work begins.

**During**: all new project content for the step (schematic symbols, PCB
layout, etc.) is added *only* to `-broken`, by the human, via the KiCad
GUI. `clean` is never hand-edited directly. Run checks against `-broken`
to capture the step's own findings (the "before" evidence).

**Exit prep**: copy `-broken`'s current content (new work + findings)
over the corresponding files in `clean`. `clean` is the **sandbox** where
kDoctor's fixers actually run (automated fixers, or documented manual
application of a fix that has no fixer yet) -- never `-broken`. This is
the critical rule: fixing happens in a copy sitting in `clean`, not in
place in `-broken`.

**Exit**: `-broken` is left untouched since entry (still exhibiting the
step's unfixed findings -- the permanent "before" fixture); `clean`
passes every kDoctor check with zero findings (the "after"). All three
repos (kDoctor + both project companions) are git-status-clean, committed,
and tagged with a matching `step-NN-topic-checkpoint` tag.

If a step introduces **zero new defects** (as Step 3's design-block
conversion did -- its checks were clean from the start), `-broken` and
`clean` correctly converge to identical content. That's not a process
failure; it's the expected result when nothing needed fixing.

## Convention

- One exit document per unit of work, named `stepNN-topic.md` (e.g.
  `step03-design-block-checks.md`).
- Exit documents are never edited to reflect *later* steps' outcomes --
  they're a historical record of the step that produced them. If a later
  step invalidates part of an earlier exit document's reasoning, say so in
  the *later* document; don't rewrite history.
- Entry documents (`docs/Handoff-stepNN.md`) stay short: current checkpoint,
  a link to the relevant exit document(s) for methodology/rationale, and the
  next-wave TODOs. If you find yourself restating scoping principles or
  doctrine narrative in an entry document, that content belongs in the exit
  document instead.

## Known historical deviation (Steps 1-2)

Steps 1 and 2 predate this documented lifecycle (and predate `docs/plans/`
itself). Step 2's `clean`/`-broken` pair was produced by hand-authoring the
power-supply content independently into *both* copies in one commit each
(defects present only in `-broken`'s copy), rather than via the entry/during/
exit process above. The end state still matches the intended shape (`-broken`
exhibits findings, `clean` doesn't), so it's accepted as-is as the historical
baseline -- not rebuilt to match the corrected process retroactively. The
corrected lifecycle applies starting at Step 3's entry.

## Index

- [`step03-design-block-checks.md`](step03-design-block-checks.md) -- kDoctor
  Step-03: evaluated the vulnerability surface exposed by KiCad design
  blocks and added the initial design-block check family (referenced-block
  registration hygiene, broken reference, instance drift).
