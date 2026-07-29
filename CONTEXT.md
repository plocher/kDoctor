# kDoctor Domain Context

kDoctor is a quality-mentorship tool for KiCad projects. Its domain is project health: detecting correctness risks, classifying them, guiding remedies, and verifying the result.

## Language

### Core concepts

**KiCad Project**:
The KiCad-tool managed design source being assessed as a single unit of quality.
_Alternate_: KiCad Design
_Avoid_: Repo, board file, schematic file, project

**Eagle Project**:
An EAGLE-tool managed design source that can be imported / converted into a KiCad Project or KiCad Library.
_Alternate_: Eagle Design
_Avoid_: Repo, board file, schematic file, project

**Project Health**:
The current quality state of a KiCad project as expressed by checks and findings.
_Avoid_: Build status, pass/fail only

**Check**:
A repeatable quality probe that can produce one or more findings.
_Avoid_: Script, one-off audit. , Tier 1 check. Tier 2 Check, Tier 3 check

**Finding**:
A concrete, reportable quality observation produced by a check.
_Avoid_: Warning log, random note, violation, warning, issue, problem, active fining, Hygiene Finding

**Excluded Finding**:
A finding that is associated with an Exclusion that marks it as intentional or accepted.
_Avoid_: False positive, error, benign

**Finding Class**:
The collective noun for a set of findings of the same general type or domain.
_Avoid_: Group, set, list

**Report**:
The package of information provided to the user about a finding class that includes context and depth that illuminate the findings and help distinguish between possible response options.

**Fixer**:
a deterministic recipe for addressing a finding, automated or manual

**Automated Fixer**:
A fixer whose oprtation can be automatically applied, is safe and robust.

**Manual Fixer**:
A fixer whose recipe needs to be applied by a human

**Fixer Marketplace**:
Many times a single finding may have multiple possible fixers, each ow which has its own strengths, weaknesses and consequences.  The marketplace is a conceptual architectural component where choices are made, results analyzed and consequence chains are resolved.

**Exclusion**:
An explicit acceptance of a specific finding or finding class that are accepted as part of the KiCad Project.
_Avoid_: Fix, suppression hack, exception

**Exclusion Rationale**:
A specific explanation of why an exclusion is legitimate for this design.
_Avoid_: Empty comment, "ignore this"

**Orphaned Exclusion**:
An exclusion whose original underlying violation no longer exists.  Usually a transient situation, renmdied by rerunning checks.
_Avoid_: Legitimate active exclusion


### Remediation model

**Deterministic Fix**:
A mechanical remedy with predictable outcome and low semantic risk.
_Avoid_: Judgment call

**Guided Fix**:
A remedy requiring user intent or domain judgment to choose correctly.
_Avoid_: Full auto-fix

**Judgment Boundary**:
The point where safe automation ends and domain reasoning is required.
_Avoid_: Tool limitation only

**Validation Pass**:
A post-fix confirmation that the intended problem is resolved without introducing regressions.
_Avoid_: "looks good"

### KiCad-specific domain objects

**Power Driver**:
The declared source that drives a power net in ERC semantics.
_Avoid_: Any connected pin

**Power Entry Point**:
A place where power enters or is declared into a project's net topology.
_Avoid_: Arbitrary net segment

**Design Block**:
A reusable, library-backed schematic subcircuit placed as a grouped unit.
_Avoid_: Hierarchical sheet, copy-paste snippet

**Design Block Instance**:
A placed occurrence of a design block inside a project schematic.
_Avoid_: Library master

**Drift**:
KiCad copies Symbols, Footprints, Design blocks, worksheets (etc) content from their sources into the KiCad Project's design files, and allows independent modification of both the source and the copied content.  There is also overlap between the schematic Symbol attributes and the pcb Footprint attributes, leading to another instance of this "two copies of the truth" problem.  When the local content no longer is the same as the origin, we call it Drift.

**Design Block Drift**:
Any difference between a placed block instance and its canonical block definition.
_Avoid_: Intentional variant without documentation

**Symbol Drift**:
Any difference between a placed schematic symbol instance and its library definition.

**Footprint Drift**:
Any difference between a placed PCB footprint instance and its library definition.

**Worksheet Drift**:
Any difference between a schematic or PCB embedded page settings worksheet snapshot and its original source.

**Parity Drift**:
A disagreement between schematic intent and PCB realization that signals synchronization debt.
_Avoid_: Normal revision progress

**Library Dependency**:
A required external symbol, footprint, or block source that a project relies on.
_Avoid_: Embedded copy

