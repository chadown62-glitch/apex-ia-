# E130 — Digest-bound local tokenizer profile

## Purpose

Replace character-only descriptions with measured raw segment token counts
when an explicitly supplied local tokenizer JSON and its optional native
backend are available. Reuse E129's digest-bound corpus integrity pathway.

## Usage (from repository root)

The optional compatible `tokenizers` Python dependency must already be
installed locally. Supply a tokenizer JSON artifact from the intended model
and an independently recorded SHA-256 digest; no artifact is downloaded.

```sh
python -m scripts.profile_tokenizer plan.json corpus.json tokenizer.json --tokenizer-sha256 EXPECTED_SHA256
```

The tokenizer is read once (32 MiB maximum), matched against the expected
digest, decoded in memory and loaded using the local backend. Padding and
truncation are disabled. Each prompt and answer is encoded separately without
special tokens. For each partition the report gives minimum, median, maximum,
total segment-sum lengths, zero-token segments and number of examples above
the plan's declared context limit. No raw texts, token IDs, source labels or
local paths are exported. Exit 0 means the profile was generated; exit 2
means inputs or backend were invalid/unavailable.

These sums are not serialized conversation lengths. A chat template may add
tokens, and context limits must be validated on the actual model/runtime.
A matching file digest does not establish model/tokenizer compatibility.
No training, model loading, download, or release decision is performed.
The report explicitly marks compatibility, template accounting, context fit
and training authorization as unverified/false.

## Evidence

- 15 new tests: 14 passed against a dependency double and error-path fixtures;
  one optional native WordLevel tokenizer test skipped because the backend is
  unavailable in the current environment.
- 247 selected tests executed locally on the pinned E129 subset: 246 passed,
  one skipped. Hosted CI pending.
- E129 Ubuntu/Windows readiness: 627 executed per OS, 626 passed, one skipped.
  Full Linux candidate discovery 1,398 vs exact base 1,387 with identical 65
  failure/error identities. CI run 50309564682.
- No Qwen, GPT-OSS, actual target tokenizer, training or target PC test.

Since E148 the receipt is `apex.tokenizer-profile.v2` and records
`backend_version`. Only the backend version qualified by the native gate
(`tokenizers==0.23.3`, installed with `pip install ".[tokenizer]"`) is
accepted. Any other version is refused with "unsupported tokenizers backend
version": `tokenizers` 1.0.0 removed `Tokenizer.encode`, `no_truncation` and
`no_padding`, which previously surfaced as a misleading "artifact could not
be loaded".
