/**
 * Discussion — chat with a model installed in LM Studio (E152, sprint L).
 *
 * Every figure shown comes from the API: model facts from LM Studio's own
 * list, times measured by APEX, token counts only when LM Studio reports
 * them. Nothing is estimated. Replies are plain text: they are displayed,
 * never interpreted as HTML or executed.
 */

import { useEffect, useMemo, useRef, useState, type KeyboardEvent } from "react";

import { streamChat } from "../api/chat";
import { useLocalModels } from "../api/hooks";
import type { ChatDoneEvent, ChatMessageInput, LocalModel } from "../api/types";
import { ErrorState, LoadingState } from "../components/common/EmptyState";
import { Panel } from "../components/common/Panel";
import { StatusBadge } from "../components/status/StatusBadge";
import "./chat.css";
import "./pages.css";

const SETTINGS_KEY = "apex.chat.settings.v1";
const CONVERSATION_KEY = "apex.chat.conversation.v1";

export interface ChatSettings {
  model: string;
  system: string;
  useModelTemperature: boolean;
  temperature: number;
  maxTokens: string;
}

export interface Turn {
  id: string;
  role: "user" | "assistant";
  content: string;
  reasoning?: string;
  done?: ChatDoneEvent;
  error?: { kind: string; detail: string };
  streaming?: boolean;
}

const DEFAULT_SETTINGS: ChatSettings = {
  model: "",
  system: "",
  useModelTemperature: true,
  temperature: 0.7,
  maxTokens: "",
};

function load<T>(key: string, fallback: T): T {
  try {
    const raw = window.localStorage.getItem(key);
    return raw ? ({ ...fallback, ...JSON.parse(raw) } as T) : fallback;
  } catch {
    return fallback;
  }
}

function loadTurns(): Turn[] {
  try {
    const raw = window.localStorage.getItem(CONVERSATION_KEY);
    const parsed: unknown = raw ? JSON.parse(raw) : [];
    return Array.isArray(parsed) ? (parsed as Turn[]).filter((t) => !t.streaming) : [];
  } catch {
    return [];
  }
}

function save(key: string, value: unknown): void {
  try {
    window.localStorage.setItem(key, JSON.stringify(value));
  } catch {
    // Storage unavailable (private window, quota): the conversation still works, unsaved.
  }
}

let counter = 0;
function newId(): string {
  counter += 1;
  return `${Date.now().toString(36)}-${counter}`;
}

/** A failed or empty reply, and the question that led to it, are not sent
 * back to the model: chat templates expect alternating user/assistant turns. */
export function usableInContext(turns: Turn[], index: number): boolean {
  const turn = turns[index];
  if (turn.role === "assistant") {
    return turn.content.length > 0;
  }
  const reply = turns[index + 1];
  return reply === undefined || (reply.role === "assistant" && reply.content.length > 0);
}

export function buildMessages(system: string, turns: Turn[], question: string): ChatMessageInput[] {
  const messages: ChatMessageInput[] = [];
  if (system.trim()) {
    messages.push({ role: "system", content: system });
  }
  turns.forEach((turn, index) => {
    if (!turn.streaming && usableInContext(turns, index)) {
      messages.push({ role: turn.role, content: turn.content });
    }
  });
  messages.push({ role: "user", content: question });
  return messages;
}

const nf1 = new Intl.NumberFormat("fr-FR", { maximumFractionDigits: 1, minimumFractionDigits: 1 });
const nf2 = new Intl.NumberFormat("fr-FR", { maximumFractionDigits: 2, minimumFractionDigits: 2 });
const nf0 = new Intl.NumberFormat("fr-FR");

export function formatSize(bytes: number | null): string {
  if (bytes === null) return "taille inconnue";
  if (bytes >= 1e9) return `${nf1.format(bytes / 1e9)} Go`;
  return `${nf0.format(Math.round(bytes / 1e6))} Mo`;
}

function isChatModel(model: LocalModel): boolean {
  return model.type === null || model.type === "llm";
}

export function describeLoad(model: LocalModel): string {
  if (model.loaded === true) return "Chargé en mémoire";
  if (model.loaded === false) {
    return "Non chargé : LM Studio le charge à la première demande si le chargement à la demande (JIT) est activé";
  }
  return "État de chargement inconnu (liste OpenAI de LM Studio)";
}

export function replyMetrics(done: ChatDoneEvent): string {
  if (done.elapsed_s === null) {
    return "Arrêté avant la fin : le serveur n'a transmis aucune mesure";
  }
  const parts: string[] = [];
  parts.push(
    done.first_token_s === null ? "aucun fragment reçu" : `1er fragment ${nf2.format(done.first_token_s)} s`,
  );
  parts.push(`total ${nf2.format(done.elapsed_s)} s`);
  if (done.completion_tokens === null) {
    parts.push("jetons : non communiqués par LM Studio");
  } else {
    parts.push(`${nf0.format(done.completion_tokens)} jetons générés`);
    const generating = done.elapsed_s - (done.first_token_s ?? 0);
    if (done.completion_tokens > 0 && generating > 0) {
      parts.push(`${nf1.format(done.completion_tokens / generating)} jetons/s`);
    }
  }
  return parts.join(" · ");
}

