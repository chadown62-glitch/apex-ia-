# E137 — Opt-in local BGE-M3 synthetic recall recipe

## Purpose

Connect the E135/E136 vector and recall evaluation pathway to the intended
local embedding runtime using only a fixed set of twelve public synthetic
texts, four labelled recall cases. This deliberately does not accept live
memory records, private text, arbitrary queries or network targets. Integration
with the actual MemoryService is a later separately reviewed step.

The initial supported exact tag is `bge-m3:latest`, on a user-controlled
local Ollama runtime. The caller must explicitly confirm that the model is
already installed locally, not cloud-forwarded. The client makes requests
only to fixed loopback routes, disables HTTP proxies and redirects, and checks
the server-declared exact model label, positive local size, GGUF format and
full revision SHA-256 before and after the embedding request. Cloud/remote
metadata indicators are rejected when present. These are server declarations,
not cryptographic proof of local execution or authenticated model weights.

The request uses Ollama's documented batched embed endpoint with truncation
disabled, and the model listing endpoint for the declared digest. See:
- https://docs.ollama.com/api/embed
- https://docs.ollama.com/api/tags

The response is size-bounded, must report the exact requested model and correct
number of consistent finite nonzero vectors; malformed JSON/duplicates are
rejected. No vector payloads, response body, raw synthetic text, private
diagnostics or local model inventory are exported.

## Usage (from repository root, actual target PC)

Choose the environment before running either command:

| Ollama runs in | Recipe runs in | Expected loopback topology |
|---|---|---|
| Windows | Windows PowerShell | Same Windows host |
| WSL2 | Same WSL2 distribution | Same Linux environment |
| Windows | WSL2 | Requires supported, configured mirrored networking and a reachable local listener; default WSL2 NAT is not sufficient |

Prefer running both on the same side. Do not expose Ollama to the LAN,
change firewall settings, or substitute a host IP. The recipe intentionally
does not support a host override. Windows-to-WSL localhost forwarding is
not the reverse path. See Microsoft's [WSL networking documentation](https://learn.microsoft.com/en-us/windows/wsl/networking)
for the optional mirrored mode; it is not configured by APEX.

Ensure the model is already installed locally and the local Ollama service
is running. Review the exact model and full digest. For example, in
PowerShell, the following read-only query displays only the selected model:

```powershell
(Invoke-RestMethod http://127.0.0.1:11434/api/tags).models | Where-Object { $_.model -eq 'bge-m3:latest' } | Select-Object model,digest
```

Or in bash, from the same WSL distribution as Ollama:

```bash
curl -q --noproxy '*' --fail --silent --show-error http://127.0.0.1:11434/api/tags | python3 -c 'import json,sys; print([(m["model"], m["digest"]) for m in json.load(sys.stdin)["models"] if m["model"]=="bge-m3:latest"])'
```

With a confirmed local runtime, run the synthetic benchmark:

```sh
python -m scripts.qualify_memory_embedding --revision FULL_SHA256 --confirm-local-runtime
```

The report contains observed vector dimension and E136's lexical/vector/hybrid
labelled recall and per-case comparison; maximum one candidate per case, fixed
similarity threshold .5 and hybrid weight .6. These are preliminary settings,
not tuned thresholds or independently held-out quality evidence. Exit 0 means
a complete descriptive fixture report was produced, not that retrieval passed
or that release is approved. Exit 2 means invalid/unavailable inputs.
E141 gates hybrid admission on the vector threshold before lexical re-ranking.
The nested recall receipt identifies the new ranking protocol. Synthetic
orthogonal-vector fixtures now abstain for the unrelated query in vector and
hybrid while the unchanged lexical baseline can still return a false hit.
An actual BGE-M3 result may differ; no production relevance claim is made.
The CLI emits a static loopback troubleshooting hint without exposing
exception details; it does not claim that a connection failure was the cause.
No download, installation, external host selection, training or persistent
memory write is implemented. An installed model may be loaded by its runtime.

## Evidence

- 17 new test cases with HTTP transport doubles and synthetic vectors.
- 377 selected local tests executed, 374 passed, three optional native
  tokenizer cases skipped locally.
- E136 hosted readiness: 724 executed per OS, 720 passed, four skipped. Full
  1,501 candidate vs 1,486 exact base, identical 65 failure/error identities.
  Run 50317209038.
- Original E137 head b507ed7: hosted readiness 741 executed per OS, 737
  passed, four skipped. Full discovery 1,518 candidate vs 1,501 exact base,
  identical 65 failure/error identities. Run 50317782910.
- Claude peer review (PR #59) addressed: Windows/WSL topology, bash digest
  query and redacted CLI hint. Follow-up focused local tests: 76 passed.
  Follow-up hosted CI pending. No actual BGE-M3, Qwen/GPT-OSS, target GPU,
  mirrored networking or target PC run occurred here.
