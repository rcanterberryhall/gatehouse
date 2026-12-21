# Engineering Standards (Day-0)

Standing requirements that apply to **every** project started through
gatehouse, unless a sheet's §7 explicitly overrides them. They are written in
the same shall/should language as a requirements sheet so they can be
verified at Phase 5 like any other requirement — mostly by Inspection.

They are "day-0" standards deliberately: each one is cheap on day 0 and
expensive to bolt on later. The first implementation plan of any new project
establishes all of them before feature work starts.

A second purpose runs through the DOC clauses: **self-documenting structure
makes the codebase efficient for both people and the AI assistant.** An
assistant (or a new engineer) orients from the code map and package READMEs
instead of scanning source files — cheaper, faster, and more accurate — and
because the API maps are generated from docstrings and enforced in CI
(DOC-007/008), that orientation layer cannot silently rot the way
hand-maintained docs do. The same purpose governs how these documents refer
to *each other*: a cross-reference that is nothing but an identifier hands
the reader a lookup instead of a fact, so every ID cited in prose carries a
short statement of what it requires (DOC-010).

## Documentation — DOC

| ID | Requirement | Verify |
|---|---|---|
| DOC-001 | Every project shall have a `README.md` from its first commit covering: what the project is, how to run it, how to test it, and its configuration (env vars / settings table). | I |
| DOC-002 | Every public module, class, and function shall carry a docstring stating what it does, its arguments, and its return value (Google style recommended). | I |
| DOC-003 | Web/UI projects shall embed user-facing help in the UI itself (help page, tooltips, or inline text) — the README is for engineers, not users. | D |
| DOC-004 | Documentation shall be factual and behavior-describing; no aspirational or rhetorical filler. Docs are written to stand alone, not as diffs against prior versions. | I |
| DOC-005 | The README should stay current: any change that alters setup, configuration, or user-visible behavior updates it in the same change set. | I |
| DOC-006 | Every source package (each directory with an `__init__.py` or language equivalent) shall carry a one-line docstring stating its role, and its own `README.md` with a short hand-written header: purpose, key concepts, how it relates to other packages, and common pitfalls. | I |
| DOC-007 | Once the source tree has more than one package, the project shall maintain a **code map**: a top-level `docs/code_map.md` indexing every package and its role, and a per-package public-API section (signatures + docstring summaries) **auto-generated from the docstrings** into marker-delimited blocks of each package README. Docstrings are the single source; the map is derived, never hand-edited. | I |
| DOC-008 | The code-map generator shall be enforced automatically: run on pre-commit to regenerate, and run in CI in check mode so that documentation drift fails the build. | D |
| DOC-009 | Every ongoing project shall keep a changelog (e.g. a `CHANGELOG.md`) recording notable changes — features added, behavior changes, fixes — as they land, grouped under the version or tag they shipped in (VCS-003). It is updated in the same change set that makes the change, so the project's evolution is legible without reconstructing it from git history. | I |
| DOC-010 | An identifier cited in documentation — a requirement (`REQ-F-003`), constraint (`CON-002`), interface, open question, day-0 standard (`PLN-001`), or plan/task number — shall be **intelligible where it is cited**: the sentence carrying it states, in at least a clause, what that identifier requires. A bare identifier is permitted only where the surrounding sentence already conveys its substance. This binds every artifact that cites IDs — design specs, implementation plans, READMEs, changelogs, verification records, commit-message bodies, and code comments or docstrings — with two exceptions. The requirement sheet's own §4–§8 tables, where the ID and its text share a row and the row *is* the definition; and a **coverage manifest** — a plan's requirements header, a traceability matrix, a verification record's ID column — which may list IDs bare provided the document's body states each of those requirements where it does the work. | I |

A vendorable reference implementation of the derived code map and its CI
enforcement (DOC-007/008) for Python lives in
[`tools/gen_code_map.py`](tools/gen_code_map.py) (stdlib-only), with adoption
steps and a theoretical C++ mapping in [`tools/README.md`](tools/README.md).

### Citing identifiers — DOC-010

An identifier is a pointer, not a meaning. `REQ-F-003` *names* a requirement;
it does not *state* one. A bare citation charges its reader a lookup — open
the sheet, find the row, return, resume — and that cost is paid per citation,
by every reader, to recover something the writer had in hand while writing.

