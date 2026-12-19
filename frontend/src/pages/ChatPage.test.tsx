import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { fireEvent, render, screen, waitFor } from "@testing-library/react";
import { MemoryRouter } from "react-router-dom";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

import type { DataEnvelope, LocalModels } from "../api/types";
import { buildMessages, ChatPage, replyMetrics, type Turn } from "./ChatPage";
import { LocalModelsPage } from "./LocalModelsPage";

const MODELS: LocalModels = {
  source: "native",
  port: 1234,
  skipped: 0,
  models: [
    {
      key: "openai/gpt-oss-20b",
      display_name: "gpt-oss 20B",
      type: "llm",
      loaded: false,
      loaded_context_length: null,
      max_context_length: 131072,
      quantization: "MXFP4",
      bits_per_weight: 4,
      size_bytes: 12_109_565_952,
      params: "20B",
      architecture: "gpt-oss",
      publisher: "openai",
      format: "gguf",
      vision: null,
      trained_for_tool_use: null,
    },
    {
      key: "qwen/qwen3-8b",
      display_name: "Qwen3 8B",
      type: "llm",
      loaded: true,
      loaded_context_length: 8192,
      max_context_length: 40960,
      quantization: "Q4_K_M",
      bits_per_weight: 4,
      size_bytes: 5_027_784_512,
      params: "8B",
      architecture: "qwen3",
      publisher: "qwen",
      format: "gguf",
      vision: false,
      trained_for_tool_use: true,
    },
    {
      key: "nomic-embed",
      display_name: "Nomic Embed",
      type: "embedding",
      loaded: false,
      loaded_context_length: null,
      max_context_length: 2048,
      quantization: null,
      bits_per_weight: null,
      size_bytes: 84_106_624,
      params: null,
      architecture: null,
      publisher: null,
      format: null,
      vision: null,
      trained_for_tool_use: null,
    },
  ],
};

function json(body: unknown, status = 200): Response {
  return new Response(JSON.stringify(body), { status, headers: { "Content-Type": "application/json" } });
}

function sse(events: unknown[]): Response {
  const encoder = new TextEncoder();
  return new Response(
    new ReadableStream<Uint8Array>({
      start(controller) {
        for (const e of events) controller.enqueue(encoder.encode(`data: ${JSON.stringify(e)}\n\n`));
        controller.close();
      },
    }),
    { status: 200, headers: { "Content-Type": "text/event-stream" } },
  );
}

const DONE = {
  type: "done",
  model_requested: "qwen/qwen3-8b",
  model_used: "qwen/qwen3-8b",
  model_matches_request: true,
  finish_reason: "stop",
  prompt_tokens: 3000,
  completion_tokens: 40,
  elapsed_s: 2.1,
  first_token_s: 0.1,
  reply_chars: 25,
  cancelled: false,
};

type Route = (url: string, init?: RequestInit) => Response | Promise<Response>;

function installFetch(models: DataEnvelope<LocalModels>, chat: Route) {
  const fetchMock = vi.fn((url: string, init?: RequestInit) =>
    Promise.resolve(url.endsWith("/local-models") ? json(models) : chat(url, init)),
  );
  vi.stubGlobal("fetch", fetchMock);
  return fetchMock;
}

function renderWithProviders(node: React.ReactNode) {
  const client = new QueryClient({ defaultOptions: { queries: { retry: false } } });
  return render(
    <QueryClientProvider client={client}>
      <MemoryRouter>{node}</MemoryRouter>
    </QueryClientProvider>,
  );
}

function chatCalls(fetchMock: ReturnType<typeof installFetch>) {
  return fetchMock.mock.calls.filter(([url]) => String(url).endsWith("/chat"));
}

beforeEach(() => {
  window.localStorage.clear();
});

afterEach(() => {
  vi.unstubAllGlobals();
});

