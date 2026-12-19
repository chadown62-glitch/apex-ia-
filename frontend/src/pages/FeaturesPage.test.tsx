import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { fireEvent, render, screen, within } from "@testing-library/react";
import { MemoryRouter } from "react-router-dom";
import { afterEach, describe, expect, it, vi } from "vitest";

import type { Feature, FeatureMatrix } from "../api/types";
import { FeaturesPage } from "./FeaturesPage";

function feature(overrides: Partial<Feature>): Feature {
  return {
    id: "APEX-RD-001",
    title: "Fine-tuning SFT",
    priority: "P0",
    domain: "Spécialisation et entraînement",
    status: "offline",
    menu_route: null,
    backend: ["apex.adapter_preflight"],
    evidence: ["E120"],
    missing: "Préparation hors ligne seulement.",
    owner_validated: false,
    first_batch: false,
    ...overrides,
  };
}

const MATRIX: FeatureMatrix = {
  schema_id: "apex.feature-matrix.v1",
  total: 3,
  first_batch_total: 1,
  by_status: { in_menu: 1, read_only: 0, offline: 1, planned: 1 },
  owner_validated: 0,
  domains: ["Modèles", "Spécialisation et entraînement", "Outils et modules"],
  features: [
    feature({}),
    feature({
      id: "APEX-RD-035",
      title: "Registre de modèles",
      domain: "Modèles",
      status: "in_menu",
      menu_route: "/models",
      evidence: ["E151", "E152"],
      first_batch: true,
      missing: "Comparaison de variantes hors panneau.",
    }),
    feature({
      id: "APEX-RD-044",
      title: "Module 3D",
      domain: "Outils et modules",
      status: "planned",
      priority: "P2",
      menu_route: "/design-studio",
      backend: [],
      evidence: [],
      missing: "Rien de livré.",
    }),
  ],
};

function renderPage(body: unknown) {
  vi.stubGlobal(
    "fetch",
    vi.fn().mockResolvedValue(new Response(JSON.stringify(body), { headers: { "Content-Type": "application/json" } })),
  );
  const client = new QueryClient({ defaultOptions: { queries: { retry: false } } });
  return render(
    <QueryClientProvider client={client}>
      <MemoryRouter>
        <FeaturesPage />
      </MemoryRouter>
    </QueryClientProvider>,
  );
}

afterEach(() => vi.unstubAllGlobals());

describe("FeaturesPage", () => {
  it("shows every item grouped by domain with honest status, evidence and missing work", async () => {
    renderPage({ status: "real", data: MATRIX, detail: null });
    expect(await screen.findByText("Registre de modèles")).toBeInTheDocument();
    expect(screen.getByText("3 / 3 affichées")).toBeInTheDocument();
    expect(screen.getByText("0 / 3")).toBeInTheDocument();
    expect(screen.getAllByText("Non validé par le propriétaire")).toHaveLength(3);
    const row = screen.getByText("Registre de modèles").closest("li") as HTMLElement;
    expect(within(row).getByText("Dans le menu")).toBeInTheDocument();
    expect(within(row).getByRole("link", { name: "/models" })).toHaveAttribute("href", "/models");
    expect(within(row).getByRole("link", { name: "E151" }).getAttribute("href")).toMatch(/READINESS_E151\.md$/);
    expect(within(row).getByText("1er lot")).toBeInTheDocument();
    expect(screen.getByText("Rien de livré.")).toBeInTheDocument();
    expect(screen.getByText("Modèles (1)")).toBeInTheDocument();
  });

  it("filters by status card, domain and text", async () => {
    renderPage({ status: "real", data: MATRIX, detail: null });
    await screen.findByText("Registre de modèles");
    fireEvent.click(screen.getByRole("button", { name: /Prévu/ }));
    expect(screen.getByText("1 / 3 affichées")).toBeInTheDocument();
    expect(screen.queryByText("Registre de modèles")).not.toBeInTheDocument();
    expect(screen.getByText("Module 3D")).toBeInTheDocument();
    fireEvent.click(screen.getByRole("button", { name: /Prévu/ }));
    fireEvent.change(screen.getByLabelText("Domaine"), { target: { value: "Spécialisation et entraînement" } });
    expect(screen.getByText("1 / 3 affichées")).toBeInTheDocument();
    fireEvent.change(screen.getByLabelText("Domaine"), { target: { value: "" } });
    fireEvent.change(screen.getByLabelText("Recherche"), { target: { value: "variantes" } });
    expect(screen.getByText("1 / 3 affichées")).toBeInTheDocument();
    fireEvent.change(screen.getByLabelText("Recherche"), { target: { value: "zzz" } });
    expect(screen.getByText("Aucune proposition ne correspond aux filtres.")).toBeInTheDocument();
  });

  it("lists every menu entry with its real or planned badge", async () => {
    renderPage({ status: "real", data: MATRIX, detail: null });
    await screen.findByText("Registre de modèles");
    const menu = screen.getByText("Entrées du menu").closest("section") as HTMLElement;
    expect(within(menu).getByRole("link", { name: /Discussion/ })).toHaveAttribute("href", "/chat");
    expect(within(menu).getByRole("link", { name: /Fonctionnalités/ })).toHaveAttribute("href", "/features");
    expect(within(menu).getAllByText("PLANNED").length).toBeGreaterThan(0);
  });

  it("reports an unavailable API instead of an empty matrix", async () => {
    renderPage({ status: "unknown", data: null, detail: "API injoignable" });
    expect(await screen.findByText("API injoignable")).toBeInTheDocument();
    expect(screen.queryByText(/affichées/)).not.toBeInTheDocument();
  });
});
