# E132 — Fixed local technical inference benchmark

## Purpose

Extend the four-case local smoke test by adding a separate public, synthetic
16-case benchmark (four cases per domain: mathematics, logic, engineering
arithmetic and structured data). Cases are benign, deterministic tasks and
include French and English prompts. Tests do not execute model outputs.
The suite is not hidden or statistically representative; it is not a general
intelligence benchmark, training result, DMS safety validation or APEX
production qualification.

## Usage (from repository root)

With the intended model already installed and the local runtime running:

```sh
python -m scripts.qualify_technical_model --backend ollama --model EXACT_MODEL_ID
python -m scripts.qualify_technical_model --backend lmstudio --model EXACT_MODEL_ID --port 1234
```

Only loopback providers are selected. The model identifier must match the one
returned by the provider. The CLI uses fixed public prompts, temperature 0,
256 maximum output tokens and a bounded per-call timeout (1–300 seconds).
Context may be declared from 512 to 131072. The evaluator checks exact JSON
values and types, recursively rejects duplicate keys, and rejects prose,
nonfinite values and oversized responses. Ordinary wrong answers are recorded
and subsequent cases run; incomplete completion, provider errors or model
identity mismatch stop the run and remaining cases are marked NOT_RUN. The
suite fingerprint identifies the fixed prompts, expected values and protocol.

The report contains domain counts, case status and elapsed time plus existing
provider timing/token measurements. It does not expose model responses, raw
prompts or backend exception bodies. Unknown measurements stay unknown.
Exit 0 means all 16 cases passed; exit 1 means they did not; exit 2 means
invalid CLI settings. No model is downloaded, no training or tool actions are
performed, and production_qualified is false.

## Evidence

- 15 new tests: objective checks, interruption semantics, strict JSON,
  model identity and existing local provider wiring through doubles.
- 270 selected local tests executed, 267 passed, three optional native
  tokenizer tests skipped locally. No real model loaded here.
- E131 native workflow 50310848829: on Ubuntu and Windows, six runner tests
  and three native tokenizer tests passed on tokenizers 0.23.3, no skips.
- E131 normal readiness 50310848638: 644 executed per OS, 640 passed, four
  skipped (the three optional native tests run in the dedicated workflow).
  Full discovery: 1,421 candidate / 1,413 exact base, identical 65 failure/error
  identities. Six new runner tests are in full discovery and the native job,
  not the normal readiness subset.
- E132 hosted checks pending. Actual Qwen/GPT-OSS and target hardware
  acceptance remain to be executed on the target machine.
