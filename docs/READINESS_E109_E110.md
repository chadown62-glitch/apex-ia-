# E109–E110: local review receipt and adapter preflight

Date: 2026-12-18. Candidate features, not production-qualified.

| Milestone | Outcome | New tests |
|---|---|---:|
| E109 | Strict local smoke-test and hardware-report receipt, read-only CLI | 8 |
| E110 | Existing corpus integrity checks combined with explicit RAM/VRAM estimates | 5 |

## E109

The receipt validates the fixed acceptance suite and declared model identity.
It binds the supplied acceptance and hardware reports using canonical JSON
SHA-256 digests and records the user-supplied build/environment labels. Review
readiness requires all four smoke tests and a valid host-visible RAM reading,
plus a selected GPU reading when requested. A missing or ambiguous GPU stays
unknown. Device memory is not pooled or summed. No model or driver is started.

See the [local qualification guide](LOCAL_MODEL_QUALIFICATION.md) for the CLI.
Hashes support traceability; they do not prove authenticity, recency or that the
two reports were produced on the same host. Review readiness is not production
qualification and is not a memory-fit guarantee.

## E110

The adapter preflight verifies the exact corpus and plan using the existing
integrity checker, then compares explicitly declared RAM and VRAM estimates
plus margins against a single selected GPU and the host-visible RAM snapshot.
Estimates are supplied by the caller, not inferred from parameter count. No
training, loading, installation or download is initiated. Even if both budgets
fit, license review, semantic leakage evaluation, actual peak memory measurement,
runtime compatibility and explicit training approval remain separate requirements.

## Validation

13 additional unit/process tests. Compilation passed. Local combined suite:
249 executed, 248 passed, one real Ollama test skipped. Selected historical
tests and readiness modules only; not full repository CI. No real model, Windows,
NVIDIA or training validation on the target machine is claimed.

See [engineering status](ENGINEERING_STATUS.md).
