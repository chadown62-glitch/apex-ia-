# E134 — Explicit local target PC qualification recipe

## Purpose

Run the existing four-case smoke test and, only if it passes, the 16-case
technical benchmark against one explicitly selected installed model through
the existing Ollama or LM Studio provider. Capture host-visible memory
before and after the test. This makes the first user-run qualification
simpler; it is not release acceptance of the 50 proposed functions.

## Usage (from repository root, on the actual target PC)

Run the recipe and selected model service in the same Windows or WSL2
environment. Windows-hosted services are not normally accessible from WSL2
through loopback under default NAT; optional compatible mirrored networking
must already be configured for a cross-environment loopback route. See
[WSL networking documentation](https://learn.microsoft.com/en-us/windows/wsl/networking)
and the topology table in [E137](READINESS_E137.md). APEX does not change
network or firewall settings. Do not expose a service to the LAN.

Start the selected local runtime with the intended model already installed.
Choose the actual build, environment, exact model identifier, and (if
applicable) the selected NVIDIA GPU index. Example command templates:

```sh
python -m scripts.qualify_target_pc --build COMMIT_ID --environment PC_LABEL --model MODEL_ID --backend ollama --gpu-index 0
python -m scripts.qualify_target_pc --build COMMIT_ID --environment PC_LABEL --model MODEL_ID --backend lmstudio --port 1234 --gpu-index 0
```

For Ollama, `MODEL_ID` must be the full `name:tag` exactly as `ollama list`
prints it (for example `qwen3:latest`, not `qwen3`). The qualification
preflight and transport match the exact listed name and do not apply
Ollama's implicit `:latest`, so a short name reports `MODEL_NOT_LISTED`
even though the model is installed. For LM Studio, use the exact model id
listed by its `/v1/models` endpoint.

Omit the GPU index for a CPU-only or non-NVIDIA run. The GPU query is opt-in
and uses the existing fixed NVIDIA inventory command. In WSL check whether
`command -v nvidia-smi` resolves; missing PATH visibility (including the usual
WSL-provided binary location) leaves the selected GPU readings unknown.
Context is a declared
limit, not proof that the server applies it. Timeouts are per call (1–300
seconds); at most 20 fixed public prompts are sent sequentially. The endpoint
configuration is limited to loopback; no model download, install, training or
output execution is implemented. An installed model may be loaded by its
runtime when inference is requested. No other model is selected by this
recipe.

E140 adds a single bounded local model-listing preflight before inference.
Its short socket timeout is at most two seconds. A failed preflight yields
`NOT_RUN` for both suites, with a separate status distinguishing an unavailable
listener, HTTP error, invalid listing, absent model or unconfirmed identity.
No inventory or exception text is returned. A successful listing is not
proof that inference, the declared model weights or the hardware will pass.
The four smoke calls may take up to four per-call timeouts in addition to
provider listing checks and inventory overhead.
E142 adds `--max-tokens` (default 256, bounded by the declared context
and 8192) to both suites and records the selected budget. Smoke remains a
strict gate: a length limit or other incomplete response interrupts smoke
and prevents technical inference, with a separate termination diagnostic.
Within the technical suite, TOKEN_LIMIT is not a pass and does not interrupt
the remaining fixed cases. A format-only match is FAIL_FORMAT, never PASS.
Do not interpret a token-limited run as a measured model-quality regression.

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
