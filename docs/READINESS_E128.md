# E128 — Two-build qualification register comparison

## Purpose

Compare two independently prepared E126 input registers for distinct builds
under the same declared model and environment. Make qualification evidence
changes visible without treating missing evidence as a measured model failure.

## Usage (from repository root)

```sh
python -m scripts.compare_qualification_registers before.json after.json > comparison.json
```

Both inputs use the E126 schema. The CLI rejects duplicate observations,
invalid fields, oversized input, mismatched model/environment and identical
build IDs. It returns a deterministic report for all 50 proposals with both
declared statuses, both evidence references, first-batch membership and a
transition category:

- unchanged (status unchanged; references may differ, see below)
- declared_reviewed_pass_lost
- declared_reviewed_pass_gained
- other_status_change

Since E146 (schema `apex.qualification-register-diff.v2`), each row carries
`evidence_ref_changed`. The summary counts `unchanged_status_evidence_changed`
(any unchanged status whose reference differs) and
`reviewed_pass_evidence_changed` (a reviewed real pass now backed by a
different reference), so a pass re-backed by other evidence is visible
without scanning all 50 rows. These counters only describe rows whose status
is unchanged; status changes are already shown by their own category.

Losing an *unreviewed* real pass (to `real_fail`, `not_run` or `simulated`)
is reported as `other_status_change`. That is intentional: only reviewed
passes count as declared qualification. Inspect `transitions` if unreviewed
results matter for a decision.

A separate flag counts newly declared real failures, and the report counts
first-batch reviewed-pass losses. A missing observation is not_run. A reviewed
pass lost because evidence is missing is not proof of quality degradation.
An unchanged or gained pass is not proof of safety, compatibility or release
readiness. Both references and review flags must be verified independently.
Exit 0 means the comparison was generated, not that regression tests passed;
exit 2 means invalid or incomparable inputs. No automatic release action.

## Evidence

- 13 new comparison/CLI tests.
- 221 selected local tests passed on the pinned E127 source subset.
- Hosted E128 readiness and full exact-base comparison pending.
- No real model, training, target-machine or release qualification.

This comparison reports declaration changes only. Use fixed real benchmarks,
runtime checks and independent evidence review before a release.
