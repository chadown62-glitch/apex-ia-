# E126 — Scoped qualification register report

## Purpose

Make the 50 approved development proposals and the first-delivery batch of 25
visible without confusing implemented code, simulation, and target-system
qualification. The existing qualification register is the source of the proposal
IDs and scope checks. No automatic execution or release action is introduced.

## Usage (from repository root)

Create a UTF-8 register JSON file by hand from independently reviewed evidence:

```json
{
  "schema": "apex.qualification-register-input.v1",
  "scope": {"build": "example-commit", "environment": "example-pc", "model": "example-model"},
  "entries": []
}
```

```sh
python -m scripts.report_qualification register.json
python -m scripts.report_qualification register.json --format json
```

Each observation specifies exactly: proposal (for example APEX-RD-008), scope
(the same build, environment and model as the register), result (real_pass,
real_fail, simulated or not_run), evidence_ref (a nonempty printable reference),
and reviewed (a JSON boolean). Only a real pass may be marked reviewed.
Duplicate proposals, mismatched scopes, unknown fields, oversized input and
terminal control characters are rejected. An omitted proposal is not_run, never
a pass. JSON includes all 50 observations, totals and missing first-batch
evidence; the text view summarizes counts and first-batch observations.
Output is UTF-8. Exit 0 means formatting succeeded; exit 2 means invalid input.

The report does not inspect or authenticate references. Review flags are caller
declarations, production_qualified and release_authorized remain false,
and actual release decisions require independently checked evidence.

## Evidence

- 17 new report/CLI tests, including malformed input, scope, missing evidence,
  deterministic counts, Unicode output and nonqualifying success semantics.
- 197 selected local tests passed on the pinned E125 source subset.
- Full hosted Windows/Linux readiness and exact-base comparison pending.
- No real model, training, target GPU or target-machine test was run.
- No merge, model loading, release authorization or production qualification.

Coordination: issue #38, independent stacked branch based on E125.
