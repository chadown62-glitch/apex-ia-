import { afterEach, describe, expect, it, vi } from "vitest";

import { SseDecoder, streamChat } from "./chat";
import type { ChatStreamEvent } from "./types";

function sseResponse(chunks: string[], init: ResponseInit = {}): Response {
  const encoder = new TextEncoder();
  const body = new ReadableStream<Uint8Array>({
    start(controller) {
      for (const chunk of chunks) controller.enqueue(encoder.encode(chunk));
      controller.close();
    },
  });
  return new Response(body, { status: 200, headers: { "Content-Type": "text/event-stream" }, ...init });
}

const DONE = {
  type: "done",
  model_requested: "m",
  model_used: "m",
  model_matches_request: true,
  finish_reason: "stop",
  prompt_tokens: 5,
  completion_tokens: 2,
  elapsed_s: 0.5,
  first_token_s: 0.1,
  reply_chars: 7,
  cancelled: false,
};

afterEach(() => {
  vi.unstubAllGlobals();
});

describe("SseDecoder", () => {
  it("reassembles events split anywhere, including inside a line", () => {
    const decoder = new SseDecoder();
    const text = 'data: {"a":1}\n\n: comment\nevent: x\ndata: {"b":2}\r\n\n';
    const out: string[] = [];
    for (const ch of text) out.push(...decoder.push(ch));
    expect(out).toEqual(['{"a":1}', '{"b":2}']);
    expect(decoder.flush()).toEqual([]);
  });

  it("keeps a last line without newline for flush", () => {
    const decoder = new SseDecoder();
    expect(decoder.push('data: {"a":1}')).toEqual([]);
    expect(decoder.flush()).toEqual(['{"a":1}']);
  });
});

describe("streamChat", () => {
  it("posts JSON to the APEX API and relays events in order", async () => {
    const fetchMock = vi.fn().mockResolvedValue(
      sseResponse([
        'data: {"type":"reasoning","text":"hm"}\n\ndata: {"type":"delta","text":"Bon',
        'jour"}\n\ndata: {"type":"delta","text":" !"}\n\n',
        `data: ${JSON.stringify(DONE)}\n\n`,
      ]),
    );
    vi.stubGlobal("fetch", fetchMock);
    const seen: ChatStreamEvent[] = [];
    const final = await streamChat({ model: "m", messages: [{ role: "user", content: "x" }] }, (e) => seen.push(e));
    expect(fetchMock).toHaveBeenCalledWith(
      "/api/v1/chat",
      expect.objectContaining({ method: "POST", headers: expect.objectContaining({ "Content-Type": "application/json" }) }),
    );
    expect(JSON.parse(fetchMock.mock.calls[0][1].body)).toEqual({
      model: "m",
      messages: [{ role: "user", content: "x" }],
    });
    expect(seen.map((e) => e.type)).toEqual(["reasoning", "delta", "delta", "done"]);
    expect(seen[1]).toEqual({ type: "delta", text: "Bonjour" });
    expect(final).toEqual(DONE);
  });

  it("reports a stream that ends without done or error as an error", async () => {
    vi.stubGlobal("fetch", vi.fn().mockResolvedValue(sseResponse(['data: {"type":"delta","text":"a"}\n\n'])));
    const final = await streamChat({ model: "m", messages: [{ role: "user", content: "x" }] }, () => {});
    expect(final).toMatchObject({ type: "error", kind: "protocol" });
  });

  it("turns HTTP refusals into error events with the API's reason", async () => {
    vi.stubGlobal(
      "fetch",
      vi.fn().mockResolvedValue(
        new Response(JSON.stringify({ detail: "another reply is already being generated" }), { status: 429 }),
      ),
    );
    const seen: ChatStreamEvent[] = [];
    const final = await streamChat({ model: "m", messages: [{ role: "user", content: "x" }] }, (e) => seen.push(e));
    expect(final).toEqual({
      type: "error",
      kind: "busy",
      detail: "HTTP 429 : another reply is already being generated",
    });
    expect(seen).toEqual([final]);
  });

  it("reports an unreachable API", async () => {
    vi.stubGlobal("fetch", vi.fn().mockRejectedValue(new TypeError("Failed to fetch")));
    const final = await streamChat({ model: "m", messages: [{ role: "user", content: "x" }] }, () => {});
    expect(final).toMatchObject({ type: "error", kind: "unreachable" });
  });

  it("an abort before the answer ends as a local cancel with no measurement", async () => {
    vi.stubGlobal(
      "fetch",
      vi.fn().mockImplementation(
        (_url: string, init: RequestInit) =>
          new Promise((_resolve, reject) => {
            init.signal?.addEventListener("abort", () => reject(new DOMException("aborted", "AbortError")));
          }),
      ),
    );
    const controller = new AbortController();
    const pending = streamChat({ model: "m", messages: [{ role: "user", content: "x" }] }, () => {}, controller.signal);
    controller.abort();
    const final = await pending;
    expect(final).toMatchObject({ type: "done", cancelled: true, elapsed_s: null, completion_tokens: null });
  });
});
