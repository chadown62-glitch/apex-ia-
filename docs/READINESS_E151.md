# E151 — Chat with local LM Studio models through the APEX API

Sprint L, item L1 ([#79](https://github.com/chadown62-glitch/apex-ia-/issues/79)).
Owner direction: APEX must connect to the open-weight models installed in
LM Studio and let the owner talk to them from the APEX panel. This step adds
the backend part. The panel page is L2.

## What is added

| Piece | Role |
|---|---|
| `apex/local_chat.py` | `LocalLMStudio.catalog()` lists the models LM Studio exposes. `LocalLMStudio.stream_chat()` streams one multi-turn reply. |
| `GET /api/v1/local-models` | Model list for the panel, in a `DataEnvelope`: `real` with the list, or `unknown` with the reason and a hint. Never a 500. |
| `POST /api/v1/chat` | Streams the reply as Server-Sent Events. Each `data:` line is JSON whose `type` is `delta`, `reasoning`, `done` or `error`. |
| `tests/fake_lmstudio.py` | Scripted loopback stand-in for LM Studio, used by the tests and later by the L5 browser test. |

`apex/models/lmstudio.py` (single prompt, non-streaming, used by missions
and qualification) and `apex/local_model_probe.py` are **not modified**.

### Model list

- APEX first calls LM Studio's native `GET /api/v1/models` (LM Studio 0.4 or
  later). It reports load state (`loaded_instances`), quantization, size,
  parameter count, maximum and loaded context, format and declared
  capabilities.
- On HTTP 404 only (older LM Studio), APEX falls back to the
  OpenAI-compatible `GET /v1/models`. That list gives identifiers only, so
  every other field is unknown (`null`). It is not guessed.
- Other errors do not fall back; they are reported.
- Malformed and duplicate entries are skipped and counted (`skipped`).

### Chat

- `POST /v1/chat/completions` with `stream: true` and the whole conversation:
  an optional first `system` message, then alternating user and assistant
  turns, ending with a user turn.
- **Options left unset are not sent.** Temperature and `max_tokens` are
  sent only if chosen, so by default the model's own LM Studio settings apply.
- When LM Studio separates reasoning (`reasoning_content` or `reasoning`, as
  for gpt-oss or Qwen3 thinking modes), that text is streamed as separate
  `reasoning` events and never merged into the reply.
- The final `done` event reports:
  - the model LM Studio says it used, and whether it matches the request
    (a mismatch is shown, not hidden);
  - `finish_reason`;
  - time to first token and total time, measured by APEX;
  - reply length in characters;
  - token counts **only if LM Studio sent them**, otherwise `null`.
- A server that ignores `stream` and answers with one JSON completion is
  accepted as a single fragment.

## Boundaries (enforced and tested)

- **Loopback only.** The host is always `127.0.0.1`; only the port is
  configurable (`APEX_LMSTUDIO_PORT`, default 1234). Proxy variables are
  ignored and redirects refused.
- **Text only.** No tools are sent. A tool or function call in the reply is
  refused (`kind: refused`). Model output is displayed, never executed.
- **Bounded:**

  | Limit | Value |
  |---|---|
  | Messages per conversation | 1 to 200 |
  | Characters per message | 100,000 |
  | Characters per conversation | 400,000 |
  | Model list size | 4 MiB |
  | One stream line | 1 MiB |
  | Whole streamed reply | 16 MiB |
  | Time budget | default 600 s, maximum 1800 s |
  | Concurrent replies | 2 (HTTP 429 beyond) |

- **Strict parsing.** Duplicate JSON keys, NaN or Infinity, malformed chunks,
  or a stream that ends with neither `[DONE]` nor a `finish_reason` are
  errors. A truncated reply is never presented as complete.
- **Cancellation.** Closing the panel's stream sets a cancel flag; APEX then
  closes its connection to LM Studio at the next streamed line. The tests
  verify that the fake server sees the connection closed.
- **Browser guards.** The API has no caller authentication (a documented
  limit, apex/api/app.py), so these two routes add their own:
  - the `Host` header must be loopback (127.0.0.1, localhost, ::1), which
    blocks DNS rebinding;
  - an `Origin` header, if present, must be loopback;
  - `POST /chat` requires `Content-Type: application/json`.
- **Errors.** Messages carry neither prompt nor reply text nor the token.
  Backend error messages are reduced to one printable line of at most 300
  characters. A 401/403 response says to set `APEX_LOCAL_MODEL_TOKEN`, used
  when LM Studio authentication is enabled.
- **Concurrency slots** are leases that expire after the request's own time
  budget plus 30 s, so an abandoned stream cannot block the chat
  permanently.

### Known limit

The time budget is checked between streamed lines, and a single silent read
waits at most `timeout_s`. A cancel that arrives while LM Studio is still
processing the prompt, before its first token, takes effect when the first
line arrives.

## Evidence

- `tests/test_local_chat.py`: 29 tests. `tests/test_api_local_models.py`:
  14 tests.
- **Counter-proofs.** Each of 12 defences was removed in turn, and in every
  case at least one test failed:
  - Host check, cancel on disconnect, and slot release.
  - Proxy bypass, truncated-stream detection, and tool refusal.
  - Total deadline, cancel check, and duplicate-key refusal.
  - Fallback only on 404, last message from the user, and unknown token
    counts.
- **Two tests were fixed while doing this.** The first versions of the
  duplicate-key test and the disconnect test passed even with their
  defence removed. They now fail when it is removed.
- `tests.test_local_chat` (stdlib only) is added to the readiness subset
  (`scripts/run_readiness_tests.py`), which CI runs on Ubuntu **and Windows**.
  The API tests need FastAPI, so they run in full discovery only. Local
  readiness subset: 830 executed, OK, 4 skipped.
- **Windows fix found by hosted CI.** The first hosted Windows readiness run failed
  `test_cancel_stops_reading_closes_the_connection_and_says_so`. Windows reports
  the client's close as `ConnectionAbortedError` (WinError 10053), which the
  fake server did not recognise as a disconnect. The fake now catches
  `ConnectionError`, the common parent of the Linux and Windows errors. The
  test's assertion is unchanged.
- **Full discovery:** 1626 tests run, OK, 81 skipped (Linux, Python 3.12,
  SQLAlchemy 2.1.10).
- **Ruff:** clean on all new and changed files.

## What this does not prove

The tests use a scripted fake server built from LM Studio's documentation:
- the native list fields come from its `GET /api/v1/models` documentation;
- the streaming format follows the OpenAI chat-completions SSE format,
  which LM Studio's documentation lists as supported.

**Nothing here shows that it works with the real LM Studio on the owner's
PC.** That is owner check O8 (added with L4). In particular, these points
must be observed on the real server:
- the SSE framing and where `usage` appears;
- the reasoning field name for each model;
- the returned model identifier.

With WSL2, LM Studio on Windows is reachable at `127.0.0.1` from WSL only
with mirrored networking. This is documented with L4.