It falls hardest exactly where the traceability chain is most valuable:

- **A reader without the sheet** — reviewing a plan away from the repo,
  reading a commit message in a log, picking the project up a year later —
  cannot resolve the ID at all. The document does not stand alone (DOC-004),
  so for that reader it does not work.
- **An AI assistant** pays the lookup as a tool call and as context budget.
  Given `satisfies REQ-N-002` with no sheet in reach it must either fetch or
  guess, and a guess about a *shall* is how a binding requirement silently
  goes unmet.
- **The author, six months later.** A bare ID in your own spec is as opaque
  to you as to anyone else; the meaning you were relying on lived in working
  memory and is gone.

The fix costs a clause, not a paragraph. State what the requirement asks for,
then attach the ID as the label for what was just said:

```
OK   "...ticked as the task's commit lands (PLN-001)."
OK   "PLN-001 — plan checkboxes are ticked when the task commits — applies
      to every plan in this directory."
OK   "Two plans were superseded by the schema change and are annotated as
      such rather than left unticked (PLN-003)."

BAD  "...must satisfy PLN-001."
BAD  "See DOC-007 and CODE-003."
BAD  "Deviations from REQ-N-002 and REQ-N-004 are documented below."
```

Each BAD line is an instruction to go look something up, written by someone
who already knew the answer.

**Two exceptions.** The first is the requirement sheet's own §4–§8 tables.
There the ID and its text share a row — the row *is* the definition, and
glossing the ID inside it would be circular. The rule still holds elsewhere in
the same sheet, including its §9 Acceptance Criteria and its §1–§3 prose.

The second is a **coverage manifest**: a list whose whole purpose is to
enumerate which requirements a document covers — a plan's `**Requirements:**`
header, a traceability matrix, the ID column of a verification record. A
manifest is an index into the document, not a claim about any requirement, and
glossing it would duplicate the body it points at. So it may list IDs bare:

```
OK   **Requirements:** REQ-F-003, REQ-F-004, REQ-F-012, CON-005
     ...provided the plan below says, where it does that work, that chapter
     slots bind to a single procedure version (REQ-F-003), that rebinding
     records the prior version (REQ-F-004), and so on.
```

**The manifest exception is void if the body never states them.** A plan whose
only mention of `REQ-F-012` is in its header has not documented that
requirement anywhere — it has listed a token and moved on, which is the exact
failure DOC-010 exists to prevent. The manifest earns its shorthand by being
redundant with the body, never by replacing it.

**This is not a licence to pad.** Documentation stays factual and free of
rhetorical filler (DOC-004): the gloss is the requirement said plainly, not a
restatement of the sentence around it. Where a passage already says what the
requirement asks for, the ID rides along bare and the clause is satisfied.

## Code quality — CODE

