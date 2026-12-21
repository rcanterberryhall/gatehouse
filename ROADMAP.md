# The Project-Creation Roadmap

How an idea becomes a shipped project or feature, using an AI coding
assistant as the primary code writer. Six phases; each has an entry
condition, produces one artifact, and ends at a gate. The engineer owns
every gate.

```mermaid
flowchart LR
    P0[Phase 0<br>Intake] --> P1[Phase 1<br>Brainstorm]
    P1 --> P2[Phase 2<br>Design spec]
    P2 --> P3[Phase 3<br>Implementation plans]
    P3 --> P4[Phase 4<br>Execution]
    P4 --> P5[Phase 5<br>Verification &<br>close-out]
    P2 -. "gaps found" .-> P1
    P4 -. "design flaw found" .-> P2
    P5 -. "shall fails verification" .-> P4
```

The chain is traceable end to end: requirement IDs (Phase 0) are cited by the
design spec (Phase 2), covered by plans (Phase 3), and checked off one by one
at verification (Phase 5). Every citation along that chain states what the
requirement asks for, so each document reads on its own instead of sending
its reader back to the sheet (`STANDARDS.md` DOC-010).

---

## Phase 0 — Intake *(engineer, no AI required)*

**Entry:** an idea worth building — a new project or a feature on an
existing system.

**Do:** copy `INTAKE-TEMPLATE.md`, fill it out. State the problem, scope,
numbered requirements (shall/should/may), constraints, applicable standards,
and interfaces. Push genuine unknowns into §10 Open Questions instead of
guessing — a rich §10 is what makes the next phase sharp.

**Artifact:** a filled requirements sheet, status *Issued for Design*.

**Gate:** every *shall* has a verification method; everything you don't know
is in §10, not silently omitted.

## Phase 1 — Brainstorm *(engineer + AI, dialogue)*

**Entry:** the filled sheet, loaded into the AI session at the start.

**Do:** ask the assistant to brainstorm the design from the sheet (with
Claude Code + Superpowers, the brainstorming skill picks it up). The
dialogue should probe §10 Open Questions, surface gaps and contradictions in
the sheet, and propose 2–3 architectures with trade-offs. It should NOT
re-ask what the sheet answers.

**Artifact:** an agreed design direction, presented in session.

**Gate:** the engineer approves the presented design. If the dialogue exposed
wrong or missing requirements, update the sheet (bump the revision) before
moving on.

## Phase 2 — Design spec *(AI writes, engineer reviews)*

**Entry:** approved design direction.

**Do:** the assistant writes the design spec — architecture, components, data
flow, error handling, testing approach — citing requirement IDs so each
decision traces to a requirement, and saying what each cited requirement asks
for as it goes, so the spec is readable without the sheet open
(`STANDARDS.md` DOC-010). Any *should* it declines to satisfy gets a
documented justification.

**Artifact:** `YYYY-MM-DD-<topic>-design.md`, wherever your team keeps
design documents.

**Gate:** engineer reviews the file. Every in-scope *shall* is addressed or
explicitly deferred with justification.

## Phase 3 — Implementation plans *(AI writes, engineer reviews)*

**Entry:** approved design spec.

**Do:** decompose the design into numbered implementation plans small enough
to execute and review independently. Each plan opens with a Problem statement
(the why), then the work. Order plans by dependency. A plan is executed by
someone reading it alone, so a requirement it cites is stated as well as
named (`STANDARDS.md` DOC-010) — "the queue drains oldest-first (REQ-F-007)",
not "per REQ-F-007".

**Artifact:** `YYYY-MM-DD-plan-N-<topic>.md` files. Each task carries
checkboxes for its steps — these are the execution ledger Phase 4 keeps and
Phase 5 reconciles (`STANDARDS.md` PLN), not decoration.

**Gate:** plans collectively cover all in-scope requirements; no plan
depends on a later one.

## Phase 4 — Execution *(AI writes code, engineer reviews checkpoints)*

**Entry:** approved plans.

**Preflight, before writing any code:**
- **Start clean.** If the working tree has uncommitted work when you begin
  executing a plan, stop and get direction from the engineer — commit, stash,
  or discard — rather than layering new work onto it (`STANDARDS.md` VCS-007).
- **Check the plan for staleness.** A plan approved earlier can drift: confirm
  it still matches the current design spec and the code as it *actually stands
  now* before executing it. Intervening changes may have moved the files,
  interfaces, or decisions it assumes. Reconcile any drift first — update the
  plan (pre-v0) or route back to Phase 2/3 — so you never execute against a
  stale map.

