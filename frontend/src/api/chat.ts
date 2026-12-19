/**
 * Streaming chat client for POST /api/v1/chat (E151/E152).
 *
 * This is the only frontend code that reads a streamed response. It goes
 * through the same base URL and prefix as `client.ts`, and never talks to
 * LM Studio directly: the browser only knows the APEX API.
 *
 * Each SSE `data:` line is a JSON event, mirroring apex/api/routes/local_models.py:
 * `delta` and `reasoning` fragments, then exactly one `done` or `error`.
 */

import type { ChatDoneEvent, ChatRequest, ChatStreamEvent } from "./types";

const BASE_URL = (import.meta.env.VITE_APEX_API_BASE_URL as string | undefined) ?? "";
const API_PREFIX = "/api/v1";

/**
 * Incremental SSE decoder: feed it text as it arrives (chunk boundaries can
 * fall anywhere, even inside a line) and it returns the complete `data:`
 * payloads seen so far. Comments and other SSE fields are ignored.
 */
export class SseDecoder {
  private buffer = "";

  push(text: string): string[] {
    this.buffer += text;
    const out: string[] = [];
    let newline = this.buffer.indexOf("\n");
    while (newline !== -1) {
      const line = this.buffer.slice(0, newline).replace(/\r$/, "");
      this.buffer = this.buffer.slice(newline + 1);
      if (line.startsWith("data:")) {
        out.push(line.slice(5).trimStart());
      }
      newline = this.buffer.indexOf("\n");
    }
    return out;
  }

  /** Whatever is left once the stream has ended (a last line without newline). */
  flush(): string[] {
    const rest = this.buffer.replace(/\r$/, "");
    this.buffer = "";
    return rest.startsWith("data:") ? [rest.slice(5).trimStart()] : [];
  }
}

function parseEvent(payload: string): ChatStreamEvent {
  let value: unknown;
  try {
    value = JSON.parse(payload);
  } catch {
    return { type: "error", kind: "protocol", detail: "réponse de l'API illisible" };
  }
  if (typeof value !== "object" || value === null || !("type" in value)) {
    return { type: "error", kind: "protocol", detail: "événement de l'API sans type" };
  }
  return value as ChatStreamEvent;
}

async function errorFromResponse(response: Response): Promise<ChatStreamEvent> {
  let detail = `HTTP ${response.status}`;
  try {
    const body = (await response.json()) as { detail?: unknown };
    if (typeof body.detail === "string") {
      detail = `${detail} : ${body.detail}`;
    } else if (Array.isArray(body.detail)) {
      detail = `${detail} : requête refusée par l'API (paramètres invalides)`;
    }
  } catch {
    // Body is not JSON: the status line is all we can honestly report.
  }
  const kind = response.status === 429 ? "busy" : "invalid_request";
  return { type: "error", kind, detail };
}

/**
 * Sends one chat turn and calls `onEvent` for every streamed event, in order.
 * Resolves with the final event (`done` or `error`). Aborting `signal`
 * resolves with a `done`-like local event marked `cancelled` only if the
 * server had not finished yet: the reply shown so far stays visible.
 */
export async function streamChat(
  request: ChatRequest,
  onEvent: (event: ChatStreamEvent) => void,
  signal?: AbortSignal,
): Promise<ChatDoneEvent | Extract<ChatStreamEvent, { type: "error" }>> {
  let response: Response;
  try {
    response = await fetch(`${BASE_URL}${API_PREFIX}/chat`, {
      method: "POST",
      headers: { Accept: "text/event-stream", "Content-Type": "application/json" },
      body: JSON.stringify(request),
      signal,
    });
  } catch (error) {
    if (signal?.aborted) {
      return localCancel(request.model);
    }
    const event: ChatStreamEvent = {
      type: "error",
      kind: "unreachable",
      detail: `API APEX injoignable : ${error instanceof Error ? error.message : String(error)}`,
    };
    onEvent(event);
    return event;
  }
  if (!response.ok || !response.body) {
    const event = await errorFromResponse(response);
    onEvent(event);
    return event as Extract<ChatStreamEvent, { type: "error" }>;
  }

  const reader = response.body.getReader();
  const decoder = new TextDecoder();
  const sse = new SseDecoder();
  const handle = (payloads: string[]): ChatDoneEvent | Extract<ChatStreamEvent, { type: "error" }> | null => {
    for (const payload of payloads) {
      const event = parseEvent(payload);
      onEvent(event);
      if (event.type === "done" || event.type === "error") {
        return event;
      }
    }
    return null;
  };
  try {
    for (;;) {
      const { value, done } = await reader.read();
      if (done) {
        break;
      }
      const final = handle(sse.push(decoder.decode(value, { stream: true })));
      if (final) {
        return final;
      }
    }
    const final = handle([...sse.push(decoder.decode()), ...sse.flush()]);
    if (final) {
      return final;
    }
  } catch (error) {
    if (signal?.aborted) {
      return localCancel(request.model);
    }
    const event: ChatStreamEvent = {
      type: "error",
      kind: "unreachable",
      detail: `flux interrompu : ${error instanceof Error ? error.message : String(error)}`,
    };
    onEvent(event);
    return event;
  } finally {
    reader.releaseLock();
  }
  const event: ChatStreamEvent = {
    type: "error",
    kind: "protocol",
    detail: "le flux s'est terminé sans réponse complète",
  };
  onEvent(event);
  return event;
}

/** Stopped by the user before the server sent its final event: the backend's
 * measurements never arrived, so every server-side figure is unknown (null). */
function localCancel(model: string): ChatDoneEvent {
  return {
    type: "done",
    model_requested: model,
    model_used: null,
    model_matches_request: null,
    finish_reason: null,
    prompt_tokens: null,
    completion_tokens: null,
    elapsed_s: null,
    first_token_s: null,
    reply_chars: null,
    cancelled: true,
  };
}
