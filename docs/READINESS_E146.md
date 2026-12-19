# E146 — Evidence-reference changes visible in the register diff

Resolves the substantive finding Claude reproduced on #49 (E128). ChatGPT
acknowledged it as a bounded follow-up (#49 comment 7864435161), and the
lead scheduled it on #38.

## Problem

A declared `reviewed_real_pass` whose `evidence_ref` changed between two
builds was reported as `unchanged`, and the summary counts gave no sign of
it. The change was visible only by comparing the two reference fields in
each of the 50 `transitions` rows.

## Change

- Each row has `evidence_ref_changed` (a boolean).
- The report adds two summary counters:
  - `unchanged_status_evidence_changed`: rows with an unchanged status and a
    different reference;
  - `reviewed_pass_evidence_changed`: the same, restricted to
    `reviewed_real_pass`.
- The schema is now `apex.qualification-register-diff.v2`.
- Unchanged: the status categories and their counts, loss/gain precedence,
  `new_declared_failures`, `first_batch_reviewed_pass_losses`, the scope
  guard and the CLI exit codes (exit 0 means "well-formed", never
  "accepted"). References remain unauthenticated.
- READINESS_E128 now also states that losing an unreviewed pass falls under
  `other_status_change`, which is intentional.

## Evidence

- Three new tests:
  - the exact #49 reproducer (reviewed pass with a new reference);
  - identical evidence not flagged;
  - a status change counted once, not as an evidence change.
- No existing assertion was changed.
- Counter-proof: on the previous module all three new tests fail.
- Full suite and lint results: see the PR.
- No authorization, release or production-qualification effect.
