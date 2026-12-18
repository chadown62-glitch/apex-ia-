# E105: judge qualification

Date: 2026-12-18. Candidate APEX-RD-029, RD-032 and RD-047.

A judge is evaluated against independently supplied, frozen binary labels and
minimum positive/negative case counts for each domain. A plan fingerprint binds
the labels and thresholds. Maximum false-accept rate and minimum positive recall
use integer basis points (10,000 = 100%) to avoid floating-point rounding at
threshold boundaries. A missing prediction is unknown, never a successful
rejection. No domain can pass without complete observations and sufficient
positive and negative samples. A demonstrated failure blocks acceptance even
when other observations remain missing.

This is a deterministic assessment of provided scores, not an actual judge model,
a general quality guarantee or automatic promotion. The declared labels and
predictions need independent verification. Different domain requirements can be
specified before evaluating the judge; the plan digest changes with thresholds.

## Validation

Nine additional unit tests cover accepted and rejected cases, unknowns, sample
minimums, equality at boundaries, malformed input and plan fingerprint behavior.
Combined local test scope: 185 executed, 184 passed, 1 skipped (real Ollama unavailable); Python compilation passed. Readiness modules plus selected historical tests.
Full repository CI and the real target model have not been executed here.

See [engineering status](ENGINEERING_STATUS.md).
