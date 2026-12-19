# E142 — Technical reasoning-budget and format diagnostics

Addresses Claude's PR #53 review. Both explicit local qualification CLIs
now accept an optional completion budget, record it in the existing
generation settings, and validate it before runtime access. The default
remains 256; the allowable range is 1 through min(declared context, 8192).
The cap is a requested setting, not proof of available context or fit.
Reasoning models may consume the requested budget before final output;
actual workload and target hardware evidence remain required.

The technical evaluator accepts an explicit completion model, text and
stop reason; legacy in-process pairs still declare normally stopped text.
An exact model identity mismatch or generic provider error interrupts.
Provider-reported length maps to TOKEN_LIMIT (not PASS) and the remaining
fixed technical cases are measured. Other incomplete responses map to
INCOMPLETE and interrupt. NOT_RUN means not measured. A strict JSON match
is still the only pass. Exact expected JSON inside one bounded code fence
or after one leading think wrapper is FAIL_FORMAT, a diagnostic strict
failure; malformed or arbitrary extracted output cannot pass. No raw
responses, reasoning traces, provider errors or generated actions leave
the report. Completed-only measurements retain their meaning.

The technical receipt is v2; comparison supports legacy v1 with v1 only
and v2 with v2 only, with identical backend, context, timeout, token budget
and temperature. FAIL_FORMAT and FAIL are both measured strict failures;
INCOMPLETE, errors, mismatch and NOT_RUN are incomparable. E144 later made
TOKEN_LIMIT a measured strict non-pass under the identical recorded budget
(comparison receipt v3); see [E144](READINESS_E144.md).
The original target smoke receipt is unchanged for existing consumers:
incomplete smoke still blocks technical inference, with a separate bounded
termination diagnostic. No automatic retries or other models are selected.

## Evidence

- Eleven additional tests, one previous expectation revised for correctly
  distinguishing token-limit termination. Fixed prompts and answers are
  unchanged. Tests cover strict format diagnostics, redaction, bounded
  explicit budgets, incomplete/length behavior, smoke gate, legacy protocol
  compatibility and honest paired comparisons.
- Focused local regression: 192 executed, 186 passed, six existing SQLite
  cases skipped locally (SQLAlchemy absent). Provider/HTTP doubles only.
- E140 exact head 47d33e5: Windows/Ubuntu 768 executed, 764 passed, four
  skipped per OS; full 1,545 vs 1,538 exact base, same 65 failure/error
  identities, run 50462402988.
- E141 exact head 51976b1: Windows/Ubuntu 772 executed, 768 passed, four
  skipped per OS; full 1,549 vs 1,545 exact base, same 65 failure/error
  identities, run 50462559551.
- E142 hosted CI, real Qwen/GPT-OSS, model budget calibration, target-device
  validation and merge pending. No production qualification or training.

Note: an Ollama build that omits `done_reason` yields `finish_reason=None`,
which is INCOMPLETE and interrupts the remaining cases (the same behaviour as
before E142). On a target PC, an all-NOT_RUN technical receipt after one
INCOMPLETE case points to the runtime version, not to the model.
