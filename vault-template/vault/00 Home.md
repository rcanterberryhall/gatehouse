---
type: moc
project: "[Project]"
tags:
  - moc
---
# [Project]

Home base for the project. Start here, follow links outward.

<!-- Keep this page short. It is the reading order, not a summary. Every note
below exists as a stub in this template; delete the ones the project does not
need rather than leaving empty pages. -->

## Orientation

- [[Project Overview]]: what this thing is, as far as the code tells us
- [[System Context]]: who talks to whom (supervisor, HMI, field devices, drives)
- [[Glossary]]: tag prefixes, device designations, acronyms, legacy terms
- [[Open Questions]]: things the code cannot answer, split into base-code questions and project inputs
- [[_References|Reference documents]]: one section-map note per project document

## Controls: `[Controller]`

Read in this order to build the mental model:

1. [[Controller Overview]]: hardware, tasks, the one-paragraph summary
2. [[Mental Map.canvas|Mental Map (canvas)]]: the whole program on one board
3. [[Scan and Data Flow]]: task skeleton, buffer copies, the standard / safety split
4. [[Mechanics]]: what the machine physically does; positions, actuators, sensors
5. [[Safety Chain]]: system responses, stop categories, safe torque off
6. [[Modes, Reset and Confirm]]: mode selection, power-up, fault reset, operator confirm
7. [[Sequences]]: the sequencers and state machines that move the machine
8. [[Supervisor Interface]] and [[HMI Interface]]
9. [[Review Findings]]: first-pass findings with status per export
10. [[Revision History]]: what changed between exports
11. [[Bug Register]]: every defect documented with location, impact and fix
12. [[Document Discrepancies]]: where each project document and the code disagree
13. [[Baseline Comparison]]: base project vs this project, origin of each finding

## Generated reference (re-run the tool on each new export)

- [[Controller Overview#Programs|Programs]], [[IO List]], [[Alarm Index Map]], [[Lint]], [[Program Dependency Graph]]
- Folders: `Programs/`, `Routines/`, `AOIs/`, `UDTs/`, `Modules/`, `Global Tags/`
- Tool: see [[Vault Tooling]]

## Project work

- [[Network Plan]]
- [[Safety Functions (as implemented)]]
- [[Test Coverage Map]]
- `Decisions/`, `Meetings/`, `RFIs/` (use the templates in `_templates/`)

## Dataview snippets

```dataview
TABLE class, task, scan_order FROM "20 Controls" WHERE type = "program" SORT task, scan_order
```

```dataview
LIST FROM "20 Controls" WHERE type = "aoi" AND used = false
```
