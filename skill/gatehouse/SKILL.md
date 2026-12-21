---
name: gatehouse
description: Use when starting, designing, planning, or finishing (wrapping up, merging, closing out) work on a project or feature — especially one that has, or should have, a requirements sheet (*-requirements.md) in the team's design-docs location or was started through the gatehouse intake process.
---

# gatehouse

## Overview

The gatehouse repo (github.com/rcanterberryhall/gatehouse — your team will
have a clone or fork) is the single source of truth for the project-intake
process (requirements sheet → brainstorm → spec → plans → execution →
verification). This skill does not restate it. Its one job: make sure the
requirements sheet gets **found** at the two moments it is routinely missed.

## The rule: look for the sheet first

At BOTH of these moments, before anything else:

1. **Starting** design/planning work on an app or feature
2. **Finishing** it (user says wrap up / merge / close out / done)

check the team's design-docs location for `*requirements*.md` — e.g. a
sibling `<app>-plans/` directory, the repo's `docs/`, wherever this team
keeps design documents.

- **Sheet exists** → read it fully and follow its "Note to the design
  assistant". Never re-ask what it answers; never draft a new sheet when
  one exists.
- **No sheet, new project** → offer the gatehouse `INTAKE-TEMPLATE.md`
  before brainstorming.
- Process phases and gates: gatehouse `ROADMAP.md`. Day-0 standards:
  gatehouse `STANDARDS.md` (the sheet's STD-001 row pulls these in).

## Close-out gate (Phase 5)

Sheet-traced work is not done at green tests. Before merge: walk the
sheet's §4/§5 requirement tables row by row, verify each *shall* by its
declared method (T/D/I/A), report per-ID results, and document any *should*
deviations. **Demonstration and Inspection rows are structurally invisible
to a passing unit-test suite.**

| Excuse | Reality |
|---|---|
| "Tests are green — wrap it up" | The suite cannot verify D/I rows. The walk takes minutes. |
| "The user didn't mention a sheet" | Users never re-mention it at close-out. Finding it is your job. |
| "I'll draft a fresh requirements sheet" | Check the design-docs location first — a duplicate discards the engineer's recorded answers. |

## Duplicate functions (Phase 4 look-up, Phase 5 report)

Before writing a new function, query the existing ones by what it is meant
to do, and use or extend what is found (gatehouse `STANDARDS.md` CODE-006).
Where the project has vendored `find_duplicates.py`:
`python tools/find_duplicates.py query --src-root <src> "<what it does>"`.

At close-out, compare the functions the plan added or changed with the
existing ones, by docstring and by body, and dispose of every reported pair:
merge it, or record it in the verification record as deliberate with the
reason (CODE-005). `python tools/find_duplicates.py report --src-root <src>
--changed <base>...HEAD`. The report is not a gate and never fails; reading
it is the requirement.

CI also runs the comparison over the whole tree and fails while a reported
pair has no line, with its reason, in `duplicate-pairs.txt` (CODE-007).
When it fails, merge the pair or add the line it prints and write the
reason; do not raise the minimums to make it pass.

| Excuse | Reality |
|---|---|
| "I'll just write the helper, it's five lines" | Five lines that already exist under another name. The query takes seconds. |
| "The report is all add/remove siblings" | Then each is dismissed in a line. The pair that is not a sibling is why it was run. |
| "Tests pass, so nothing is duplicated" | A second implementation passes its tests too. No test finds it. |

## Fuzz tests (Phase 4 first plan, Phase 5 check)

Every entry point that reads input from outside the program — a file, a
network payload, user-entered text, another program's output — has a fuzz
test that CI runs on every pull request and merge, and a crash, unhandled
exception or hang fails the build (gatehouse `STANDARDS.md` TST-004). The
first plan sets this up with the other day-0 essentials. An input the code
rejects with its own error is a pass; a traceback is a failure.

Every input a fuzz test fails on is committed as a regression case with the
fix and replayed on every later run (TST-005). At close-out, list the entry
points and their fuzz tests in the verification record, or state that the
project has none.

| Excuse | Reality |
|---|---|
| "It only reads our own files" | A file on disk is outside input; the tool does not control what is in it. |
| "The fuzz run is slow" | The pull-request budget is yours to set; the rule is that it runs and fails the build. |

## User interface (plan close-out, before a release)

Where the project has a user interface, it is tested by using the built
program, by a person or an agent. Nothing here runs in CI.

- Before a plan is closed, press every control it added or changed and see
  the effect (gatehouse `STANDARDS.md` UI-002).
- After a plan that changes what a first-time user meets, and before any
  release, run a blind pass: a reviewer who has never seen the program, its
  source, tests, plans or earlier reports is given real tasks in the user's
  words, and the time and result of each goal is recorded (UI-001). Dispatch
  a fresh agent for it, or ask a person; a reviewer that has seen the
  program is no longer blind.
- Before a release, inventory every control and press each one (UI-003).

The method is in gatehouse `CLICK-THROUGH.md`.

| Excuse | Reality |
|---|---|
| "The tests cover the dialog" | Tests run where fonts, focus and window activation differ from the screen. The fault is seen on screen or not at all. |
| "I know the program, I'll do the blind pass" | Then it is not blind. You will step around what a newcomer falls into. |
| "It did not raise an error" | No error is not a result. State what the control did. |

## Plan ledger (Phase 4 continuous, Phase 5 gate)

Tick a plan's task boxes **as you execute it** — when the task's commit
lands, not in a sweep at the end (gatehouse `STANDARDS.md` PLN-001…003).
Whole tasks only: a half-done task stays fully unticked, and a task dropped
or superseded mid-plan gets annotated with that decision. Where plans live
outside the repository the tick is a separate deliberate edit, which is
exactly where the ledger rots if deferred.

At close-out, reconcile it (PLN-004): every unticked task is either finished
now or written up as a documented deviation. Plans are not closed with
unexplained gaps.

| Excuse | Reality |
|---|---|
| "I'll tick them all at the end" | The end never comes, and by then you are reconstructing a record instead of keeping one. |
| "The plan file isn't in the commit" | That is the reason it gets skipped, not a reason it may be. Tick it alongside the commit. |
| "Most of the task is done — tick it" | PLN-002: partial stays unticked. A half-done task that looks finished is worse than one that looks untouched. |

## Citing requirement IDs — say what they mean (every phase)

Every document you write that cites an identifier — design spec, plan,
README, changelog, verification record, commit message, code comment —
states what that identifier requires **in the same sentence** (gatehouse
`STANDARDS.md` DOC-010: a cited ID is intelligible where it is cited, never
a bare pointer the reader has to go resolve).

- Write "the queue drains oldest-first (REQ-F-007)", not "per REQ-F-007".
- A bare ID is fine only where the sentence already carries its substance —
  "plan checkboxes are ticked as each task's commit lands (PLN-001)".
- Two exceptions. The requirement sheet's own §4–§8 tables, where the ID and
  its text share a row and the row *is* the definition; and a **coverage
  manifest** — a plan's `**Requirements:**` header, a traceability matrix, a
  verification record's ID column — which may list IDs bare *provided the
  body states each of them where it does that work*. A plan whose only
  mention of `REQ-F-012` is in its header has documented nothing.

| Excuse | Reality |
|---|---|
| "The ID is right there in the sheet" | Not for the reader of *this* document, who is in a plan, a log, or a diff. The lookup costs them more than the clause costs you. |
| "I'd just be repeating myself" | You state the requirement once per document, not once per project. That is what lets each document stand alone. |
| "It's only a commit message" | Commit messages are read years later by someone with no sheet and no session context. That reader is who DOC-010 exists for. |
| "I know what it means" | You are not the reader it fails. You had the sheet in context; the next person has a bare five-character token. |
