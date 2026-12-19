/**
 * Fonctionnalités — every approved proposal and every menu entry, with an
 * honest status (E153, issue #78). Data comes from GET /api/v1/features
 * (apex/feature_matrix.py) and the panel's own menu registry; nothing here
 * turns a planned or offline item into a working one.
 */

import { useMemo, useState } from "react";
import { Link } from "react-router-dom";

import { useFeatures } from "../api/hooks";
import type { Feature, FeatureStatus } from "../api/types";
import { ErrorState, LoadingState } from "../components/common/EmptyState";
import { Panel } from "../components/common/Panel";
import { StatusBadge } from "../components/status/StatusBadge";
import { SPECIALTY_DEFINITIONS } from "../specialties/data";
import "./features.css";
import "./pages.css";

const REPO_DOCS = "https://github.com/chadown62-glitch/apex-ia-/blob/main/docs";

export const STATUS_LABEL: Record<FeatureStatus, string> = {
  in_menu: "Dans le menu",
  read_only: "Visible, action ailleurs",
  offline: "Hors ligne (CLI / bibliothèque)",
  planned: "Prévu",
};

const STATUS_HELP: Record<FeatureStatus, string> = {
  in_menu: "Utilisable depuis le panneau, de bout en bout.",
  read_only: "Affiché dans le panneau comme information ; l'action elle-même n'est pas faite par APEX.",
  offline: "Code et tests existants, mais pas accessible depuis le panneau : pas encore une fonction utilisateur.",
  planned: "Approuvé, rien d'utilisable pour l'instant.",
};

const ORDER: FeatureStatus[] = ["in_menu", "read_only", "offline", "planned"];

function FeatureRow({ feature }: { feature: Feature }) {
  return (
    <li className="feature-row">
      <div className="feature-row__head">
        <span className="feature-row__id">{feature.id}</span>
        <span className="feature-row__title">{feature.title}</span>
        <span className={`feature-status feature-status--${feature.status}`}>{STATUS_LABEL[feature.status]}</span>
      </div>
      <div className="feature-row__meta">
        <span>{feature.priority}</span>
        {feature.first_batch && <span>1er lot</span>}
        {feature.menu_route && (
          <span>
            Menu : <Link to={feature.menu_route}>{feature.menu_route}</Link>
          </span>
        )}
        <span>{feature.owner_validated ? "Validé par le propriétaire" : "Non validé par le propriétaire"}</span>
      </div>
      <p className="feature-row__missing">{feature.missing}</p>
      {(feature.evidence.length > 0 || feature.backend.length > 0) && (
        <div className="feature-row__refs">
          {feature.evidence.map((ref) => (
            <a key={ref} href={`${REPO_DOCS}/READINESS_${ref}.md`} target="_blank" rel="noreferrer">
              {ref}
            </a>
          ))}
          {feature.backend.map((module) => (
            <code key={module}>{module}</code>
          ))}
        </div>
      )}
    </li>
  );
}

export function FeaturesPage() {
  const features = useFeatures();
  const [domain, setDomain] = useState("");
  const [status, setStatus] = useState<FeatureStatus | "">("");
  const [query, setQuery] = useState("");

  const envelope = features.data;
  const matrix = envelope?.status === "real" ? envelope.data : null;

  const filtered = useMemo(() => {
    const q = query.trim().toLowerCase();
    return (matrix?.features ?? []).filter(
      (f) =>
        (!domain || f.domain === domain) &&
        (!status || f.status === status) &&
        (!q || `${f.id} ${f.title} ${f.missing}`.toLowerCase().includes(q)),
    );
  }, [matrix, domain, status, query]);

  const byDomain = useMemo(() => {
    const groups = new Map<string, Feature[]>();
    for (const d of matrix?.domains ?? []) groups.set(d, []);
    for (const f of filtered) groups.get(f.domain)?.push(f);
    return [...groups.entries()].filter(([, list]) => list.length > 0);
  }, [matrix, filtered]);

  return (
    <div className="page">
      <header className="page__header">
        <div>
          <h1 className="page__title">Fonctionnalités</h1>
          <p className="page__subtitle">
            Les 50 propositions approuvées et les entrées du menu, avec leur état réel. Une fonction n'est terminée
            que si elle est dans le menu, testée, documentée et validée sur ton PC.
          </p>
        </div>
        {envelope && <StatusBadge status={envelope.status} title={envelope.detail ?? "Matrice du backend"} />}
      </header>

      {features.isLoading && <LoadingState />}
      {envelope && envelope.status !== "real" && <ErrorState detail={envelope.detail} />}

      {matrix && (
        <>
          <div className="feature-summary">
            {ORDER.map((s) => (
              <button
                key={s}
                type="button"
                className={`feature-summary__card feature-summary__card--${s} ${status === s ? "is-active" : ""}`}
                onClick={() => setStatus(status === s ? "" : s)}
                aria-pressed={status === s}
                title={STATUS_HELP[s]}
              >
                <span className="feature-summary__count">{matrix.by_status[s]}</span>
                <span className="feature-summary__label">{STATUS_LABEL[s]}</span>
              </button>
            ))}
            <div className="feature-summary__card feature-summary__card--owner">
              <span className="feature-summary__count">
                {matrix.owner_validated} / {matrix.total}
              </span>
              <span className="feature-summary__label">Validées par le propriétaire</span>
            </div>
          </div>

          <div className="feature-filters">
            <label>
              <span>Domaine</span>
              <select value={domain} onChange={(e) => setDomain(e.target.value)}>
                <option value="">Tous</option>
                {matrix.domains.map((d) => (
                  <option key={d} value={d}>
                    {d}
                  </option>
                ))}
              </select>
            </label>
            <label>
              <span>État</span>
              <select value={status} onChange={(e) => setStatus(e.target.value as FeatureStatus | "")}>
                <option value="">Tous</option>
                {ORDER.map((s) => (
                  <option key={s} value={s}>
                    {STATUS_LABEL[s]}
                  </option>
                ))}
              </select>
            </label>
            <label className="feature-filters__search">
              <span>Recherche</span>
              <input value={query} onChange={(e) => setQuery(e.target.value)} placeholder="ID, titre, manque…" />
            </label>
            <span className="feature-filters__count">
              {filtered.length} / {matrix.total} affichées
            </span>
          </div>

          {byDomain.map(([name, list]) => (
            <Panel key={name} title={`${name} (${list.length})`}>
              <ul className="feature-list">
                {list.map((f) => (
                  <FeatureRow key={f.id} feature={f} />
                ))}
              </ul>
            </Panel>
          ))}
          {byDomain.length === 0 && <p className="chat-hint">Aucune proposition ne correspond aux filtres.</p>}
        </>
      )}

      <Panel title="Entrées du menu">
        <ul className="feature-menu">
          {SPECIALTY_DEFINITIONS.map((s) => (
            <li key={s.id}>
              <Link to={s.path}>
                <span aria-hidden="true">{s.icon}</span> {s.label}
              </Link>
              <StatusBadge status={s.status === "real" ? "real" : "planned"} />
              <span className="feature-menu__desc">{s.description}</span>
            </li>
          ))}
        </ul>
      </Panel>
    </div>
  );
}
