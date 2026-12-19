/**
 * Modèles locaux — every model the local LM Studio server exposes (E152).
 * Read-only: loading and unloading stay in LM Studio. Unknown fields are
 * shown as unknown, never guessed.
 */

import { Link } from "react-router-dom";

import { useLocalModels } from "../api/hooks";
import { EmptyState, ErrorState, LoadingState } from "../components/common/EmptyState";
import { Panel } from "../components/common/Panel";
import { StatusBadge } from "../components/status/StatusBadge";
import { describeLoad, formatSize } from "./ChatPage";
import "./chat.css";
import "./pages.css";

const nf0 = new Intl.NumberFormat("fr-FR");

function typeLabel(type: string | null): string {
  if (type === "llm") return "Discussion (LLM)";
  if (type === "embedding") return "Embeddings";
  return type ?? "inconnu";
}

export function LocalModelsPage() {
  const models = useLocalModels();
  const envelope = models.data;
  const catalog = envelope?.status === "real" ? envelope.data : null;
  const loaded = catalog?.models.filter((m) => m.loaded).length ?? 0;

  return (
    <div className="page">
      <header className="page__header">
        <div>
          <h1 className="page__title">Modèles locaux</h1>
          <p className="page__subtitle">
            Modèles proposés par LM Studio{catalog ? ` sur 127.0.0.1:${catalog.port}` : ""}. Le chargement et le
            téléchargement se font dans LM Studio ; APEX ne télécharge rien.
          </p>
        </div>
        {envelope && <StatusBadge status={envelope.status} title={envelope.detail ?? undefined} />}
      </header>

      <Panel
        title={catalog ? `${catalog.models.length} modèles, ${loaded} chargé(s)` : "Modèles"}
        action={
          <button type="button" className="chat-link-button" onClick={() => void models.refetch()}>
            Actualiser
          </button>
        }
        dense
      >
        {models.isLoading && <LoadingState />}
        {envelope && envelope.status !== "real" && <ErrorState detail={envelope.detail} />}
        {catalog && catalog.models.length === 0 && (
          <EmptyState title="Aucun modèle" detail="LM Studio répond mais ne propose aucun modèle." />
        )}
        {catalog && catalog.models.length > 0 && (
          <div className="models-table-wrap">
            <table className="models-table">
              <thead>
                <tr>
                  <th>Modèle</th>
                  <th>Type</th>
                  <th>État</th>
                  <th>Quantification</th>
                  <th>Taille</th>
                  <th>Paramètres</th>
                  <th>Contexte max</th>
                  <th />
                </tr>
              </thead>
              <tbody>
                {catalog.models.map((m) => (
                  <tr key={m.key}>
                    <td>
                      <div>{m.display_name ?? m.key}</div>
                      <div className="models-table__key">{m.key}</div>
                    </td>
                    <td>{typeLabel(m.type)}</td>
                    <td className={`chat-load chat-load--${String(m.loaded)}`}>{describeLoad(m)}</td>
                    <td>{m.quantization ?? "inconnue"}</td>
                    <td className="models-table__nowrap">{formatSize(m.size_bytes)}</td>
                    <td>{m.params ?? "inconnus"}</td>
                    <td>{m.max_context_length === null ? "inconnu" : nf0.format(m.max_context_length)}</td>
                    <td>{(m.type === null || m.type === "llm") && <Link to="/chat">Discuter</Link>}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
        {catalog && catalog.skipped > 0 && (
          <p className="chat-hint">{catalog.skipped} entrée(s) illisible(s) ignorée(s) dans la liste de LM Studio.</p>
        )}
      </Panel>
    </div>
  );
}