function ModelFacts({ model }: { model: LocalModel }) {
  const context =
    model.loaded_context_length !== null
      ? `contexte chargé ${nf0.format(model.loaded_context_length)}`
      : null;
  const max = model.max_context_length !== null ? `max ${nf0.format(model.max_context_length)}` : null;
  return (
    <dl className="chat-model-facts">
      <div>
        <dt>État</dt>
        <dd>
          <span className={`chat-load chat-load--${String(model.loaded)}`}>{describeLoad(model)}</span>
        </dd>
      </div>
      <div>
        <dt>Quantification</dt>
        <dd>{model.quantization ?? "inconnue"}</dd>
      </div>
      <div>
        <dt>Taille</dt>
        <dd>{formatSize(model.size_bytes)}</dd>
      </div>
      <div>
        <dt>Paramètres</dt>
        <dd>{model.params ?? "inconnus"}</dd>
      </div>
      <div>
        <dt>Contexte (jetons)</dt>
        <dd>{[context, max].filter(Boolean).join(" · ") || "inconnu"}</dd>
      </div>
      {model.architecture && (
        <div>
          <dt>Architecture</dt>
          <dd>{model.architecture}</dd>
        </div>
      )}
    </dl>
  );
}

function ContextGauge({ turns, model }: { turns: Turn[]; model: LocalModel | undefined }) {
  const last = [...turns].reverse().find((t) => t.done && t.done.prompt_tokens !== null);
  const limit = model?.loaded_context_length ?? model?.max_context_length ?? null;
  if (!last?.done || last.done.prompt_tokens === null) {
    return (
      <p className="chat-context chat-context--unknown">
        Contexte utilisé : inconnu tant que LM Studio n'a pas communiqué de comptage de jetons.
      </p>
    );
  }
  const used = last.done.prompt_tokens + (last.done.completion_tokens ?? 0);
  const ratio = limit ? Math.min(1, used / limit) : null;
  return (
    <div className="chat-context">
      <p>
        Contexte au dernier tour (compté par LM Studio) : {nf0.format(used)}
        {limit ? ` / ${nf0.format(limit)} jetons (${Math.round((ratio ?? 0) * 100)} %)` : " jetons, limite inconnue"}
      </p>
      {ratio !== null && (
        <div
          className={`chat-context__bar ${ratio >= 0.8 ? "chat-context__bar--high" : ""}`}
          role="meter"
          aria-label="Part du contexte utilisée"
          aria-valuemin={0}
          aria-valuemax={100}
          aria-valuenow={Math.round(ratio * 100)}
        >
          <span style={{ width: `${ratio * 100}%` }} />
        </div>
      )}
    </div>
  );
}

function AssistantTurn({ turn, excluded }: { turn: Turn; excluded: boolean }) {
  const [copied, setCopied] = useState(false);
  const copy = async () => {
    try {
      await navigator.clipboard.writeText(turn.content);
      setCopied(true);
      window.setTimeout(() => setCopied(false), 1500);
    } catch {
      setCopied(false);
    }
  };
  return (
    <article className={`chat-turn chat-turn--assistant ${excluded ? "chat-turn--excluded" : ""}`}>
      <header className="chat-turn__who">Modèle</header>
      {turn.reasoning && (
        <details className="chat-reasoning">
          <summary>Raisonnement du modèle ({nf0.format(turn.reasoning.length)} caractères)</summary>
          <p className="chat-text">{turn.reasoning}</p>
        </details>
      )}
      {turn.content ? (
        <p className="chat-text">{turn.content}</p>
      ) : (
        turn.streaming && <p className="chat-waiting">En attente du premier fragment…</p>
      )}
      {turn.error && (
        <p className="chat-error" role="alert">
          Échec ({turn.error.kind}) : {turn.error.detail}
        </p>
      )}
      <footer className="chat-turn__meta">
        {turn.done && <span>{replyMetrics(turn.done)}</span>}
        {turn.done?.cancelled && <span className="chat-flag">arrêté par vous</span>}
        {turn.done?.finish_reason === "length" && (
          <span className="chat-flag">coupé : limite de jetons atteinte</span>
        )}
        {turn.done?.model_matches_request === false && (
          <span className="chat-flag chat-flag--warn">
            LM Studio a répondu avec « {turn.done.model_used} » au lieu du modèle demandé
          </span>
        )}
        {excluded && !turn.streaming && <span className="chat-flag">exclu du contexte envoyé</span>}
        {turn.content && !turn.streaming && (
          <button type="button" className="chat-link-button" onClick={copy}>
            {copied ? "Copié" : "Copier"}
          </button>
        )}
      </footer>
    </article>
  );
}

