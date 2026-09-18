# Changelog

All notable changes to gatehouse. Newest first; grouped by version/tag once
tags exist (per `STANDARDS.md` DOC-009 / VCS-003). Until then, by date.

## [Unreleased]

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

### Added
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
- `STANDARDS.md` — day-0 standards families DOC / CODE / TST / LOG.
- `tools/gen_code_map.py` — stdlib-only code-map generator (DOC-007/008
  reference implementation) with adoption notes.
- `examples/` — one filled New-Project sheet and one Feature sheet.
- `skill/` — optional Claude Code skill companion that finds the requirements
  sheet at project start and close-out.
- CI: pinned ruff gate and a generator fixture test. MIT license.
