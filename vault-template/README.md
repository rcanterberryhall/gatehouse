# vault-template: a project mental map for controls code

An Obsidian vault layout for understanding, reviewing and tracking a PLC
program you did not write: a brownfield adaptation, a vendor template, a
base project being ported to new hardware. It grew out of the P1304 track
switch SSC review (GuardLogix, adapted from a P434 base project) and is the
documentation-side counterpart of the requirements sheet: the sheet says what
a system must do, the vault records what the code actually does, what the
project documents say it does, and where the two disagree.

It fits the roadmap at Phase 0 and Phase 1 for any work that starts from
existing code, and it stays alive through Phase 5 as the register that the
verification walk checks off.

## The idea

Four layers, each one derived from or pointing at the one below it:

| Layer | What it holds | Who writes it |
|---|---|---|
| **Generated reference** | One note per program, routine, AOI, UDT, module and global tag, plus an IO list, alarm map, lint report and dependency graph, all built from the code export | A tool, re-run on every new export. Never hand-edited |
| **Orientation** | Controller overview, a canvas of the whole program, the scan skeleton, mechanics, safety chain, modes, sequences, interfaces. Read in order to build the mental model | The reviewer, once, then kept current |
| **Registers** | Review findings, bug register, discrepancy registers (one per project document), baseline comparison, revision history, test coverage map | The reviewer, as findings arrive; status per code export |
| **Project** | Overview, system context, glossary, open questions, decisions, meetings, RFIs, reference-document maps | The team |

The rules that made it work:

- **Document, do not decide.** Registers say what the code does, where, why it
  matters and what a fix would look like. Decisions live in `Decisions/` with
  an ID, and registers link to them. A review walkthrough that argues design
  in the bug list loses both the bug and the argument.
- **Attribute every finding.** Each bug carries an origin: inherited from the
  base project, or introduced by the adaptation. That needs the base export
  diffed element by element, which is the first thing to ask for.
- **Status per export.** Each register row says which code export it was
  checked against. A new export gets a Revision History entry listing exactly
  what changed (the generator diff tells you), and each open item is re-checked
  against it. Fixed items keep their analysis, struck through, with the export
  date that fixed them.
- **The code is the reference for naming.** Documents drift, labels get
  inherited from previous projects, drawing conventions are arbitrary. When a
  letter, number or name disagrees, record which source is canon and reletter
  the others, rather than carrying two conventions.
- **One register per document.** Theory of operations, circuit diagram,
  component descriptions, interface control document: each gets its own
  discrepancy register (`TD-`, `DD-`, and so on) with a kind, severity and
  "likely fix" (doc / code / confirm) column.
- **Figures beside findings.** A bug entry carries the ladder rung it is about,
  rendered from the export with the operand in question highlighted, and one
  paragraph reading the figure. Rendered figures live between markers so the
  tool can redraw them on the next export without touching the prose.
- **Tests fall out of the registers.** Every bug, design concern and open
  question that can only be settled on the machine gets a `T-` row in the test
  coverage map, linked to its safety function.

## ID prefixes

| Prefix | Register | Example |
|---|---|---|
| `RF-` | Review Findings (first pass, coarse) | RF-07 ArmorBlock monitoring half-fixed |
| `BUG-` / `DES-` | Bug Register: defects / design concerns | BUG-04, DES-06 |
| `TD-` | Theory of Operations discrepancies | TD-20 power disconnect |
| `DD-` | Drawing discrepancies | DD-07 IP addresses |
| `DEC-` | Decisions | DEC-001 No E-stop on this SSC |
| `RFI-` | Requests for information | |
| `T-` | Test coverage map rows | T-26 position naming end to end |
| `SF-` | Safety functions as implemented | SF-06 wedge lock verification |

Status vocabulary: `OPEN`, `PARTIAL`, `FIXED (in editor, next export)`,
`CLOSED (export date)`, `DEFERRED (reason)`, `WITHDRAWN (reason)`. A
withdrawn item keeps its text; the reason is the useful part.

## Instantiating

1. Copy `vault/` to the project's vault location and open it in Obsidian.
2. Replace the placeholders: `[Project]`, `[Controller]` (also the folder
   name under `20 Controls/`), `[Base project]`, `[Document]`. Guidance sits
   in HTML comments; delete or keep, it renders invisibly either way.
3. Generate the reference layer from the first export (see
   `_tools/Vault Tooling.md` for the contract a generator must meet; the
   Rockwell L5X implementation lives with the P1304 vault and the ladder
   renderer in `hexcaliper-commons`).
4. Fill the orientation notes in the order Home lists them. Do not start on
   the registers until the mental map holds together; findings written before
   the scan and data flow are understood tend to be withdrawn later.
5. Ask for the base project export and the project documents, and open one
   discrepancy register per document.
6. Keep the vault in git. `git diff` on the generated folder after a re-run is
   the revision history.

## What is not here

The generator, the ladder renderer and the per-switch deployment script are
project-specific tooling and are not part of this template; `_tools/Vault
Tooling.md` describes what they have to produce so that another platform can
be given the same treatment.