describe("ChatPage", () => {
  it("preselects a loaded chat model, hides embeddings and shows its real facts", async () => {
    installFetch({ status: "real", data: MODELS, detail: null }, () => sse([DONE]));
    renderWithProviders(<ChatPage />);
    const select = (await screen.findByLabelText("Modèle utilisé")) as HTMLSelectElement;
    await waitFor(() => expect(select.value).toBe("qwen/qwen3-8b"));
    const options = Array.from(select.options).map((o) => o.value);
    expect(options).toEqual(["openai/gpt-oss-20b", "qwen/qwen3-8b"]);
    expect(screen.getByText("Chargé en mémoire")).toBeInTheDocument();
    expect(screen.getByText("Q4_K_M")).toBeInTheDocument();
    expect(screen.getByText("5,0 Go")).toBeInTheDocument();
    expect(screen.getByText(/contexte chargé 8\s192 · max 40\s960/)).toBeInTheDocument();
  });

  it("streams a reply, sends no unset option, and shows measured metrics and context", async () => {
    const fetchMock = installFetch({ status: "real", data: MODELS, detail: null }, () =>
      sse([{ type: "reasoning", text: "Je pense" }, { type: "delta", text: "Bonjour " }, { type: "delta", text: "Sandro." }, DONE]),
    );
    renderWithProviders(<ChatPage />);
    const select = (await screen.findByLabelText("Modèle utilisé")) as HTMLSelectElement;
    await waitFor(() => expect(select.value).toBe("qwen/qwen3-8b"));
    fireEvent.change(screen.getByLabelText("Instructions système (facultatif)"), { target: { value: "Sois bref." } });
    fireEvent.change(screen.getByLabelText("Votre message"), { target: { value: "Salut" } });
    fireEvent.keyDown(screen.getByLabelText("Votre message"), { key: "Enter" });

    expect(await screen.findByText("Bonjour Sandro.")).toBeInTheDocument();
    const body = JSON.parse(String(chatCalls(fetchMock)[0][1]?.body));
    expect(body).toEqual({
      model: "qwen/qwen3-8b",
      messages: [
        { role: "system", content: "Sois bref." },
        { role: "user", content: "Salut" },
      ],
    });
    expect(screen.getByText(/Raisonnement du modèle/)).toBeInTheDocument();
    expect(await screen.findByText(/40 jetons générés/)).toBeInTheDocument();
    expect(screen.getByText(/1er fragment 0,10 s/)).toBeInTheDocument();
    expect(screen.getByText(/Contexte au dernier tour/)).toHaveTextContent(/3\s040 \/ 8\s192 jetons \(37 %\)/);
    expect(screen.getByRole("meter")).toHaveAttribute("aria-valuenow", "37");
  });

  it("sends the whole conversation on the next turn, with chosen options", async () => {
    const fetchMock = installFetch({ status: "real", data: MODELS, detail: null }, () =>
      sse([{ type: "delta", text: "R" }, DONE]),
    );
    renderWithProviders(<ChatPage />);
    const select = (await screen.findByLabelText("Modèle utilisé")) as HTMLSelectElement;
    await waitFor(() => expect(select.value).toBe("qwen/qwen3-8b"));
    fireEvent.click(screen.getByLabelText("Température : réglage du modèle dans LM Studio"));
    fireEvent.change(screen.getByLabelText(/Longueur maximale/), { target: { value: "64" } });
    const input = screen.getByLabelText("Votre message");
    fireEvent.change(input, { target: { value: "Q1" } });
    fireEvent.click(screen.getByText("Envoyer"));
    await screen.findByText(/40 jetons générés/);
    fireEvent.change(input, { target: { value: "Q2" } });
    fireEvent.click(screen.getByText("Envoyer"));
    await waitFor(() => expect(chatCalls(fetchMock)).toHaveLength(2));
    const body = JSON.parse(String(chatCalls(fetchMock)[1][1]?.body));
    expect(body.messages).toEqual([
      { role: "user", content: "Q1" },
      { role: "assistant", content: "R" },
      { role: "user", content: "Q2" },
    ]);
    expect(body.temperature).toBe(0.7);
    expect(body.max_tokens).toBe(64);
  });

  it("shows an error reply and keeps it out of the next request", async () => {
    let call = 0;
    const fetchMock = installFetch({ status: "real", data: MODELS, detail: null }, () => {
      call += 1;
      return call === 1
        ? sse([{ type: "error", kind: "http", detail: "HTTP 400: model not loaded" }])
        : sse([{ type: "delta", text: "ok" }, DONE]);
    });
    renderWithProviders(<ChatPage />);
    const select = (await screen.findByLabelText("Modèle utilisé")) as HTMLSelectElement;
    await waitFor(() => expect(select.value).toBe("qwen/qwen3-8b"));
    const input = screen.getByLabelText("Votre message");
    fireEvent.change(input, { target: { value: "Q1" } });
    fireEvent.click(screen.getByText("Envoyer"));
    expect(await screen.findByRole("alert")).toHaveTextContent("Échec (http) : HTTP 400: model not loaded");
    expect(screen.getByText("exclu du contexte envoyé")).toBeInTheDocument();
    fireEvent.change(input, { target: { value: "Q2" } });
    fireEvent.click(screen.getByText("Envoyer"));
    await waitFor(() => expect(chatCalls(fetchMock)).toHaveLength(2));
    expect(JSON.parse(String(chatCalls(fetchMock)[1][1]?.body)).messages).toEqual([{ role: "user", content: "Q2" }]);
  });

  it("Stop aborts the request and keeps the partial reply", async () => {
    let signal: AbortSignal | undefined;
    installFetch({ status: "real", data: MODELS, detail: null }, (_url, init) => {
      signal = init?.signal ?? undefined;
      const encoder = new TextEncoder();
      return new Response(
        new ReadableStream<Uint8Array>({
          start(controller) {
            controller.enqueue(encoder.encode('data: {"type":"delta","text":"Début"}\n\n'));
            signal?.addEventListener("abort", () => controller.error(new DOMException("aborted", "AbortError")));
          },
        }),
        { status: 200, headers: { "Content-Type": "text/event-stream" } },
      );
    });
    renderWithProviders(<ChatPage />);
    const select = (await screen.findByLabelText("Modèle utilisé")) as HTMLSelectElement;
    await waitFor(() => expect(select.value).toBe("qwen/qwen3-8b"));
    fireEvent.change(screen.getByLabelText("Votre message"), { target: { value: "Long" } });
    fireEvent.click(screen.getByText("Envoyer"));
    expect(await screen.findByText("Début")).toBeInTheDocument();
    fireEvent.click(screen.getByText("Arrêter"));
    expect(await screen.findByText("arrêté par vous")).toBeInTheDocument();
    expect(signal?.aborted).toBe(true);
    expect(screen.getByText("Début")).toBeInTheDocument();
    expect(screen.getByText("Envoyer")).toBeInTheDocument();
  });

  it("explains how to start LM Studio when it is unreachable, and cannot send", async () => {
    installFetch(
      { status: "unknown", data: null, detail: "LM Studio local server not reachable — start the LM Studio local server" },
      () => sse([DONE]),
    );
    renderWithProviders(<ChatPage />);
    expect(await screen.findByText(/LM Studio local server not reachable/)).toBeInTheDocument();
    expect(screen.getByText(/onglet Developer/)).toBeInTheDocument();
    fireEvent.change(screen.getByLabelText("Votre message"), { target: { value: "Salut" } });
    expect(screen.getByText("Envoyer")).toBeDisabled();
  });

  it("refuses an invalid maximum length before sending", async () => {
    installFetch({ status: "real", data: MODELS, detail: null }, () => sse([DONE]));
    renderWithProviders(<ChatPage />);
    const select = (await screen.findByLabelText("Modèle utilisé")) as HTMLSelectElement;
    await waitFor(() => expect(select.value).toBe("qwen/qwen3-8b"));
    fireEvent.change(screen.getByLabelText(/Longueur maximale/), { target: { value: "0" } });
    fireEvent.change(screen.getByLabelText("Votre message"), { target: { value: "Salut" } });
    expect(screen.getByText("Entier entre 1 et 131 072 attendu.")).toBeInTheDocument();
    expect(screen.getByText("Envoyer")).toBeDisabled();
  });
});

