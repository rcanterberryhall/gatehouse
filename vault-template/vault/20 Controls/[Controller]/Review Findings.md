---
type: review
controller: "[Controller]"
revision: "[export name and date]"
previous: "[previous export]"
reviewed: YYYY-MM-DD
status: open
tags:
  - review
---
# Review Findings

> **Re-checked against `[export]`.** Status tags: `OPEN`, `PARTIAL`, `FIXED` (in editor, next export), `CLOSED` (export date), `DEFERRED`, `WITHDRAWN`. Changes are summarized in [[Revision History]].

Read from the export only, no running controller. Each item says what the code does, why it matters, and a suggested check. Some may be deliberate; if so, record the reason and close it.

Severity: **A** blocks function or weakens a safety function · **B** wrong behavior or diagnostics · **C** cleanup.

<!-- This is the first, coarse pass. Once an item is understood it gets a
Bug Register entry with the full analysis and a figure; this list keeps the
status line and links there. -->

## A: functional / safety

- [ ] `OPEN` **RF-01 Title.** What, where, why it matters. *Check:* ...

## B: behavior / diagnostics

## C: cleanup

## Cross-reference

| RF | Bug Register |
|---|---|
| RF-01 | BUG-01 |
