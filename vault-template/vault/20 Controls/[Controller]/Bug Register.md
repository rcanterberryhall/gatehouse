---
type: bug-register
controller: "[Controller]"
code_under_review: "[export name and date]"
baseline: "[base project export]"
date: YYYY-MM-DD
tags:
  - review
  - bugs
---
# Bug Register

Documentation only: what the code does, where, and why it is wrong. No design decisions are recorded here. Rung numbers refer to `[export]`. Status notes and discussion live in [[Review Findings]]. Conflicts with the project documents are in [[Document Discrepancies]].

**Origin column.** Compared against the base project (`[base project export]`). **Base**: identical logic in the base project, carried into this one. **Adaptation**: introduced or left unfinished when the base was ported to this hardware. Evidence per item: [[Baseline Comparison]].

**Type.** `Bug`: the code does not do what it plainly intends. `Design`: works as written but a safety or integration concern. `Interface`: correct by design, but depends on configuration outside this code that must be done per machine. `Cleanup`: no functional effect.

## Summary

| ID | Type | Sev | Title | Origin |
|---|---|---|---|---|
| BUG-01 | Bug | B | | |
| DES-01 | Design | A | | |

## BUG-01 Title
- **Location:** [[Program.Routine]] rung N
- **Observed:** what the code does, quoted operands.
- **Expected:** what it plainly intends.
- **Impact:** what a user or the supervisor sees.
- **Suggested fix:** the smallest change that makes Observed match Expected.
- **Origin:** Base / Adaptation, with the evidence.

<!-- ladder:begin -->
**Ladder** (export; red = operand this entry is about; [[Vault Tooling#Ladder figures|how drawn]]):

![[Ladder BUG-01.svg]]

*Reading the figure:* one paragraph: what the rung does, which operand is highlighted and why it matters.
<!-- ladder:end -->

## DES-01 Title
- **Location:**
- **Observed:**
- **Concern:**
- **Options:** (listed, not chosen; the choice is a DEC-)

## Re-evaluation for platform quirks
<!-- After the first pass, re-read every item asking whether the platform
makes it a non-issue (bit overlays on a host member, AOI seal-in behavior,
prescan effects). Withdraw what does not survive, with the reason. -->

| ID | Quirk considered | Verdict |
|---|---|---|
| | | |

## Author notes in the code
<!-- Rung comments where the original author anticipated a finding. Quote
them; they are evidence of intent. -->

## Cross-reference

| Bug | RF |
|---|---|
| BUG-01 | RF-01 |
