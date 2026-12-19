# E143 — Qualification-only local Ollama transport

E140 restricted the separate local listing preflight; E143 applies the
same defensive local-only principle to the subsequent Ollama qualification
requests. The existing provider factory now has an explicit local
qualification option used only by the two fixed diagnostic recipes.
For Ollama the option accepts only the existing numeric loopback URL and
fixed port, disables proxy and redirect handling, and permits only the
existing non-streaming listing and completion routes. No host configuration
or new remote target is introduced.

Each listing rechecks the exact selected model identity and rejects
conflicting, duplicate or declared remote model metadata. The local
qualification transport bounds responses to 4 MiB, rejects duplicate JSON
keys/nonfinite constants, and reports static failure details without
provider exception text. Other inventory entries are not exported by the
qualification-specific provider detection. Streaming is explicitly refused
in this mode before accessing the runtime. Generic Ollama callers retain
their existing provider behavior; LM Studio already uses the local chat
transport. This is connection-level restriction, not cryptographic
attestation of model weights or assurance that the runtime itself never
contacts remote services. Only use an already installed local runtime.

## Evidence

- Six new deterministic qualification-transport tests, plus assertions
  that both existing diagnostic entry points request this mode. Generic
  Ollama and LM Studio loopback fixture tests were rerun.
- Focused local regression: 231 executed, 224 passed, seven skipped
  (six existing SQLite cases, one actual Ollama test absent locally).
  Existing local HTTP timeout fixture emits a broken-pipe diagnostic while
  passing. No actual model execution was performed.
- E142 exact head 5da7eb9: Windows and Ubuntu 783 executed, 779 passed,
  four skipped on each OS. Full 1,560 vs 1,549 exact base; identical
  65 failure/error identities. Run 50462878027.
- Hosted E143, physical Windows/WSL and real runtime acceptance pending.
  No new permissions, tool execution, configuration changes or merge.
