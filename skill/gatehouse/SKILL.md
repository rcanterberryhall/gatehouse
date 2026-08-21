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
