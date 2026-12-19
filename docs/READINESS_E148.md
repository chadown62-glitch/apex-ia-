# E148 — Native tokenizer gate and backend version

Sprint #70 S3. It covers the #52 (E131) review follow-up and the #51 (E130)
finding.

## 1. Expected failures no longer pass the native gate

`scripts/run_tokenizer_native_tests.py` accepted any result where
`wasSuccessful()` was true. In Python, `wasSuccessful()` remains true when a
test marked `@unittest.expectedFailure` fails, so a broken native test marked
that way would have produced a **false green**. The gate now goes through
`accepted(result)`. It requires all of the following:
- `wasSuccessful()`;
- at least one executed test;
- no skips;
- no expected failures;
- no unexpected successes.

Tests use real `unittest` results, not mocks:
- an expected failure: `wasSuccessful()` is True, but the gate rejects it;
- an unexpected success: rejected;
- a clean pass: accepted;
- `main()` returns 1 on an expected failure.

Counter-proof: with the previous condition, `test_expected_failure_was_a_false_green`
and `test_expected_failure_fails_main` fail. The existing mock-based runner
tests are kept. Their mock now declares empty `expectedFailures` and
`unexpectedSuccesses` lists, because a bare `Mock` attribute is truthy.

## 2. Backend version recorded and enforced

`apex/tokenizer_profile.py` defines `SUPPORTED_TOKENIZERS_VERSION = "0.23.3"`.
This is the single source for the gate's `PINNED_VERSION`. A test keeps the
`pyproject.toml` pin consistent with it. The profiler refuses any other
`tokenizers.__version__` with "unsupported tokenizers backend version",
before the artifact is parsed or any text is encoded. The receipt is now
`apex.tokenizer-profile.v2` with `backend_version`.

Real-backend evidence, from a throw-away venv in the cloud container (never
on the owner's PC):

| `tokenizers` | Native gate | `tests.test_tokenizer_profile` |
|---|---|---|
| 0.23.3 | exit 0 | OK |
| 1.0.0 | exit 2 ("version mismatch") | the same 3 native tests fail as before E148, now with an explicit version error |

## Not changed

- Strict existing tests, the pinned version and the non-skipping behaviour
  are kept.
- Dependency-hash pinning stays deferred until the real platform
  dependency set is known. No hashes are invented.
