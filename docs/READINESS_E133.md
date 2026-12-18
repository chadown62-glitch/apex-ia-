# E133 — Strict paired technical benchmark comparison

## Purpose

Compare two fixed E132 technical benchmark reports while retaining per-case
and per-domain changes even if the total pass count is unchanged. This is
descriptive evidence, not an authenticated or held-out model evaluation.

## Usage (from repository root)

Generate reports from the same public technical suite under identical
declared runtime settings, then run:

```sh
python -m scripts.compare_technical_acceptance reference.json candidate.json
```

The comparator requires the exact current frozen suite fingerprint, both
complete ordered case lists (including NOT_RUN rows), consistent summary
and domain counts, same backend and generation settings. It validates
status transitions and elapsed-time shape. Different explicitly identified
models may be compared; same model labels may also represent different
caller-declared runs. Build, model weight identity and hardware equivalence
are not attested by these reports.

For each of 16 cases the category is unchanged_pass, unchanged_fail,
gain (FAIL to PASS), regression (PASS to FAIL), or incomparable (any ERROR,
MODEL_MISMATCH or NOT_RUN). Unknown pairs are never assigned a score.
Net pass delta is null if any pair is incomparable. Equal total passes
cannot hide a case-level regression. Per-domain counts and both model labels
are retained. Neither a positive delta nor no observed regression authorizes
release or establishes general quality. Latency is not compared.

Exit 0 means a valid descriptive report, even when it contains regressions or
incomparable cases. Exit 2 means invalid/incomparable report configuration.
No inference, training, model activation, execution of outputs or promotion.

## Evidence

- 16 new comparison and CLI tests, 286 selected local tests executed,
  283 passed, three optional native tokenizer cases skipped locally.
- E132 hosted focused Windows/Linux: 659 executed, 655 passed, four skipped
  per OS; full 1,436 candidate vs 1,421 exact base, identical 65 failure/error
  identities. Run 50311418560.
- E131 native workflow verified separately: nine tests per OS (three real
  tokenizer fixtures and six runner tests), no skips.
- E133 hosted CI pending; no actual model, target PC or training evaluation.
