# E122 — Declared adapter/base compatibility

Date: 2026-12-18. Candidate, not production-qualified.
Stacked on E121 (PR #41, `0dcf3fa4fb3b67ebdcaed982b08d24ce91d25c90`).

E121 checks artifact bytes against an expected digest. E122 checks independent,
explicitly declared metadata for the selected base and adapter, without
deserializing tensors, running code supplied by a model, training or activating
weights. A successful result is a declared metadata match only.

## Metadata contract

Provide two local JSON objects with the following fields. Except for schema,
an omitted field or JSON null means UNKNOWN. Unrecognized fields or invalid
types are rejected. Use real information from a trusted local inventory;
do not infer supported methods from a model name or from a successful digest.

| Base metadata field | Meaning |
|---|---|
| schema | `apex.declared-base.v1` |
| model_id | Exact base model identifier |
| revision_sha256 | Actual declared revision SHA-256, lowercase hexadecimal |
| context_capacity | Declared supported context capacity (tokens) |
| methods | Explicitly declared supported method list, lora and/or qlora; empty means none |

| Adapter metadata field | Meaning |
|---|---|
| schema | `apex.declared-adapter.v1` |
| base_model | Exact base model identifier |
| base_revision_sha256 | Base revision SHA-256 |
| artifact_sha256 | Expected adapter byte digest |
| method | Explicit method, lora or qlora |
| rank | Declared adapter rank |
| alpha | Declared adapter alpha |

```bash
python -m scripts.verify_adapter plan.json candidate.json adapter.bin --max-bytes 1073741824 --base-metadata base.json --adapter-metadata adapter-metadata.json
```

The example budget is illustrative. Exit 0 requires a matching artifact digest
and all ten declared checks to match when metadata is provided. Exit 1 means
digest mismatch, a declared compatibility mismatch, or unknown required
metadata. Exit 2 means invalid inputs. Both metadata files must be provided
together. The original E121 command without optional metadata is unchanged.

**Not verified:** origin, tensor format, actual base model or runtime support,
training configuration, safety behavior, licence, hardware fit, inference
quality and activation authorization. No compatibility decision acts as
permission to execute anything.

## Evidence

E121 selected local result: 108/108. E122 selected local result: 126/126,
zero failures, errors or skips, including 18 new tests (13 compatibility
library tests and 5 CLI cases). Exact original modules fetched from the pinned
GitHub base, with E121 and E122 changes applied locally. Complete checkout
and the entire readiness runner are not claimed locally.

E121 hosted [run 50304926720](https://github.com/chadown62-glitch/apex-ia-/actions/runs/50304926720):
Windows and Linux focused readiness each executed 519, passed 518, skipped 1.
Full Linux discovery: 1,290 candidate versus 1,269 exact PR base; both
31 failures, 34 errors and 78 skips, with identical sets of 65 failure/error
identities. Full CI is not green; Claude's sandbox work remains separate.

E122 hosted CI and target Windows/WSL2/model qualification are pending.
