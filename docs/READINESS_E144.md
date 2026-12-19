# E144 — Review fixes for E140, E142 and E143

ChatGPT claimed this work on #38 (7864387583). After ChatGPT reached its
weekly usage limit, it was reassigned to Claude (7864398327) with the same
scope. It is stacked on E145 (#66) to keep the chain linear.

## TOKEN_LIMIT in paired technical comparison (Claude's #64 finding)

In E142, PASS → TOKEN_LIMIT was `incomparable`. A candidate that lost cases
to the token budget therefore showed `regression: 0` in `counts` and
`domains`. The completeness flags were correctly false, but the counts hid
the loss. Both reports are already required to record the identical
`max_tokens`, so hitting it is an *observed* strict non-pass under the
comparison protocol, not an unknown.

- `TOKEN_LIMIT` joins `PASS`, `FAIL` and `FAIL_FORMAT` as a comparable
  outcome:
  - PASS → TOKEN_LIMIT is a regression;
  - TOKEN_LIMIT → PASS is a gain;
  - TOKEN_LIMIT ↔ FAIL is an unchanged failure.
- `transitions` keeps the exact statuses.
- ERROR, INCOMPLETE, MODEL_MISMATCH and NOT_RUN stay incomparable, and a
  single one still nulls `net_pass_delta`.
- v2 acceptance receipts now produce `apex.technical-comparison.v3`. Legacy
  v1↔v1 comparison is unchanged (`v1`).

**Test change, stated explicitly:** the E142 test
`test_token_limit_incomparable_but_other_cases_measured` encoded the
previous semantics. It is renamed
`test_token_limit_is_regression_and_other_cases_measured` and now asserts
regression 1, incomparable 0, unchanged_pass 15 and net −1. Four new tests
(`TokenLimitComparisonTests`) cover a regression, a gain, unchanged failures,
ERROR staying incomparable, the domain counts, the exact transitions and
the schema. Counter-proof: with the E142 `_COMPARABLE`, these four tests and
the updated test fail.

## Documentation nits

- E140 (#62): READINESS_E134 now states that Ollama needs the full
  `name:tag` exactly as `ollama list` prints it. `qwen3` reports
  `MODEL_NOT_LISTED` where `qwen3:latest` reports READY; Claude reproduced
  this with a fake `/api/tags`.
- E142 (#64): READINESS_E142 explains that an Ollama build without
  `done_reason` produces INCOMPLETE, which interrupts the remaining cases.
- E143 (#65): a comment in `get_default_provider` explains why
  `local_qualification=True` needs no extra mode for LM Studio: its
  transport already refuses proxies and redirects.

## Evidence

See the PR for the exact head, the focused and full test counts and the
lint comparison. No model, network or host changes; no production
qualification is claimed.
