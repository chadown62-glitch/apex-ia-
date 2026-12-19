"""E153: the roadmap traceability matrix (#78) stays complete, honest and in sync."""

from __future__ import annotations

import importlib.util
import pathlib
import re
import unittest
from dataclasses import replace

from apex import feature_matrix
from apex.feature_matrix import FEATURES, Feature, render_markdown, summary, validate
from apex.qualification_register import FIRST_BATCH, PROPOSALS

ROOT = pathlib.Path(__file__).resolve().parents[1]


def _catalog() -> dict[str, tuple[str, str]]:
    rows = {}
    for line in (ROOT / "docs" / "ROADMAP_50_PROPOSALS.md").read_text(encoding="utf-8").splitlines():
        match = re.match(r"\| (APEX-RD-\d{3}) \| (P\d) \| (.*?) \|$", line)
        if match:
            rows[match.group(1)] = (match.group(2), match.group(3))
    return rows


class TestMatrixContent(unittest.TestCase):
    def test_covers_exactly_the_50_proposals(self) -> None:
        validate()
        self.assertEqual({f.id for f in FEATURES}, PROPOSALS)
        self.assertEqual(len(FEATURES), 50)

    def test_titles_and_priorities_match_the_approved_catalog(self) -> None:
        catalog = _catalog()
        self.assertEqual(set(catalog), PROPOSALS)
        for f in FEATURES:
            priority, text = catalog[f.id]
            self.assertEqual(f.priority, priority, f.id)
            words = [w for w in re.findall(r"\w+", f.title.lower()) if len(w) > 3]
            self.assertTrue(
                words and all(w in text.lower() for w in words), f"{f.id}: {f.title!r} vs catalog"
            )

    def test_every_evidence_reference_is_a_committed_readiness_document(self) -> None:
        for f in FEATURES:
            for ref in f.evidence:
                self.assertTrue((ROOT / "docs" / f"READINESS_{ref}.md").is_file(), f"{f.id}: {ref}")

    def test_every_backend_module_exists(self) -> None:
        for f in FEATURES:
            for module in f.backend:
                self.assertIsNotNone(importlib.util.find_spec(module), f"{f.id}: {module}")

    def test_every_menu_route_is_a_panel_route(self) -> None:
        data = (ROOT / "frontend" / "src" / "specialties" / "data.ts").read_text(encoding="utf-8")
        routes = set(re.findall(r'path: "([^"]+)"', data))
        for f in FEATURES:
            if f.menu_route is not None:
                self.assertIn(f.menu_route, routes, f.id)

    def test_nothing_is_owner_validated_and_menu_items_cite_evidence(self) -> None:
        data = summary()
        self.assertEqual(data["owner_validated"], 0)
        self.assertEqual(sum(data["by_status"].values()), 50)
        self.assertEqual(sum(1 for f in data["features"] if f["first_batch"]), len(FIRST_BATCH))
        for f in FEATURES:
            if f.status in ("in_menu", "read_only"):
                self.assertTrue(f.menu_route and f.evidence, f.id)


class TestValidationRefusesDishonestRows(unittest.TestCase):
    def _swap(self, feature: Feature) -> tuple[Feature, ...]:
        return tuple(feature if f.id == feature.id else f for f in FEATURES)

    def test_refusals(self) -> None:
        first = FEATURES[0]
        bad = [
            FEATURES[:-1],
            (*FEATURES, FEATURES[0]),
            self._swap(replace(first, status="done")),
            self._swap(replace(first, domain="Ailleurs")),
            self._swap(replace(first, status="in_menu", menu_route=None)),
            self._swap(replace(first, status="in_menu", menu_route="/chat", evidence=())),
            self._swap(replace(first, status="offline", backend=())),
            self._swap(replace(first, owner_validated=True)),
            self._swap(replace(first, missing=" ")),
        ]
        for features in bad:
            with self.assertRaises(ValueError):
                validate(features)


class TestCommittedDocument(unittest.TestCase):
    def test_docs_feature_matrix_is_up_to_date(self) -> None:
        committed = (ROOT / "docs" / "FEATURE_MATRIX.md").read_text(encoding="utf-8")
        self.assertEqual(
            committed,
            render_markdown(),
            "regenerate: python -m apex.feature_matrix > docs/FEATURE_MATRIX.md",
        )

    def test_schema_name(self) -> None:
        self.assertEqual(feature_matrix.SCHEMA, "apex.feature-matrix.v1")


if __name__ == "__main__":
    unittest.main()
