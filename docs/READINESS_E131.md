# E131 — Native tokenizer acceptance gate

## Purpose

Prove that the optional tokenizer library executes the E130 profile with a
real native tokenizer implementation rather than only an interface double.
Keep this a small dedicated cross-platform CPU test, independent of model
weights, database services and Claude's sandbox workflows.

An explicit optional extra `tokenizer` pins `tokenizers==0.23.3`. The chosen
release provides Python ABI3 x86-64 wheels for Linux and Windows on PyPI
(https://pypi.org/project/tokenizers/0.23.3/). Ordinary APEX installation
does not require the extra. Dedicated CI installs the extra with binary-only
selection for tokenizers, does not download any models, and runs on Windows
and Ubuntu with Python 3.12. Dependencies other than tokenizers are not locked
by this change.

## Test command

In an environment where the optional extra has been installed:

```sh
python -m scripts.run_tokenizer_native_tests
```

The runner rejects missing or mismatched dependency version (exit 2),
failing, skipped or empty native suite (exit 1). Only an executed, successful,
non-skipped native suite returns 0. Since E148, an expected failure
(`@unittest.expectedFailure`) or an unexpected success is also exit 1.
`wasSuccessful()` alone treated an expected failure as success, a false
green. The suite uses a locally constructed
WordLevel vocabulary to check measured counts, saved padding/truncation
disabling, special-token exclusion, and CLI JSON output. It does not claim
compatibility with the tokenizer of a specific Qwen or GPT-OSS model.

## Evidence

- 8 new tests (6 no-skip runner unit tests, 2 additional native tests).
- 255 selected local tests executed, 252 passed, 3 native cases skipped
  because the optional package is unavailable in this environment.
- Local dedicated runner correctly returned exit 2 for missing dependency.
  Workflow and project configuration parsed successfully.
- E130 hosted focused Windows/Linux: 642 executed, 640 passed, two skipped
  per OS. Full 1,413 candidate vs 1,398 exact base; identical 65 failure/error
  identities, one additional optional native skip. Run 50310283865.
- E131 native workflow execution is pending at this checkpoint.
- No target model, training or actual target-machine acceptance.

A native synthetic tokenizer fixture pass will not establish serialized chat
context accounting, model identity, actual VRAM fit or production readiness.