describe("chat helpers", () => {
  it("never invents token figures", () => {
    expect(replyMetrics({ ...DONE, type: "done", completion_tokens: null })).toContain(
      "jetons : non communiqués par LM Studio",
    );
    expect(replyMetrics({ ...DONE, type: "done", elapsed_s: null, cancelled: true })).toBe(
      "Arrêté avant la fin : le serveur n'a transmis aucune mesure",
    );
  });

  it("drops a failed exchange from the context", () => {
    const turns: Turn[] = [
      { id: "1", role: "user", content: "Q1" },
      { id: "2", role: "assistant", content: "", error: { kind: "http", detail: "x" } },
      { id: "3", role: "user", content: "Q2" },
      { id: "4", role: "assistant", content: "A2" },
    ];
    expect(buildMessages("", turns, "Q3")).toEqual([
      { role: "user", content: "Q2" },
      { role: "assistant", content: "A2" },
      { role: "user", content: "Q3" },
    ]);
  });
});

describe("LocalModelsPage", () => {
  it("lists every model with honest unknowns", async () => {
    installFetch({ status: "real", data: MODELS, detail: null }, () => sse([DONE]));
    renderWithProviders(<LocalModelsPage />);
    expect(await screen.findByText("3 modèles, 1 chargé(s)")).toBeInTheDocument();
    expect(screen.getByText("Embeddings")).toBeInTheDocument();
    expect(screen.getAllByText("Discuter")).toHaveLength(2);
    expect(screen.getByText("inconnus")).toBeInTheDocument();
  });
});
