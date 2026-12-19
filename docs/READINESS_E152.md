# E152 — Panel pages: Discussion and Local models

Sprint L, item L2 ([#79](https://github.com/chadown62-glitch/apex-ia-/issues/79)),
on top of E151 (#80). Two new entries in the panel menu, both `real` and
connected to the API. This is the first slice of the **Chats** and **Models**
domains asked for in [#78](https://github.com/chadown62-glitch/apex-ia-/issues/78).

![Discussion page, fake LM Studio](images/e152_chat.png)

## Discussion (`/chat`)

- **Model picker** fed by `GET /api/v1/local-models`:
  - a loaded model is preselected;
  - embedding models are not offered for chat;
  - a model that has disappeared from LM Studio is flagged, not silently swapped.
- **Model facts**, exactly as LM Studio reports them: load state,
  quantization, size, parameters, loaded and maximum context, architecture.
  Anything not reported says "unknown".
  - A model that is not loaded is labelled as such, with the note that
    LM Studio loads it on first request only if just-in-time loading is
    enabled.
- **Settings:**
  - optional system instructions;
  - temperature, which defaults to the model's own LM Studio setting and is
    then not sent;
  - maximum reply length, where empty means the model's setting, validated
    1 to 131,072.
- **Streamed conversation** over `POST /api/v1/chat`:
  - Enter sends, Shift+Enter adds a new line.
  - **Stop** aborts the request, which cancels the backend stream (E151) and
    keeps the partial reply.
  - **New conversation** clears the conversation.
- **Reasoning** sent separately by the model (gpt-oss, Qwen3 thinking) is shown
  in a collapsed block, never mixed into the reply.
- **Per reply:**
  - time to first fragment and total time, measured by APEX;
  - generated tokens and tokens per second, **only if LM Studio sent token
    counts**, otherwise "non communiqués";
  - flags for "stopped by you", "cut at the token limit", and "LM Studio
    answered with another model";
  - a copy button.
- **Failed exchanges.** A failed exchange stays visible but is marked
  "excluded from the context sent", and it is not sent back to the model.
  Chat templates expect alternating turns.
- **Context gauge** for the last turn: used tokens against the loaded context
  (or the maximum), from LM Studio's own count. It turns amber at 80 %, the
  initial threshold suggested in [#77](https://github.com/chadown62-glitch/apex-ia-/issues/77).
  It is unknown until LM Studio reports a count. Compaction itself is L6.
- **Unreachable LM Studio.** The API's reason is shown with what to do: start
  the local server in LM Studio's Developer tab, and use mirrored networking
  under WSL2. Sending is disabled.
- **Persistence.** Settings and the current conversation are kept in the
  browser's local storage (best effort; it works without it). Server-side
  history across sessions belongs to #77 and is not done here.
- **Display.** Replies are rendered as plain text: no HTML or Markdown
  interpretation, nothing executed.

## Local models (`/models`)

A read-only table of everything LM Studio exposes (type, load state,
quantization, size, parameters, maximum context) with a link to chat for
chat models. Loading and downloading stay in LM Studio; APEX downloads
nothing.

![Local models page, fake LM Studio](images/e152_models.png)

## Evidence

- vitest: 48 tests pass (31 before, plus 17 new in `src/api/chat.test.ts`
  and `src/pages/ChatPage.test.tsx`). `tsc -b` and the Vite production
  build pass.
- **Counter-proofs.** Each of 9 behaviours was removed in turn, and in every
  case at least one test failed:
  - failed exchange kept out of the context;
  - unset temperature not sent;
  - chosen maximum length sent;
  - SSE partial-line buffering;
  - a stream ending without a final event reported as an error;
  - Stop wired to the request;
  - no token estimate;
  - embeddings hidden from the chat picker;
  - an invalid maximum length blocks sending.
- **Real browser run (Chromium, Playwright).** I drove the real chain:
  - the stack was the Vite panel, then `uvicorn apex.api.app:app`, then the
    scripted fake LM Studio from E151 (`tests/fake_lmstudio.py`);
  - the run covered the model preselected, a system prompt, a streamed
    reply with reasoning, metrics and the context gauge, a second question
    stopped mid-stream, and the models page;
  - no console or page error;
  - the screenshots above come from that run.

## Not proved, and known limits

- **Real LM Studio is not proved.** The stack ended at the scripted fake
  LM Studio, so nothing here shows that the page works with the real
  LM Studio on the owner's PC. That is owner check O8 (L4).
- **No phone layout.** The pre-existing application shell keeps its 248 px
  sidebar at phone width, so the page is cramped on a phone. This is
  existing layout work, not changed here; it is noted for the #78 menu
  work.
- **No conversation history yet.** There is one conversation per browser,
  with no list of past chats; that is part of #77.
