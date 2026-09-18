---
type: discrepancy-register
controller: "[Controller]"
document: "[[Document]] (number, revision, status)"
code: "[export name and date]"
date: YYYY-MM-DD
tags:
  - review
---
# [Document] Discrepancies

Where [[Document]] and the PLC code disagree, plus places where the document contradicts itself. Documentation only: no decision on which side is right unless noted.

<!-- One register per document. Prefix IDs by document: TD- theory of
operations, DD- drawing, and so on. Copy this note per document. -->

**Kind.** `Code ≠ Doc`: behavior differs. `Doc only`: the document describes something the code does not have. `Code only`: code does something the document does not describe. `Doc internal`: the document contradicts itself. `Naming`: labels differ, behavior the same.

**Likely fix.** `Doc`: document text is probably stale. `Code`: code probably should change. `Confirm`: needs a project decision. `Closed`: settled, with the source.

## Summary

| ID | Kind | Sev | Topic | Document | Code / vault | Likely fix |
|---|---|---|---|---|---|---|
| XD-01 | | | | § | | |

## XD-01 Topic
- **Document:** what it says, section.
- **Code:** what it does, rung.
- **Concern / note:**