export function ChatPage() {
  const models = useLocalModels();
  const [settings, setSettings] = useState<ChatSettings>(() => load(SETTINGS_KEY, DEFAULT_SETTINGS));
  const [turns, setTurns] = useState<Turn[]>(loadTurns);
  const [draft, setDraft] = useState("");
  const abortRef = useRef<AbortController | null>(null);
  const endRef = useRef<HTMLDivElement | null>(null);

  const envelope = models.data;
  const catalog = envelope?.status === "real" ? envelope.data : null;
  const chatModels = useMemo(() => (catalog?.models ?? []).filter(isChatModel), [catalog]);
  const selected = chatModels.find((m) => m.key === settings.model);
  const streaming = turns.some((t) => t.streaming);

  useEffect(() => save(SETTINGS_KEY, settings), [settings]);
  useEffect(() => {
    if (!streaming) save(CONVERSATION_KEY, turns);
  }, [turns, streaming]);
  useEffect(() => {
    endRef.current?.scrollIntoView?.({ block: "end" });
  }, [turns]);
  useEffect(() => {
    if (!settings.model && chatModels.length > 0) {
      const preferred = chatModels.find((m) => m.loaded) ?? chatModels[0];
      setSettings((s) => ({ ...s, model: preferred.key }));
    }
  }, [chatModels, settings.model]);
  useEffect(() => () => abortRef.current?.abort(), []);

  const update = (patch: Partial<ChatSettings>) => setSettings((s) => ({ ...s, ...patch }));
  const patchTurn = (id: string, patch: (t: Turn) => Turn) =>
    setTurns((all) => all.map((t) => (t.id === id ? patch(t) : t)));

  const maxTokens = settings.maxTokens.trim() === "" ? undefined : Number(settings.maxTokens);
  const maxTokensValid =
    maxTokens === undefined || (Number.isInteger(maxTokens) && maxTokens >= 1 && maxTokens <= 131072);
  const canSend = !streaming && draft.trim().length > 0 && settings.model !== "" && maxTokensValid;

  const send = async () => {
    if (!canSend) return;
    const question = draft;
    const messages = buildMessages(settings.system, turns, question);
    const userTurn: Turn = { id: newId(), role: "user", content: question };
    const reply: Turn = { id: newId(), role: "assistant", content: "", streaming: true };
    setTurns((all) => [...all, userTurn, reply]);
    setDraft("");
    const controller = new AbortController();
    abortRef.current = controller;
    const final = await streamChat(
      {
        model: settings.model,
        messages,
        ...(settings.useModelTemperature ? {} : { temperature: settings.temperature }),
        ...(maxTokens === undefined ? {} : { max_tokens: maxTokens }),
      },
      (event) => {
        if (event.type === "delta") {
          patchTurn(reply.id, (t) => ({ ...t, content: t.content + event.text }));
        } else if (event.type === "reasoning") {
          patchTurn(reply.id, (t) => ({ ...t, reasoning: (t.reasoning ?? "") + event.text }));
        }
      },
      controller.signal,
    );
    abortRef.current = null;
    patchTurn(reply.id, (t) =>
      final.type === "done"
        ? { ...t, streaming: false, done: final }
        : { ...t, streaming: false, error: { kind: final.kind, detail: final.detail } },
    );
  };

  const onKeyDown = (event: KeyboardEvent<HTMLTextAreaElement>) => {
    if (event.key === "Enter" && !event.shiftKey) {
      event.preventDefault();
      void send();
    }
  };

  const reset = () => {
    abortRef.current?.abort();
    setTurns([]);
  };

  return (
    <div className="page chat-page">
      <header className="page__header">
        <div>
          <h1 className="page__title">Discussion</h1>
          <p className="page__subtitle">
            Converse avec un modèle installé dans LM Studio
            {catalog ? ` (serveur local 127.0.0.1:${catalog.port})` : ""}. Texte seulement : aucun outil, aucune
            exécution.
          </p>
        </div>
        {envelope && (
          <StatusBadge status={envelope.status} title={envelope.detail ?? "Liste fournie par LM Studio"} />
        )}
      </header>

      <div className="chat-layout">
        <aside className="chat-side">
          <Panel
            title="Modèle"
            action={
              <button type="button" className="chat-link-button" onClick={() => void models.refetch()}>
                Actualiser
              </button>
            }
          >
            {models.isLoading && <LoadingState />}
            {envelope && envelope.status !== "real" && (
              <div className="chat-offline">
                <ErrorState detail={envelope.detail} />
                <p className="chat-hint">
                  Dans LM Studio : onglet Developer, démarrer le serveur local. Si APEX tourne dans WSL2, activer le
                  réseau « mirrored » (voir le guide du propriétaire).
                </p>
              </div>
            )}
            {catalog && chatModels.length === 0 && (
              <p className="chat-hint">LM Studio ne propose aucun modèle de discussion (seulement des embeddings ?).</p>
            )}
            {catalog && chatModels.length > 0 && (
              <>
                <label className="chat-field">
                  <span>Modèle utilisé</span>
                  <select value={settings.model} onChange={(e) => update({ model: e.target.value })}>
                    {!selected && settings.model && (
                      <option value={settings.model}>{settings.model} (absent de LM Studio)</option>
                    )}
                    {chatModels.map((m) => (
                      <option key={m.key} value={m.key}>
                        {(m.display_name ?? m.key) + (m.loaded ? " ●" : "")}
                      </option>
                    ))}
                  </select>
                </label>
                {selected ? (
                  <ModelFacts model={selected} />
                ) : (
                  settings.model && (
                    <p className="chat-error">Ce modèle n'est plus proposé par LM Studio : choisissez-en un autre.</p>
                  )
                )}
                {catalog.source === "openai-compat" && (
                  <p className="chat-hint">
                    LM Studio antérieur à 0.4 : seuls les identifiants sont connus (taille, quantification et
                    contexte inconnus).
                  </p>
                )}
              </>
            )}
          </Panel>

          <Panel title="Réglages">
            <label className="chat-field">
              <span>Instructions système (facultatif)</span>
              <textarea
                rows={4}
                value={settings.system}
                maxLength={100000}
                onChange={(e) => update({ system: e.target.value })}
                placeholder="Ex. : Réponds en français, de façon concise."
              />
            </label>
            <label className="chat-check">
              <input
                type="checkbox"
                checked={settings.useModelTemperature}
                onChange={(e) => update({ useModelTemperature: e.target.checked })}
              />
              <span>Température : réglage du modèle dans LM Studio</span>
            </label>
            {!settings.useModelTemperature && (
              <label className="chat-field">
                <span>Température : {nf1.format(settings.temperature)}</span>
                <input
                  type="range"
                  min={0}
                  max={2}
                  step={0.1}
                  value={settings.temperature}
                  onChange={(e) => update({ temperature: Number(e.target.value) })}
                />
              </label>
            )}
            <label className="chat-field">
              <span>Longueur maximale de réponse (jetons, vide = réglage du modèle)</span>
              <input
                inputMode="numeric"
                value={settings.maxTokens}
                onChange={(e) => update({ maxTokens: e.target.value })}
                aria-invalid={!maxTokensValid}
              />
            </label>
            {!maxTokensValid && <p className="chat-error">Entier entre 1 et 131 072 attendu.</p>}
          </Panel>
        </aside>

        <section className="chat-main" aria-label="Conversation">
          <div className="chat-toolbar">
            <ContextGauge turns={turns} model={selected} />
            <button type="button" className="chat-link-button" onClick={reset} disabled={turns.length === 0}>
              Nouvelle conversation
            </button>
          </div>
          <div className="chat-log" aria-live="polite">
            {turns.length === 0 && (
              <p className="chat-empty">Aucun message. Écrivez ci-dessous pour commencer.</p>
            )}
            {turns.map((turn, index) =>
              turn.role === "user" ? (
                <article
                  key={turn.id}
                  className={`chat-turn chat-turn--user ${usableInContext(turns, index) ? "" : "chat-turn--excluded"}`}
                >
                  <header className="chat-turn__who">Vous</header>
                  <p className="chat-text">{turn.content}</p>
                </article>
              ) : (
                <AssistantTurn key={turn.id} turn={turn} excluded={!usableInContext(turns, index)} />
              ),
            )}
            <div ref={endRef} />
          </div>
          <div className="chat-composer">
            <label className="chat-sr" htmlFor="chat-input">
              Votre message
            </label>
            <textarea
              id="chat-input"
              rows={3}
              value={draft}
              maxLength={100000}
              onChange={(e) => setDraft(e.target.value)}
              onKeyDown={onKeyDown}
              placeholder={settings.model ? "Votre message (Entrée pour envoyer, Maj+Entrée pour aller à la ligne)" : "Choisissez d'abord un modèle"}
            />
            {streaming ? (
              <button type="button" className="chat-button chat-button--stop" onClick={() => abortRef.current?.abort()}>
                Arrêter
              </button>
            ) : (
              <button type="button" className="chat-button" onClick={() => void send()} disabled={!canSend}>
                Envoyer
              </button>
            )}
          </div>
        </section>
      </div>
    </div>
  );
}
