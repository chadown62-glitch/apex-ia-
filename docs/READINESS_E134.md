# E134 — Explicit local target PC qualification recipe

## Purpose

Run the existing four-case smoke test and, only if it passes, the 16-case
technical benchmark against one explicitly selected installed model through
the existing Ollama or LM Studio provider. Capture host-visible memory
before and after the test. This makes the first user-run qualification
simpler; it is not release acceptance of the 50 proposed functions.

## Usage (from repository root, on the actual target PC)

Start the selected local runtime with the intended model already installed.
Choose the actual build, environment, exact model identifier, and (if
applicable) the selected NVIDIA GPU index. Example command templates:

```sh
python -m scripts.qualify_target_pc --build COMMIT_ID --environment PC_LABEL --model MODEL_ID --backend ollama --gpu-index 0
python -m scripts.qualify_target_pc --build COMMIT_ID --environment PC_LABEL --model MODEL_ID --backend lmstudio --port 1234 --gpu-index 0
```

Omit the GPU index for a CPU-only or non-NVIDIA run. The GPU query is opt-in
and uses the existing fixed NVIDIA inventory command. Context is a declared
limit, not proof that the server applies it. Timeouts are per call (1–300
seconds); at most 20 fixed public prompts are sent sequentially. The endpoint
configuration is limited to loopback; no model download, install, training or
output execution is implemented. An installed model may be loaded by its
runtime when inference is requested. No other model is selected by this
recipe.

The JSON output contains separate smoke and technical reports, before and
after inventory, selected RAM/VRAM availability and a manual-review flag.
An incomplete or failed smoke gate prevents technical inference. Unknown
memory values remain null; missing selected GPU/RAM evidence blocks a
review-ready result. Before and after values are snapshots, not process peaks,
memory allocation or context-fit measurements.

Exit 0 means the fixed suites pass and required snapshot fields exist. Exit 1
means review evidence is incomplete or tests did not pass. Exit 2 means
invalid inputs. Production qualification and training authorization remain
false. Caller-declared build/environment/model labels are not attestation.
No raw prompts, responses or provider exception messages are exported.

## Evidence

- 16 new tests; 302 selected local tests executed, 299 passed, three
  optional native tokenizer cases skipped locally.
- Tests use deterministic provider and inventory fixtures: no target model,
  GPU or actual target PC was used.
- E133 hosted focused Windows/Linux: 675 executed, 671 passed, four skipped
  per OS; full 1,452 candidate vs 1,436 exact base, identical 65 failure/error
  identities. Run 50311858969.
- E134 hosted CI pending. Actual device acceptance and the known full-suite
  failures remain outside the scope of this recipe.
