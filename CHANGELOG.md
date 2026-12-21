# Changelog

All notable changes to gatehouse. Newest first, grouped under the version or
tag they shipped in — the changelog is updated in the same change set that
makes the change (DOC-009), and each `v0.x` tag is a landmark for tracing a
behavior back to when it entered (VCS-003).

## [0.6] - 2026-12-21

### Added
- **CODE-007 — the duplicate comparison runs in CI and gates on the
  disposition** (`STANDARDS.md`): the comparison runs over the whole source
  tree, and the build fails while a reported pair is not listed, with its
  reason, in a recorded-pairs file in the repository. The build fails on a
  missing disposition, never on similarity alone, and fails if any source
  file could not be compared. The close-out comparison of a plan's own
  functions (CODE-005) stays a report that is read.
- `tools/find_duplicates.py check` — the CI gate. It compares the whole
  tree on the lexical backend at the minimums stated in
  `duplicate-pairs.txt` and exits 1 for a reported pair with no entry, an
  entry with no reason, or an entry naming a function that does not exist;
  an entry whose pair is no longer reported is noted and left. A source file
  that could not be parsed is exit 2. `check --add` writes unrecorded pairs
  into the file with empty reasons. Functions are named by dotted name, with
  a repeated name numbered (`m.Box.width#2`).
- `duplicate-pairs.txt` for this repository's own `tools/`, and the check in
  CI.
- The recorded-pairs reader is fuzz tested with the other entry points
  (`tools/test_fuzz_tools.py`).

### Fixed
- `tools/find_duplicates.py` shows a character the console's encoding lacks
  as an escape, where printing it ended in a traceback, and no longer counts
  a folder named like a source file as a file it could not read.

### Changed
- `tools/find_duplicates.py` rounds a score to six decimal places before it
  is compared with a minimum, in `report` as in `check`, so a pair at a
  minimum is reported the same with and without numpy. A pair within half
  a millionth under a minimum can appear in a report where it did not
  before.

## [0.5] - 2026-12-21

### Added
- **UI-001 — a blind pass of the user interface** (`STANDARDS.md`): a
  project with a user interface is put through a blind pass before each
  release and after any plan that changes what a first-time user meets. The
  reviewer, a person or an agent, knows the user's trade, is given real
  tasks, and has not seen the program, its source, tests, plans or earlier
  reports. The record states the tasks, who or what drove, the time to each
  milestone and each goal's result as obvious, found, hard or failed.
- **UI-002 — new controls are pressed before a plan closes**
  (`STANDARDS.md`): every control a plan adds or changes is pressed on the
  built program and its effect seen; the reviewer may know the program.
- **UI-003 — a full sweep before a release** (`STANDARDS.md`): every
  pressable control is inventoried from the code, cross-checked against the
  running program, pressed, and its effect checked.
- `CLICK-THROUGH.md` — the method for the three passes: keeping a reviewer
  blind, giving real work, protecting the user's machine, the inventory for
  a sweep, reporting, and the pitfalls. The three requirements are
  procedures carried out by a person or an agent; none adds a tool or a CI
  step. They are placed in ROADMAP Phase 5, the intake template's standards
  row and the skill.

## [0.4] - 2026-12-18

### Added
- **TST-004 — code that reads outside input is fuzz tested in CI**
  (`STANDARDS.md`): every entry point that reads a file, a network payload,
  user-entered text or another program's output has a fuzz test that CI runs
  on every pull request and merge with a stated budget. A crash, an unhandled
  exception, a hang past a stated timeout or a memory-safety report fails the
  build; an input the code rejects with its own error is a pass. A project
  with no such entry point says so in its verification record.
- **TST-005 — a failing fuzz input is kept** (`STANDARDS.md`): every input a
  fuzz test fails on is committed as a regression case with the fix and
  replayed on every later run.
- **TST-006 — a longer scheduled fuzz run** (`STANDARDS.md`): a project
  should also run its fuzz tests on a schedule with a far larger budget than
  the pull-request run. All three are placed in the process: the fuzz test
  among the first plan's day-0 essentials in ROADMAP Phase 4, the entry-point
  check in Phase 5 and in the skill's guidance.
- `tools/test_fuzz_tools.py` — fuzz test for the two tools shipped here,
  and the worked example for Python. Hypothesis feeds generated file
  contents to the duplicate finder and the code-map generator through their
  public entry points, 200 payloads per test and 5 seconds per payload, and
  replays the regression corpus in `tools/fuzz_corpus/` on every run. Run in
  CI with Hypothesis pinned, in a job limited to 10 minutes.

