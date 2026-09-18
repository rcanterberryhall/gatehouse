---
type: tooling
---
# Vault Tooling

<!-- Describe the project's generator and figure tool here: how to run them,
what they overwrite, what they produce. The contract below is what any
implementation has to meet so the notes above it keep working. The Rockwell
L5X implementation (l5x_to_vault.py, ladder_figures.py, the ladder renderer
in hexcaliper-commons) is the reference. -->

## Re-run on a new revision

```bash
python3 "_tools/<generator>" path/to/export "20 Controls/[Controller]"
```

## What it overwrites

Only these folders inside the controller folder: `Programs/`, `Routines/`, `AOIs/`, `UDTs/`, `Modules/`, `Global Tags/`, `Generated/`. Hand-written notes next to them are never touched. **Do not hand-edit generated notes**; put commentary in a hand-written note and link to the generated one.

## Generator contract

| Output | Built from |
|---|---|
| One note per program | routines with call tree, program tags, cross-program references, global members read and written |
| One note per routine | rung comments as headings, rung text in code blocks, links to AOIs, programs, globals, modules |
| One note per AOI | parameters, local tags, where called, nested usage, full logic |
| One note per UDT | members with links to nested types, containers, tags of that type |
| One note per module | catalog, address, parent / children, mapped alias points and where used |
| One note per non-alias global tag | member-level "who writes / who reads" table |
| `Generated/IO List` | every alias tag grouped by physical module, plus I/O-looking base tags |
| `Generated/Alarm Index Map` | every alarm slot, source rung, trigger, duplicates |
| `Generated/Lint` | uncalled routines, duplicate coils, read-never-written members, unused AOIs / UDTs / aliases |
| `Generated/Program Dependency Graph` | graph of cross-program tag references |
| One note per task | scan order |

Known traps the generator must handle: bit-overlay members that write their host word, writes through alias tags into global structures, safety-class tags that a standard task cannot write, tags mapped between classes.

## Ladder figures

A figure tool draws the rungs behind each register entry as SVG with the operands of interest highlighted, and replaces what sits between `<!-- ladder:begin -->` and `<!-- ladder:end -->` on every run. Write commentary outside the markers. A `TARGETS` table in the tool lists, per entry, the program, routine, rung numbers, operands to highlight and the "reading the figure" paragraph.

## Diffing revisions

Keep the vault in git. After re-running, `git diff -- "20 Controls/[Controller]/Generated/Lint.md"` shows which findings closed or appeared, and `git diff --stat -- "20 Controls/[Controller]/Routines"` shows which routines changed.

## Known limits
