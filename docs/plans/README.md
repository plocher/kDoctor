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

## Index

- [`step03-design-block-checks.md`](step03-design-block-checks.md) -- kDoctor
  Step-03: evaluated the vulnerability surface exposed by KiCad design
  blocks and added the initial design-block check family (referenced-block
  registration hygiene, broken reference, instance drift).