**Do:** execute plans in order on a dedicated feature branch or worktree —
one branch per feature, never committing to the default branch directly
(`STANDARDS.md` VCS). The first
plan establishes the day-0 essentials per `STANDARDS.md` — README,
docstrings and type hints with a type checker in CI, a version-pinned
formatter/linter in CI, unit tests with CI, fuzz tests in CI for code that
reads outside input, the duplicate-function check in CI, structured logging,
and the
self-documenting structure (per-package READMEs + auto-generated code map,
enforced in CI) — these are never bolted on later. Findings that
invalidate a plan flow back into the plan (pre-v0) or the issue tracker
(post-v0); findings that invalidate the *design* send you back to Phase 2.

**Look before writing a function** (`STANDARDS.md` CODE-006). Before a new
function is written, query the existing ones by what the new one is meant to
do, and use or extend what is found. The query is one command against the
project's own source (`tools/find_duplicates.py query`); an AI assistant runs
it as a matter of course, because it is the party most likely to write a
helper the codebase already has.

**Keep the plan ticked as you go** (`STANDARDS.md` PLN-001…003). Ticking a
task's boxes is part of finishing that task, done when its commit lands — not
a sweep at the end, which reconstructs a record rather than keeping one. Tick
whole tasks only: a half-executed task stays fully unticked, and a task
dropped or superseded mid-plan is annotated with that decision so an unticked
box always means *not done and not yet decided*. Where plans live outside the
repository they are not in the commit, so the tick is a separate deliberate
edit — that is exactly the case where the ledger rots if it is deferred.

**Artifact:** working code on the branch, tests green, and a plan whose
checkbox state matches what was executed.

**Gate:** all plan checkpoints reviewed; test suite passes; the plan's ticks
are current.

## Phase 5 — Verification & close-out *(engineer + AI)*

**Entry:** execution complete, tests green.

**Do:** walk the requirement tables (§4, §5) row by row and verify each
*shall* by its declared method — Test, Demonstration, Inspection, or
Analysis — including the day-0 standards cited in §7: documentation, code
quality, testing, logging, containerization, version control and plan
traceability, and the user interface where the project has one
(`STANDARDS.md` families DOC, CODE, TST, UI, LOG, CTR, VCS, PLN).
Record the result against each ID. Document any *should*
deviations. Then integrate — the route (merge into the default branch with
`--no-ff`, or open a pull request for review) is an explicit choice made with
the engineer, never assumed (`STANDARDS.md` VCS-006) — tag the merge point if
your team tags, and mark the sheet's status *Implemented*.

Reconcile the plan ledger before marking the sheet (`STANDARDS.md`
PLN-004): every task still unticked is either finished now or written up as a
documented deviation. A plan is not closed with unexplained gaps — an
unresolved box at close-out is the last cheap moment to find abandoned work.

Compare the plan's functions with the existing ones before integrating
(`STANDARDS.md` CODE-005): the functions the plan added or changed are
compared by docstring and by body with the rest of the codebase
(`tools/find_duplicates.py report --changed <range>`), and every pair the
report lists is merged or written into the verification record as
deliberate, with the reason. The report never fails a build; an unread
report is the failure. Separately, CI runs the comparison over the whole
tree on every pull request and fails while a reported pair has no line, with
its reason, in the repository's recorded-pairs file (`STANDARDS.md`
CODE-007); a pair the close-out report accepts is added there.

Confirm the fuzz tests (`STANDARDS.md` TST-004): every entry point that
reads input from outside the program — a file, a network payload, user text
— has a fuzz test that CI runs and that fails the build on a crash, and the
verification record lists those entry points, or states that the project has
none.

Use the program, where it has a user interface (`STANDARDS.md` family UI,
method in `CLICK-THROUGH.md`). Every control the plan added or changed is
pressed on the built program and its effect seen before the plan is closed
(UI-002). If the plan changes what a first-time user meets, and before any
release, a reviewer who has never seen the program is given real tasks and
the time and result of each goal is recorded (UI-001). Before a release,
every control of the program is inventoried and pressed (UI-003). A project
with no interface states that in the record. None of this runs in CI; a
person or an agent does it.

**Artifact:** verification record (a checked-off copy of the requirement
tables is enough), including the disposition of each reported duplicate
pair; merged code; plans reconciled. Where the record adds prose
— a *should* deviation, a note on how a row was demonstrated — it names the
requirement and states it (`STANDARDS.md` DOC-010): a deviation nobody can
read without the sheet is not a documented deviation.

**Gate:** every *shall* verified; the acceptance criteria in §9 demonstrably
hold; no plan carries an unexplained unticked task.

---

## Feature work on an existing system

Same loop, Feature mode: the sheet's **Target system** names what you're
changing, §8 records which existing behaviors must not change, and Phase 4
runs on a branch of the existing repo. Small features may compress Phases
2–3 into a single short spec-plan — but never skip Phase 0; the ten minutes
spent filling the sheet is what keeps a "small" feature from quietly growing.

## Revision discipline

The requirements sheet is a living document with a revision letter. When any
phase changes a requirement, update the sheet and bump the revision — the
sheet must always reflect what is actually being built, because Phase 5
verifies against the sheet, not against memory.
