# E125 — Descriptive judge-panel audit

Date: 2026-12-18. Candidate, not production-qualified.
Stacked on E124 (PR #44, `369ea56a28865cd4b5900382aabb6a2673925538`).

E105 already qualifies individual declared predictions on a frozen labelled
case set. E125 reuses that contract and compares two to eight explicitly
named reports on the same labels and requirements. For each pair and domain
it distinguishes agreement on a correct label, agreement on an incorrect
label, disagreement and incomplete observations. Agreement is not itself
accuracy; missing predictions are not agreement. Reports remain advisory.
No judge is invoked, ranked, routed, automatically selected or authorized
to act.

## Usage

Supply a UTF-8 JSON object with exactly these fields:

- `schema`: `apex.judge-panel-input.v1`.
- `labels`: array of existing `JudgeLabel` objects, independently annotated.
- `requirements`: array of existing frozen `JudgeRequirement` objects.
- `predictions`: mapping of two to eight declared judge labels to case-ID
  maps with Boolean or null (unknown) values.

```bash
python -m scripts.audit_judge_panel panel.json
```

The existing 64 KiB bounded JSON reader is used. Exit 0 means every supplied
report meets the declared, frozen individual requirements; 1 means at least
one fails or has insufficient evidence; 2 means invalid input. No output
allows execution, activation or promotion. Distinct names do not establish
independent model provenance or independent annotations.

## Evidence

Local selected regression: 180/180 tests passed, zero failures, errors or
skips. Added 13 new E125 tests (9 library and 4 CLI), and separately included
16 original E097/E105 judge tests that were not in E124's selected set.
The 16 historical judge tests also passed independently before modification.
Tests include shared incorrect agreement, disagreement, missing reports,
consistent ordering, domain separation, invalid predictions and bounded CLI.
No real model judges or independent annotation campaign was executed.

E124 hosted [run 50306573600](https://github.com/chadown62-glitch/apex-ia-/actions/runs/50306573600):
both focused jobs ran 562 tests, passed 561, skipped one. Full Linux discovery
1,333 candidate vs 1,325 exact base; both 31 failures, 34 errors, 78 skips,
identical sets of 65 failure/error identities. Full discovery remains red.
E125 hosted [run 50307109071](https://github.com/chadown62-glitch/apex-ia-/actions/runs/50307109071)
at code commit 2e42c123da10602475c45984a3fb0f742f86f330: both focused jobs
executed 575, passed 574, skipped one. Full Linux candidate ran 1,346
versus 1,333 exact base; both recorded 31 failures, 34 errors and 78 skips,
with exactly the same 65 failure/error identities. Target model acceptance
remains pending. Sandbox work is separate.

No production qualification, safety guarantee, inferred score improvement,
automatic execution or activation is asserted.
