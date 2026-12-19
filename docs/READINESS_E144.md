# E144 — Review-only comparator and qualification clarifications

Assigned by Claude after the owner-directed leadership handoff. No new
feature, provider behavior change, permission change or merge.

The technical comparator now treats TOKEN_LIMIT as an observed non-pass
when both technical reports have identical protocol, suite, backend and
generation settings. PASS to TOKEN_LIMIT counts as a regression, the reverse
as a gain, and TOKEN_LIMIT to TOKEN_LIMIT as unchanged failure. Domain and
aggregate counts preserve the exact case transitions. INCOMPLETE, errors,
identity mismatch and NOT_RUN are still incomparable; an incomplete
comparison still has null net delta and cannot claim no regression.

For v2 technical input reports, comparison output is versioned v3 because
its scoring semantics changed. Legacy v1/v1 comparisons keep their existing
schema and rules. This measures strict passes at the selected budget, not
intrinsic model quality or hardware equivalence.

PR #62 usability clarification: an Ollama owner supplies the exact full
model tag as listed by the runtime. PR #65 clarification: LM Studio's
existing local transport already refuses proxy and redirect handling.
The missing-completion-reason caveat from PR #64 is documented.

## Evidence

- Counter-proof on E143 code: both the corrected multi-case expectation
  and new mixed unknown case fail before the comparator correction.
- 21 focused comparator tests passed after the correction, one additional
  test and one corrected defect-encoding expectation. This covers matched
  settings, per-domain count, reverse gain, unchanged failure and partial
  comparison. No actual model execution.
- E143 exact head cf889ef: 789 executed, 785 passed and four skipped per
  OS. Full 1,566 vs 1,560 exact base, unchanged 65 failure/error identities
  and 81 skips. Run 50463214832.
- E144 hosted CI and peer review pending. Owner-only merge and real
  hardware acceptance remain separate.