### Fixed
- `tools/find_duplicates.py report --changed` no longer ends in a traceback
  when the range's diff holds bytes that are not UTF-8, such as a changed
  file in another encoding; those bytes are replaced when git's output is
  read.
- `tools/find_duplicates.py` skips, with a warning, a source file nested too
  deeply to parse or walk, where it used to end in a traceback, and reads a
  source file that starts with a byte-order mark, where it used to skip it.
- `tools/gen_code_map.py` exits 2 and names the file when a source file
  cannot be decoded, parsed or rendered, or a README or the code map cannot
  be read or written, where it used to end in a traceback.

### Changed
- `tools/gen_code_map.py` reads and writes READMEs and the code map as UTF-8
  on every platform, where it used the platform's default encoding, and
  decodes source files as Python does (UTF-8 unless the file declares an
  encoding, byte-order mark accepted). A README or code map generated by an
  earlier version on Windows holds its non-ASCII characters, the dash in
  every API bullet among them, in the system encoding; the tool now exits 2
  on such a file until it is re-saved as UTF-8. Those files already failed
  the `--check` run on a Linux CI runner.

## [0.3] - 2026-12-18

### Added
- **CODE-005 — duplicate functions are found by meaning before a plan
  closes** (`STANDARDS.md`): the functions a plan added or changed are
  compared with the project's existing functions, docstring against docstring
  and body against body, and each reported pair is merged or recorded in the
  verification record as a deliberate exception with its reason. The
  comparison is a report that is read, never a build gate, and runs on the
  project's own machines unless the sheet permits an outside service.
- **CODE-006 — look before writing a function** (`STANDARDS.md`): the
  existing functions should be queried by the behaviour intended before a new
  one is written. Both are placed in the process: the query in ROADMAP
  Phase 4, the report and its disposition in Phase 5 and in the skill's
  close-out guidance.
- `tools/find_duplicates.py` — reference implementation for Python. Reads
  functions with `ast` without importing them, compares docstrings and bodies
  separately, and reports each pair as a copy, the same job done two ways, or
  the same shape with a different purpose. `report` lists pairs, optionally
  limited to the functions a git range changed (`--changed`) and extended to
  other source trees such as a shared library (`--also`); `query` finds
  existing functions from a description. A dependency-free lexical backend,
  and a local embedding model backend through `fastembed`, imported only when
  chosen. Fixture test `tools/test_find_duplicates.py`, run in CI.

## [0.2] - 2026-08-23

