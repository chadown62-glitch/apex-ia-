# E124 — Fixed-case retention audit

Date: 2026-12-18. Candidate, not production-qualified.
Stacked on E123 (PR #43, `afa1517c11a31b423cdca360515841ff6cd1dd97`).

E124 extends the read-only repeated acceptance comparison with an explicit
retention audit. For each of the same four fixed benign cases and declared
pairs, it distinguishes initially passing, initially failing and unknown
baseline observations. Baseline passes can be retained, lost or become
unknown. Baseline failures can become passes, remain failures or become
unknown. Unknown baselines do not count as a newly acquired or retained skill.

The conditional retention fraction uses initially passing cases as denominator;
it is null when that denominator is zero or an initially passing case has an
unknown post-observation. Overall status is OBSERVED_LOSS when a pass becomes
a fail, UNKNOWN when there is incomplete evidence or no initial passes, and
NO_OBSERVED_LOSS otherwise. This latter label is strictly descriptive; it does
not assert that a model has improved, that all cases pass, or that catastrophic
forgetting has been prevented. Improvements do not cancel observed losses.

## Usage

Use the existing E123 manifest:

```bash
python -m scripts.compare_repeated_acceptance pairs.json
```

The optional additional `retention` output includes aggregate and per-case
transition counts and the conditional fraction. The existing exit-code
contract and acceptance conditions are unchanged. No model execution,
training, alternative weights, automated selection or activation takes place.

## Evidence

151/151 selected local tests passed, including eight new E124 tests, with zero
failures, errors or skips. Tests cover retained ability, loss despite gains,
stable failures, unknown baseline or candidate, no initially passing cases,
per-case accounting invariants and loss with missing evidence. The source
and historical tests are pinned to E120 plus E121–E124 changes. The complete
local checkout and actual before/after model training remain unverified.

E123 hosted [run 50306137639](https://github.com/chadown62-glitch/apex-ia-/actions/runs/50306137639):
both focused jobs ran 554 tests, 553 passed, one skipped. Full discovery
1,325 candidate vs 1,308 exact base, both 31 failures, 34 errors and 78 skips;
the 65 failure/error identities match exactly. Full suite remains red pending
separate sandbox stabilization. E124 hosted CI pending.

Actual catastrophic-forgetting evaluation requires a representative held-out
retention benchmark, credible independent observations before and after a
real authorized training run, and separate safety/quality acceptance. No such
result is asserted here.
