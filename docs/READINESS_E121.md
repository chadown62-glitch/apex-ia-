# E121 — Offline adapter artifact integrity

Date: 2026-12-18. Candidate, not production-qualified.
Base: `8671fdcb03117cce47588cb522181fdcbdfa4526` (PR #36).

## Scope

The immutable plan and candidate already bind declared plan and base revision
identities. E121 adds a bounded SHA-256 comparison of actual, explicitly
supplied bytes, plus a local CLI. It reads a regular file, rejects empty and
over-budget artifacts, validates exact metadata fields and duplicate JSON
keys, and reports a mismatch without launching any model or loading tensors.
The caller supplies the byte budget; the stream is read in at most 64 KiB
blocks, with at most one extra byte used to detect an exceeded budget.

## Usage

Save an existing valid `AdapterPlan` and `AdapterCandidate` as separate JSON
objects (via `dataclasses.asdict`), with the candidate digest recorded from a
trusted, independent source. Select the local artifact and an explicit budget.

```bash
python -m scripts.verify_adapter plan.json candidate.json adapter.bin --max-bytes 1073741824
```

The example budget is illustrative, not a hardware recommendation.
Exit 0: SHA-256 matches the declared digest; exit 1: mismatch; exit 2: invalid
or inconsistent inputs. No weights are interpreted or loaded. The file should
remain unchanged for the duration of the check. Size and modification time
are compared before and after the read; this is not a filesystem sandbox or
a cryptographic guarantee against concurrent malicious replacement.

A matching digest does **not** certify authenticity, tensor format, licence,
model compatibility, improvement, safe behavior or activation authorization.
No training or model activation has occurred.

## Measured evidence

Python 3.12.16 on Linux; original source and tests retrieved at the pinned
GitHub base. The complete repository checkout was unavailable locally. 
The local historical subset passed 85/85 tests. After adding E121,
106/106 tests passed (including 21 new tests: 12 library and 9 CLI).
Two additional readiness-runner registration assertions passed, bringing
the selected final run to 108/108, zero failures, errors or skips.
The remaining runner module-discovery assertion requires the complete checkout
and is not claimed locally.

Reproduce the selected final run from the full candidate checkout:

```bash
python -m unittest tests.test_adapter_manifest tests.test_adapter_integrity tests.test_adapter_integrity_cli tests.test_adapter_preflight tests.test_adapter_preflight_cli tests.test_corpus_preflight tests.test_corpus_quality tests.test_qualification_receipt tests.test_acceptance_comparison tests.test_paired_quality tests.test_qualification_register tests.test_model_acceptance tests.test_readiness_runner.ReadinessRunnerTests.test_explicit_unique_package_names tests.test_readiness_runner.ReadinessRunnerTests.test_required_readiness_coverage
```

Full Linux and Windows CI, actual adapter/model compatibility, and target
Windows/WSL2 hardware acceptance remain separate gates. Claude's sandbox
stabilization (PR #39) is separate and is not included in this branch.