| ID | Requirement | Verify |
|---|---|---|
| CODE-001 | Code shall carry type hints (or the language's equivalent) from the first commit, with a type checker (e.g., mypy/pyright) running in CI. | I |
| CODE-002 | Errors shall be captured and handled at system boundaries (API routes, file/network I/O, subprocess calls) — no silent excepts, no raw tracebacks to users. | I |
| CODE-003 | Code shall be auto-formatted and linted from the first commit, with the tool **pinned to an exact version** and both checks run in CI so a violation fails the build (Python: ruff covers both roles). An unpinned formatter drifts between environments and buries real changes in reformat noise. | D |
| CODE-004 | Each project shall declare the code-style standard for its language and follow it (Python: **PEP 8** for style, **PEP 257** for docstring conventions). The pinned toolchain (CODE-003) is the arbiter: where the formatter/linter and the written standard disagree, the tool's output wins — style questions are settled by the tool, never by review debate. | I |
| CODE-005 | Before a plan is closed (Phase 5), the functions it added or changed shall be compared with the project's existing functions for duplication **by meaning, not only by text**: docstring against docstring and body against body. Each pair the comparison reports is either merged, or recorded in the verification record as a deliberate exception with its reason. The comparison runs on the project's own machines; source is not sent to an outside service unless the sheet's §7 permits it. | I |
| CODE-006 | Before a new function is written, the existing functions should be queried by the behaviour intended, so that an existing function is used or extended instead of a second one being written. | I |
| CODE-007 | The duplicate comparison shall run in CI over the whole source tree, and the build shall fail while a reported pair has no recorded disposition: every reported pair is listed, with its reason, in a recorded-pairs file in the repository. The build fails on a missing disposition, never on similarity alone, and fails if any source file could not be compared. | D |

A vendorable reference implementation of the comparison and the query
(CODE-005/006) and of the CI check (CODE-007) for Python lives in
[`tools/find_duplicates.py`](tools/find_duplicates.py), whose `check` command
is the CI gate (CODE-007), with adoption steps in
[`tools/README.md`](tools/README.md).

### Duplicate functions — CODE-005, CODE-006, CODE-007

A codebase grows second copies of what it already has in two ways. Someone —
an engineer, or more often an AI assistant — writes a helper without knowing
one exists, because nothing was searched by what the code *does*. And the
same job gets done in two projects when it belongs in a library both use.

Text-based clone detection does not catch either. It finds code that was
copied and pasted; it does not find two functions that do the same job under
different names, with different variable names and a different order of
statements, which is what an independent second implementation looks like.

The docstrings required on every public function (DOC-002) make comparison by
meaning cheap: each one already states, in plain language, what its function
is for. So each function is compared twice — its docstring against the other
docstrings, its body against the other bodies — and the two results are read
together:

| Docstrings | Bodies | Reading |
|---|---|---|
| similar | similar | A copy. Merge it, or move it somewhere both callers can reach. |
| similar | different | The same job done two ways. The finding text-based tools never make. |
| different | similar | The same shape with a different purpose — or a docstring that no longer describes its code, which nothing else in these standards detects. |
| different | different | Unrelated. Not reported. |

**The requirement is on the disposition, never on similarity.** Similarity
is a judgment: two functions that add and remove a row are alike by
construction and are not duplicates. So no build fails because two functions
are alike. What is required is that every reported pair is merged or written
down as deliberate, with the reason. A pair dismissed in a sentence is a
satisfied requirement; a report nobody opened is not.

**At close-out it is a report that is read (CODE-005).** The comparison of
the functions a plan added or changed produces a list, and each pair's
disposition goes in the verification record. Nothing fails; reading it is
the requirement.

**In CI it is a gate on the disposition (CODE-007).** The comparison runs
over the whole tree on every pull request, and the build fails while a
reported pair is not listed, with its reason, in the recorded-pairs file.
Adding the line is enough to pass: the gate asks that someone looked, not
that they merged. It also fails when a source file could not be compared,
because a check that passes on part of the tree has checked nothing, and
when a recorded line names a function that no longer exists, so the file
does not fill with entries nobody can trace to code. The minimums the
comparison runs at are stated in the file, so changing one is a visible
edit.

**The gate is a floor, not the whole check.** CI runs the comparison that
needs no dependency, which finds shared vocabulary. A comparison by a
language model finds second implementations it misses, and a reader finds
ones neither reports; a pair found by reading is added to the file by hand.
The close-out report and the look-up before writing stay as they are.

**Adopting it late.** A project taking the check up after it has code runs
it once over the whole tree and works through what it lists, merging or
recording each pair, as its own piece of work. CI starts clean from there.

**Scope it to the change.** At close-out the comparison is limited to pairs
touching a function the plan added or changed, which keeps the list to what
the plan is answerable for. A project adopting this late runs it once over
the whole tree as a separate piece of work, not as part of closing an
unrelated plan.

**Other trees.** Where a project shares a library with others, including
that library's source in the comparison shows what should have been taken
from it, and what should move into it.

**Before writing, not only after (CODE-006).** The same index answers "does
something already do this?" from a sentence of description. Asked before a
function is written, it costs seconds; the report at close-out costs a merge.
An AI assistant asks it as a tool call before adding a helper.

## Testing — TST

| ID | Requirement | Verify |
|---|---|---|
| TST-001 | Every project shall have a test runner and CI executing it from the first PR/merge. A failing test fails the build. | D |
| TST-002 | Pure logic (parsers, validation rules, calculations, state machines) should be developed test-first; it is the code that is cheapest to test and most expensive to debug in place. | I |
| TST-003 | New features shall land with unit tests for their logic; bug fixes shall land with a test that reproduces the bug. | I |
| TST-004 | Every entry point that reads input from outside the program (a file, a network payload, user-entered text, another program's output) shall have a fuzz test that CI runs on every pull request and merge, for a stated time or example budget. A crash, an unhandled exception, a hang past a stated timeout, or a memory-safety report where the language has such a checker fails the build. A project with no such entry point states that in its verification record. | D |
| TST-005 | Every input on which a fuzz test fails shall be committed as a regression case in the same change set as the fix, and replayed on every later run. | I |
| TST-006 | A project should also run its fuzz tests on a schedule with a budget far larger than the pull-request run, since the pull-request budget is sized to keep the build fast. | I |

A worked example for Python lives in
[`tools/test_fuzz_tools.py`](tools/test_fuzz_tools.py), which fuzzes the two
tools shipped here, with adoption steps in
[`tools/README.md`](tools/README.md).

### Fuzz testing — TST-004, TST-005, TST-006

A unit test exercises the inputs its author thought of. The inputs that
break a program are mostly the ones nobody thought of: a file cut off half
way, bytes in the wrong encoding, a field nested a thousand levels deep.
Fuzz testing generates large numbers of random, malformed and unexpected
inputs, feeds them to the program, and watches for a crash, a hang, a memory
fault or a security failure.

**What is fuzzed.** An *entry point* is any function through which input the
program does not control arrives: a parser, a file importer, a request
handler, a command line that is given paths. A file on disk counts — the
program did not write it and cannot vouch for it. Code that only ever
receives values the program itself produced is not an entry point and needs
no fuzz test.

**What counts as failure.** An input the code rejects with its own error — a
message naming the file, a 400 response, a non-zero exit — is a pass:
rejecting bad input is correct behaviour. A traceback, a crash, a hang past
the stated timeout, or a memory-safety report is a failure. This is the rule
that errors are handled at system boundaries (CODE-002), checked by machine
across thousands of inputs instead of by reading the code.

**It is a gate.** The fuzz test runs in CI on every pull request and merge
with a stated budget — a number of examples or a length of time — and a
failure fails the build (TST-004). The budget is the project's to choose and
is sized to keep the build fast. The CI job carries a time limit as well: a
per-input deadline measured by the fuzzing engine sees a slow input but not
one that never returns.

**A failure is reproducible and stays found.** The run prints the input it
failed on. That input is committed to a regression corpus in the repository
together with the fix, and every later run replays the whole corpus before
generating anything new (TST-005) — the same discipline as a bug fix landing
with a test that reproduces the bug (TST-003). The corpus is marked `-text`
in `.gitattributes` so no line-ending policy rewrites its bytes (CTR-002).

**Longer runs find more (TST-006).** A few hundred examples per pull request
catch the shallow faults. A scheduled run with a budget of minutes or hours
reaches the ones that need many steps to construct, without slowing any
merge.

**Python reference.** Hypothesis, pinned to an exact version, runs inside
the existing test runner and shrinks a failing input to a small one. Atheris
is the choice where a native extension needs coverage-guided fuzzing.

**Verification.** TST-004 is verified by Demonstration: an input that breaks
an entry point is planted and the build is shown to fail, the same way a
lint violation is shown to fail the build (CODE-003). A fuzz step that has
never been seen to fail has not been shown to work.

## User interface — UI

These bind every project that has a user interface — desktop, web or
terminal. A project with none states that in its verification record.

They are procedures, not tooling. Nothing here runs in CI: a person or an
agent uses the built program and records what happened, and the requirement
is verified by **Demonstration** from that record.

| ID | Requirement | Verify |
|---|---|---|
| UI-001 | A project with a user interface shall be put through a blind pass before each release and after any plan that changes what a first-time user meets. The reviewer, a person or an agent, knows the user's trade and is given real tasks in the user's words, and has not seen the program, its source, its tests, its plans or any earlier report. The verification record states the tasks, who or what drove, the time to each milestone, and each goal's result as obvious, found, hard or failed. | D |
| UI-002 | Every control a plan adds or changes shall be pressed on the built program, and its effect seen, before the plan is closed. The reviewer may know the program. "No error" is not a result: the record states for each control whether it worked, refused with a correct reason, did nothing, or did something else. | D |
| UI-003 | Before each release, every pressable control of the program shall be inventoried and pressed on the built program, and its effect checked. The inventory is derived from the code and cross-checked against the running program, so that controls built at run time are not missed. The record states for each control whether it worked, refused with a correct reason, did nothing, raised an error, did something else, or was not reached. | D |

The method for all three — how a reviewer is kept blind, what tasks to give,
how the user's machine is protected, how a run is reported — is in
[`CLICK-THROUGH.md`](CLICK-THROUGH.md). The guide is advice; the three rows
are the requirements.

### Using the program — UI-001, UI-002, UI-003

A program can pass every unit test, every review and every gate while a
first-time user cannot finish a basic task, a button does nothing, and text
is unreadable on screen. Tests check what their author thought to check, in
an environment that is not the user's screen. The only way to learn what the
user meets is to use the built program.

The three passes find different things, and none replaces another:

| Pass | Who drives | Finds | Misses |
|---|---|---|---|
| Blind pass (UI-001) | A reviewer who knows the user's trade and has never seen the program | Dead ends, missing capabilities, wording nobody outside the team understands, how long a first task really takes | Controls the tasks never lead to |
| Click-through of new controls (UI-002) | A reviewer given the plan's list of what it added or changed | Whether the plan's own features work on the built program | Everything outside the list, and whatever a knowledgeable driver steps around without noticing |
| Full sweep (UI-003) | An inventory of every pressable control, each one pressed | Controls that do nothing, refuse silently, or do something other than their label | Whether anyone can find or understand them |

**Blind means blind (UI-001).** A reviewer who has read the source, the
plans or an earlier report knows where to look, and finishes the task
without meeting the faults a newcomer meets. The same reviewer cannot be
blind twice: each blind pass uses a reviewer that has not seen the program.
A person and an agent are equally acceptable; the record says which.

**New controls are pressed before the plan closes (UI-002).** This pass need
not be blind — its question is whether what the plan built works, not whether
it can be found. It is part of finishing the plan, alongside the plan ledger
and the duplicate report.

**A release is preceded by the whole program (UI-003).** A plan's
click-through covers what that plan touched. Controls no recent plan touched
break too, through a change beside them, and only an inventory of every
control finds one that nobody was looking at.

**What is found is a defect like any other.** A fault seen on screen that the
test suite did not catch is fixed with a test that reproduces it, the rule
for every bug fix (TST-003). The fix is rebuilt and looked at on screen
again before it is called done.

## Logging & observability — LOG

| ID | Requirement | Verify |
|---|---|---|
| LOG-001 | Every project shall use structured logging from the first commit — leveled, timestamped, and consistent — never bare `print`. | I |
| LOG-002 | Data-processing projects shall record provenance: what input produced each output, so any result can be traced back to its source. | I |
| LOG-003 | Findings, errors, and warnings produced by processing should be captured as data (queryable records), not only as log lines. | I |

## Containerization & portability — CTR

A container image is built from a checkout, and a checkout is platform-specific.
The most common way a working Linux image fails on someone else's machine is
line-ending corruption: git's Windows default (`core.autocrlf=true`) rewrites
text files to CRLF on checkout, and a shell script that reaches the container's
kernel as `#!/bin/sh\r` cannot exec its interpreter — the ENTRYPOINT dies with
exit code 255. This is cheap to prevent on day 0 (one committed file) and
painful to diagnose after the fact.

| ID | Requirement | Verify |
|---|---|---|
| CTR-001 | Any project that ships a container image shall commit a `.gitattributes` from its first Dockerfile that forces LF on every file executed inside the image — shell scripts (`*.sh`), the `Dockerfile`, and any entrypoint — so a Windows checkout cannot rewrite a script's shebang to `#!/bin/sh\r` and kill the ENTRYPOINT with exit code 255. A blanket `* text=auto eol=lf` default with explicit `eol=lf` on the exec-critical patterns satisfies this. | I |
| CTR-002 | Vendored data, reference libraries, or test fixtures that intentionally ship with CRLF or mixed line endings shall be excluded from normalization (`-text` on their paths) so the line-ending policy never rewrites their bytes — which would otherwise dirty the working tree after a re-checkout and break byte-compared fixtures. | I |
| CTR-003 | Binary assets (images, PDFs, office documents, archives, model files) shall be marked `binary` so no normalization can ever touch them, rather than relying solely on git's text/binary auto-detection. Verified by running `git check-attr binary -- <sample of each type>` and confirming every one reports `binary: set` — **not** by reading the `.gitattributes` file, which can look correct while git has rejected the line (see below). | I |

A canonical `.gitattributes` satisfying all three — LF forced on the files
executed inside the image (CTR-001), vendored CRLF data left unnormalized
(CTR-002), and binary assets marked `binary` (CTR-003):

```gitattributes
* text=auto eol=lf

*.sh            text eol=lf
Dockerfile      text eol=lf
*.dockerfile    text eol=lf

# One pattern per line. Git reads only the first whitespace-separated token
# on a line as the pattern and every token after it as an attribute name, so
# a multi-pattern line like `*.png *.jpg *.pdf binary` is rejected whole —
# see the note below.
*.png                     binary
*.jpg                     binary
*.jpeg                    binary
*.gif                     binary
*.pdf                     binary
*.ico                     binary
*.woff2                   binary

# vendored/reference data that ships with CRLF on purpose:
path/to/vendored/**       -text
```

**One pattern per line — a multi-pattern line silently protects nothing.**
Git treats only the first token as the pattern and the rest as attribute
names, so `*.png *.jpg *.pdf *.ico   binary` makes `*.jpg`, `*.pdf`, and
`*.ico` *attribute names* applied to the pattern `*.png`. Because those names
are invalid, git rejects the line entirely: **every one of the four types,
including PNG, comes back `unspecified`.** The only signal is a warning
printed during `git add`/`git status`:

```
*.jpg is not a valid attribute name: .gitattributes:3
```

Verify rather than assume — the attributes are only real if git says so:

```bash
$ git check-attr binary -- a.png a.jpg a.pdf a.ico
a.png: binary: set
a.jpg: binary: set
a.pdf: binary: set
a.ico: binary: set
```

Any `unspecified` in that output means that file type is not marked
`binary`, so CTR-003 is unmet for it.

Note for existing projects adopting this later: `.gitattributes` only governs
future checkouts, so a working tree already checked out with CRLF will not fix
itself. After committing the file, re-materialize once — `git rm --cached -r .`
then `git reset --hard` — and rebuild the image with `--no-cache` so no layer
cached from the CRLF copy survives.

## Version control & branch hygiene — VCS

History is a verification artifact: Phase 5 traces a behavior back to the
commit that introduced it, so the way branches and merges are kept directly
governs how traceable the project is. These are standing practices, confirmed
by **Inspection of the git history** rather than by a CI gate.

| ID | Requirement | Verify |
|---|---|---|
| VCS-001 | Every feature shall be developed on its own dedicated branch (e.g. `feat/<topic>`) — one branch per feature; nothing is committed directly to the default branch. The default branch only ever advances by merge. | I |
| VCS-002 | A branch shall merge back with `--no-ff`, so the slice stays an identifiable unit in history (a merge commit) rather than being flattened into the mainline. | I |
| VCS-003 | Meaningful checkpoints — a feature merge, a milestone — should be marked with a lightweight `v0.x` tag so any behavior can be traced to when it entered. This is code pedigree, not release management: landmarks, not strict semver. | I |
| VCS-004 | Before any merge or commit intended for the default branch, the currently checked-out branch shall be confirmed (e.g. `git branch --show-current`) — a shared working root may be sitting on another task's branch. After the merge, the result shall be sanity-checked (the default branch's tree matches the merged tip) before it is relied on. | I |
| VCS-005 | Independent or parallel work streams should be isolated in separate branches or worktrees, so unrelated changes never combine in one commit or an accidental merge. | I |
| VCS-006 | When a feature is finished, its integration route — merge into the default branch, or open a pull request for review — shall be an explicit decision put to the engineer, never assumed. The branch is not silently merged. | I |
| VCS-007 | Execution of a plan shall begin from a clean working tree. If uncommitted work is present when execution is about to start, it is surfaced to the engineer for direction (commit, stash, or discard) before any new work is written — new work never silently layers onto unrelated uncommitted changes. | I |
| VCS-008 | Merged feature branches shall be retained as history, not deleted. The branch ref is a permanent, human-readable landmark of exactly which commits made up a feature; together with the `--no-ff` merge (VCS-002) and any milestone tag (VCS-003) it keeps the project's pedigree navigable. | I |

## Plan execution & traceability — PLN

An implementation plan's checkboxes are the execution ledger: the record of
which tasks actually ran. That record is only worth reading if it is kept
while the work happens. Nothing in the toolchain writes back to a plan file,
so these are engineer/assistant discipline, confirmed by **Inspection of the
plan files against the history**.

| ID | Requirement | Verify |
|---|---|---|
| PLN-001 | A plan's task checkbox shall be ticked when that task's work is committed — in the same change set if the plan lives in the repository, or immediately alongside that commit if it lives outside it. Ticking is part of finishing the task, never a retrospective sweep at the end: a ledger reconstructed afterwards records what someone remembers, not what happened. | I |
| PLN-002 | A task shall be ticked only when the whole task is complete, including its own verification and commit steps. A partially-executed task stays **fully unticked** — ticking a subset of steps to show progress makes a half-done task indistinguishable from a finished one at a glance. | I |
| PLN-003 | A task that is deliberately dropped, deferred, or superseded shall be annotated in the plan with that decision and its reason, rather than left silently unticked. An unticked box shall mean exactly one thing: **not done, and not yet decided**. | I |
| PLN-004 | At close-out (Phase 5) the plan's checkbox state shall be reconciled against what actually shipped, before the sheet is marked *Implemented*. Every remaining unticked task is either completed or recorded as a documented deviation — a plan is not closed with unexplained gaps. | I |

**The failure mode these exist to prevent.** Unticked boxes cost nothing
individually and everything in aggregate: once a directory of plans is
uniformly unticked, the boxes carry no information at all, and the only way
to learn what shipped is to re-derive it from commits, tags and the code —
which is expensive, and which nobody does at the moment they need the answer.
Abandoned work then becomes indistinguishable from finished work. The
reconciliation is far cheaper as four seconds per task during execution than
as an audit afterwards.

## How these enter a project

1. The intake sheet's **§7 Applicable Standards & Codes** cites this document
   by default. Delete the row only with a reason — that deletion is itself a
   documented *should*-deviation.
2. **Phase 4** (ROADMAP.md): the first implementation plan establishes the
   essentials before any feature work — a README covering what/run/test/config
   (DOC-001), type hints with a type checker in CI (CODE-001), a
   version-pinned formatter and linter gate (CODE-003), a test runner in CI
   (TST-001), a fuzz test in CI for each entry point that reads outside
   input (TST-004), the duplicate comparison in CI with its recorded-pairs
   file (CODE-007), and structured logging (LOG-001).
3. **Phase 4** (ROADMAP.md): PLN-001…003 run continuously through
   execution — the plan is ticked as it is executed, not after.
4. **Phase 4**: before a new function is written, the existing functions
   are queried by the behaviour intended (CODE-006).
5. **Phases 2–5**: DOC-010 governs every document the process produces —
   design spec, implementation plans, verification record, changelog, commit
   messages — so each requirement ID they cite arrives with a short statement
   of what that requirement asks for.
6. **Phase 5**: these IDs are verified alongside the sheet's own
   requirements, by the method listed; the functions the plan added or
   changed are compared with the existing ones and every reported pair is
   merged or recorded as deliberate (CODE-005); each entry point that reads
   outside input is confirmed to have its fuzz test, or the record states
   the project has none (TST-004); every control the plan added or changed
   is pressed on the built program (UI-002); and the plan ledger is
   reconciled (PLN-004) before the sheet is marked *Implemented*.
7. **Before a release**, and after any plan that changes what a first-time
   user meets, a project with a user interface is put through a blind pass
   (UI-001); before a release every control of the program is pressed and
   its effect checked (UI-003).
