# E117–E118: response integrity and complete-response qualification

Date: 2026-12-18. Candidate, not production-qualified.

## E117: Ollama non-streaming protocol

Validate that a request matches its configured provider endpoint and that the
model inventory is a list. A generated response must be an object with an
explicit completed flag, a nonempty actual model identity and a string response.
Do not invent a model identity or convert malformed response content to text.
Preserve the actual model identity for the downstream acceptance checks.
Invalid or missing token counts remain unknown. The legacy streaming path
is unchanged; this milestone is not streaming qualification.

## E118: complete-response acceptance

An exact answer obtained from a length-limited response or a response without
an explicit normal stop reason is not accepted. The qualification CLI now
requires a normal completion reason. The report schema and suite digest
identify protocol v2. Regenerate reference and candidate reports; v1 cannot
be compared with v2. The generic acceptance callback is responsible for
validating completion before returning text.

## Evidence

Six new local HTTP fixture tests cover malformed/incomplete responses,
missing model identity, invalid counters, distinct actual model identity,
request endpoint mismatch and malformed inventory. Two subprocess tests
cover exact but truncated/incomplete replies; a schema validation subcase
rejects v1 reports. The focused local suite ran 489 tests: 483 passed, six
skipped, zero failures or errors. Five skips are the SQLite tests lacking
local SQLAlchemy, one is real Ollama. Python compilation passed. Hosted [E117–E118 CI](https://github.com/chadown62-glitch/apex-ia-/actions/runs/50268040018) at c8f28aef95bbfaaa850ccaf3b7f6945de6e6c681 passed focused tests on both operating systems: 489 executed, 488 passed, one real Ollama skipped per OS. Full discovery executed 1,260 candidate tests vs 1,025 on the PR base, with exactly the same 65 failure/error identities on both (31 failures, 34 errors, 78 skipped). No new failing identity was observed. Full discovery remains red; real Qwen/GPT-OSS inference remains unverified.

See [engineering status](ENGINEERING_STATUS.md) and
[local model qualification](LOCAL_MODEL_QUALIFICATION.md).