### Added
- **DOC-010 — a cited requirement ID carries its meaning** (`STANDARDS.md`):
  an identifier cited in documentation shall be intelligible where it is
  cited — the sentence carrying it states, in at least a clause, what that
  identifier requires. A bare ID is permitted only where the surrounding
  sentence already conveys its substance. It binds design specs,
  implementation plans, READMEs, changelogs, verification records,
  commit-message bodies, and code comments or docstrings; the requirement
  sheet's own §4–§8 tables are one exception, since there the ID and its text
  share a row and the row *is* the definition; a **coverage manifest** — a
  plan's requirements header, a traceability matrix, a verification record's
  ID column — is the other, and may list IDs bare provided the body states
  each of them where it does that work. The manifest exception is void if the
  body never states them: a plan whose only mention of `REQ-F-012` is in its
  header has listed a token, not documented a requirement. Prompted by what the
  alternative costs: `REQ-N-002` names a requirement without stating one, so
  every bare citation charges each reader a lookup — and charges an AI
  assistant a tool call plus context it may not have, where the cheap
  alternative is guessing about a *shall*. Propagated to the intake sheet's
  *Note to the design assistant* (the line that had been teaching "cite
  requirement IDs" without teaching the gloss), §7 and §9; ROADMAP Phases 2,
  3 and 5; the README; and the gatehouse skill, so the rule applies while
  documents are being drafted and not only at Phase-5 inspection.
- **Plan execution & traceability family** (`STANDARDS.md` PLN-001…004):
  implementation-plan checkboxes are the execution ledger and shall be ticked
  as tasks complete — in the same change set where the plan lives in the repo,
  immediately alongside the commit where it does not. Whole tasks only (a
  partial task stays fully unticked, PLN-002); dropped or superseded tasks are
  annotated with the decision so an unticked box means *not done and not yet
  decided* (PLN-003); and the ledger is reconciled at Phase 5 before a sheet is
  marked *Implemented* (PLN-004). Prompted by an audit of 230 plan files across
  11 apps in which 10,403 checkboxes had been left almost entirely unticked
  despite the work having shipped — the record had to be rebuilt from commits,
  and abandoned work was indistinguishable from finished work until it was.
  ROADMAP Phases 3/4/5 updated to keep and reconcile the ledger; intake §7
  STD-001 row now cites the full family list.
- **Containerization standards family** (`STANDARDS.md` CTR-001…003): any
  project shipping a container image commits a `.gitattributes` from its first
  Dockerfile forcing LF on exec-critical files (`*.sh`, `Dockerfile`,
  entrypoints) so a Windows checkout can't corrupt a shebang to `#!/bin/sh\r`
  and kill the ENTRYPOINT with exit 255; vendored CRLF data/fixtures are
  excluded with `-text`, and binary assets are marked `binary`. Includes a
  canonical file and the re-materialize note for late adopters. Intake §7 note
  updated to list containerization among the day-0 families.
- **VCS-008** (`STANDARDS.md`): merged feature branches are retained as
  history, not deleted — the branch ref is a permanent landmark of which
  commits made up a feature.

### Changed
- **Gatehouse's own bare ID citations glossed**, so the repo that publishes
  DOC-010 — a cited identifier states what it requires — complies with it.
  Every offender was one of two shapes. *Enumerated ID lists*:
  `STANDARDS.md`'s "the first implementation plan establishes DOC-001,
  CODE-001, CODE-003, TST-001, and LOG-001" now says what each one
  establishes (README, type hints in CI, pinned format/lint gate, test runner
  in CI, structured logging). *Family shorthand*: `DOC/CODE/TST/LOG/CTR/VCS/PLN`
  in the intake sheet's §7 STD-001 row and `DOC/CODE/TST/LOG` in ROADMAP
  Phase 5 now spell out documentation, code quality, testing, logging,
  containerization, version control and plan traceability. The ROADMAP list
  was stale as well as bare — it had never picked up the containerization,
  version-control or plan-traceability families, so Phase 5 verification was
  pointing at four of the seven. Also glossed: the canonical `.gitattributes`
  intro and the `git check-attr` failure note in the CTR section, and three
  citations in `tools/README.md`.

### Added
- **`vault-template/`**: a project mental-map vault for brownfield controls code
  (from the P1304 track switch SSC review). Four layers (generated reference,
  orientation, registers, project), ID prefixes and status vocabulary, the
  "document, do not decide" and "attribute every finding" rules, one
  discrepancy register per project document, ladder figures between markers,
  and the generator contract another platform has to meet. README plus a
  ready-to-copy `vault/` skeleton with Obsidian templates and a starter
  canvas.

### Fixed
- **CTR-003's canonical `.gitattributes` was invalid git syntax and protected
  nothing.** The example printed `*.png *.jpg *.pdf *.ico   binary` on one
  line; git reads only the first token as the pattern and the rest as
  attribute names, and because `*.jpg`/`*.pdf`/`*.ico` are not valid attribute
  names it rejects the whole line — so **all four types, PNG included, came
  back `unspecified`**. The only signal was a `not a valid attribute name`
  warning during `git add`. Now one pattern per line, with the failure mode
  documented and a `git check-attr` verification step. CTR-003's Verify column
  now says to run `check-attr` rather than read the file, since a file that
  looks correct is exactly how this passed inspection.

## [0.1] - 2026-07-05

### Added
- **Branch-hygiene standards family** (`STANDARDS.md` VCS-001…007): one feature
  branch per feature, no direct commits to the default branch, `--no-ff`
  merges, lightweight `v0.x` milestone tags, verify the checked-out branch
  before merging, isolate parallel work, and make the merge-vs-PR integration
  route an explicit finish-time decision. VCS-007 adds: plan execution begins
  from a clean working tree.
- **Plan-execution preflight** (`ROADMAP.md` Phase 4): start from a clean tree
  and check each plan for staleness against the current design and code before
  writing.
- **Changelog standard** (`STANDARDS.md` DOC-009): every ongoing project keeps
  a `CHANGELOG.md`. This file is gatehouse eating its own dog food.

## 2026-07-05 — initial release

### Added
- `INTAKE-TEMPLATE.md` — URS-style requirements sheet (shall/should/may, IDs,
  T/D/I/A verification methods) to seed the design dialogue.
- `ROADMAP.md` — the six-phase process (Intake → Brainstorm → Design spec →
  Plans → Execution → Verification & close-out) with gates.
- `STANDARDS.md` — day-0 standards families: documentation (DOC), code
  quality (CODE), testing (TST) and logging (LOG).
- `tools/gen_code_map.py` — stdlib-only code-map generator (DOC-007/008
  reference implementation) with adoption notes.
- `examples/` — one filled New-Project sheet and one Feature sheet.
- `skill/` — optional Claude Code skill companion that finds the requirements
  sheet at project start and close-out.
- CI: pinned ruff gate and a generator fixture test. MIT license.
