# Domain Docs

How the engineering skills should consume this repo's domain documentation when exploring the codebase.

## Before exploring, read these

- **`CONTEXT.md`** at the repo root, or
- **`CONTEXT-MAP.md`** at the repo root if it exists — it points at one `CONTEXT.md` per context. Read each one relevant to the topic.
- **`docs/adr/`** — read ADRs that touch the area you're about to work in. In multi-context repos, also check `src/<context>/docs/adr/` for context-scoped decisions.
- **`docs/ARCHITECTURE.md`** for details on this project.

If any of these files don't exist, **proceed silently**. Don't flag their absence; don't suggest creating them upfront. The `/domain-modeling` skill creates them lazily when terms or decisions actually get resolved.

## File structure

Single-context repo:

```
/
├── CONTEXT.md
├── docs/
│   ├── plans/                ← Use case pathfinding context (historical)
│   └── adr/                  ← context-specific decisions
├── poc/                      ← code artifacts created during pathfinding (historical)
└── src/
```

Other related repos that are interesting due to their Services based design and focus on KiCad interactions and APIs:

├── ~/Dropbox/
│   ├── KiCad/
│   │   ├──kDoctor               ← This project
│   │   ├──jBOM                  ← Mature KiCad-adjacent inventory/BOM/Fab support
│   │   ├──kproj                 ← Publish KiCad project data to github.io/SPCoast web site
│   │   ├──EagleLib2KiCad        ← Convert EAGLE project and library content to KiCad forms
│   │   ├──projects/             ← Example KiCad design projects
│   │   │   ├──MRCS/             ← Example KiCad design projects
│   │   │   ├──cpNode-IOX        ← curated example KiCad projects created
│   │   │   └──cpNode-IOX-broken ←  to support pathfinding exploratory work
│   ├── eagle/                   ← Example EAGLE CAD design projects

## Use the glossary's vocabulary

When your output names a domain concept (in an issue title, a refactor proposal, a hypothesis, a test name), use the term as defined in `CONTEXT.md`. Don't drift to synonyms the glossary explicitly avoids.

If the concept you need isn't in the glossary yet, that's a signal — either you're inventing language the project doesn't use (reconsider) or there's a real gap (note it for `/domain-modeling`).

## Flag ADR conflicts

If your output contradicts an existing ADR, surface it explicitly rather than silently overriding.