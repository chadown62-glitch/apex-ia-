# E123 — Repeated paired acceptance comparisons

Date: 2026-12-18. Candidate, not production-qualified.
Stacked on E122 (PR #42, `0beb64ef7f654c1eb7f447ae0ee7206b67badb77`).

E099 supplied a fixed, paired acceptance comparison. E123 extends it to 2–20
declared before/after pairs on the same four benign fixed cases (arithmetic,
strict JSON, extraction and abstention). It reports each case's unchanged,
improved, regressed and unknown observations separately, as well as whether
the candidate passed every case in every pair. A gain in one pair cannot
conceal a regression or unknown in another pair. Equal failures are not
successful acceptance.

## Usage

Prepare one UTF-8 JSON object with schema `apex.repeated-acceptance-input.v1`
and a `pairs` array. Every item has exactly three fields: `id` (unique run
label), `reference` (complete existing acceptance report object) and
`candidate` (complete existing acceptance report object). Use the existing
manually launched model qualification process or inert fixtures to produce
reports. Each report must already satisfy the fixed acceptance protocol.
Across pairs, before/after model labels, backend and inference settings
must remain constant. Both sides must use the same backend.

```bash
python -m scripts.compare_repeated_acceptance pairs.json
```

The existing bounded 64 KiB report reader rejects oversized and duplicate-key
JSON. Exit 0 means no observed regression/unknown and every candidate case
passed in the supplied pairs; 1 means at least one of these conditions is
not met; 2 means invalid/incomparable inputs. No model is run by this
comparison. Canonical observation digests bind the protocol, scope, case
status and elapsed time. Exact duplicated observations within either role
are refused, even if unrelated annotations differ. Different digests or
labels do not prove independent runs, honest timing or meaningful sample size.
The report is descriptive, not a production or promotion authorization.

## Evidence

Selected local subset: 143/143 tests passed, zero failures, errors or skips,
including 17 new E123 tests (12 library and 5 CLI cases) beyond E122's 126.
Fixed synthetic fixtures cover regressions offset by gains, equal failures,
unknowns, inconsistent scope, duplicate evidence and bounded CLI behavior.
Complete repository local discovery, real independent before/after inference,
training and catastrophic-forgetting validation are not claimed.

E122 hosted [run 50305622249](https://github.com/chadown62-glitch/apex-ia-/actions/runs/50305622249):
both focused jobs ran 537 tests, 536 passed and one skipped in each OS.
Full Linux 1,308 candidate vs 1,290 exact base; both recorded 31 failures,
34 errors and 78 skips, with identical sets of 65 failure/error identities.
Full CI remains red until the separate sandbox stabilization is independently
qualified and integrated. E123 hosted CI and target model acceptance pending.
