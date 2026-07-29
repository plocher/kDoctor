# kdoctor — KiCad project quality mentor

**Help pretend to be a good PCB designer.**

kdoctor improves KiCad project source quality through policy enforcement, domain knowledge mentorship, and mechanical remediation. It validates internal project correctness — the foundation that enables downstream tools like jBOM (fabrication/inventory) and kproj (publishing) to succeed.

## What it does

**For designers who make mistakes** (most of us):
- Detects structural and electrical health issues beyond built-in ERC/DRC
- Explains root causes and design-time best practices
- Offers contextual fixes with confidence scoring
- Automates safe repairs, guides user through judgment-requiring issues

**For designers who don't make mistakes**:
- Adds no value. You don't need kdoctor.

## Vision

Interactive companion tool (KiCad plugin or standalone app) that maintains a live issue list and offers [check → choose → evaluate → fix → verify] workflow. No gates or blockers — just current project state and available actions, like an IDE linter panel for your PCB.

## Status

**Phase 1 spike in progress.** Validating interactive GUI mentor model, KiCad integration approaches, and fixer marketplace architecture. See [`docs/ARCHITECTURE.md`](docs/ARCHITECTURE.md) for spike definition of done.

**What exists today**:
- Founding case study documenting proven workflow ([`docs/CONTEXT.md`](docs/CONTEXT.md))
- Check inventory from real cleanup session ([`docs/CHECKS.md`](docs/CHECKS.md))
- Fix doctrine as automation north star ([`docs/DOCTRINE.md`](docs/DOCTRINE.md))
- Two POC scripts proving safe auto-fix pattern ([`poc/`](poc/))

**What's being proven**:
- Can kdoctor run alongside KiCad and fix open projects?
- Does detector→reporter→fixer→validator pattern generalize?
- Is fixer marketplace (multiple options + voting) viable?
- Which findings have `auto` fixers vs. `manual-mechanical` or `manual-thinking` fixers?

## Founding case study

Born from cleaning up `cpNode-Xiao-68x90` (2026-07-02/03): 16 ERC violations + undocumented DRC exclusions → fully clean. Along the way, surfaced:
- Half-mil Eagle-import wire break (invisible open circuit)
- Floating FET thermal pad (hardware risk)
- Silent BOM field regressions (caught only by netlist components diff)

Every check in [`docs/CHECKS.md`](docs/CHECKS.md) and doctrine in [`docs/DOCTRINE.md`](docs/DOCTRINE.md) comes from this real session.

## Relationship to jBOM and kproj

**Quality dependency chain**:
```
kdoctor (optional, for messy projects)
   ↓ produces clean KiCad source
jBOM (fab/inventory, needs clean component attributes)
   ↓ produces fabrication data
kproj (publishes project views)
```

**Phase 1**: kdoctor is standalone, reusing jBOM primitives opportunistically (sexpdata, project resolution, kicad-cli locator)

**Phase 2**: Extract shared `kicad-primitives` library when usage evidence proves API surface

## Documents

- **[`docs/ARCHITECTURE.md`](docs/ARCHITECTURE.md)** — mission, phased evolution, spike definition of done, checker/fixer capability model
- **[`docs/CHECKS.md`](docs/CHECKS.md)** — checker catalog with checker/fixer capability annotations and extensibility goals
- **[`docs/DOCTRINE.md`](docs/DOCTRINE.md)** — fix doctrine structured as automation spec (detection/classification/fix/validation per entry)
- **[`docs/CONTEXT.md`](docs/CONTEXT.md)** — founding case study, verified workflow, KiCad 10 mechanics learned the hard way
- **[`poc/`](poc/)** — proof-of-concept scripts (power ref renumbering, ERC/DRC summarizer)

## License

MIT — see [`LICENSE`](LICENSE).
