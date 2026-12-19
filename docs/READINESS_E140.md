# E140 — Local qualification preflight

Addresses the peer review in PR #55. The target-PC recipe performs one
bounded GET to the existing selected local runtime's model-listing route.
Ollama uses its fixed loopback port; LM Studio uses the existing explicitly
selected loopback port. The preflight disables proxy and redirect handling,
caps the response at 1 MiB, rejects duplicate JSON keys/nonfinite constants,
and does not export model inventory, authentication data or error bodies.
The existing optional LM Studio local token is used only for that selected
local listing. No host configuration, permissions or provider code changes.

The receipt differentiates `UNAVAILABLE` (no HTTP response observed),
`LISTING_HTTP_ERROR`, `LISTING_INVALID`, `MODEL_NOT_LISTED`,
`MODEL_IDENTITY_UNCONFIRMED` and `READY`. Only READY allows the existing
provider/synthetic smoke/technical pathway. HTTP reachability is not model
health or attestation. Failed preflight leaves both suites NOT_RUN and
captures both hardware snapshots. No new automatic retries.

The preflight is not a transport redesign of the underlying providers; it
does not attest that backend inference is local or that a model is loaded.
The user must run an already installed local runtime. Separate Windows/WSL
topology and GPU PATH guidance appears in E134.

## Evidence

- Seven new tests (one integration-gate case plus six listing unit cases).
- Focused local regression: 56 executed, 56 passed, including existing
  technical, smoke and hardware snapshot tests. HTTP/provider doubles only.
- E139 original latest head dbaaba2: 757 passed, four skipped per OS;
  full 1,538 vs 1,530 exact base, identical 65 failure/error identities
  (run 50321834910). Claude's 47 independent vector/service/SQLite cases
  passed with zero skips, no blocking finding.
- Hosted E140, physical Windows/WSL runtime, real models and GPU still pending.
