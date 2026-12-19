"""E153: GET /api/v1/features exposes the matrix unchanged, without any database."""

from __future__ import annotations

import unittest

from fastapi.testclient import TestClient

from apex.api.app import create_app
from apex.feature_matrix import FEATURES, summary


class TestFeaturesRoute(unittest.TestCase):
    def test_returns_the_whole_matrix_as_real(self) -> None:
        body = TestClient(create_app()).get("/api/v1/features").json()
        self.assertEqual(body["status"], "real")
        data = body["data"]
        expected = summary()
        self.assertEqual(data["schema_id"], expected["schema"])
        self.assertEqual(data["total"], 50)
        self.assertEqual(data["by_status"], expected["by_status"])
        self.assertEqual(data["owner_validated"], 0)
        self.assertEqual([f["id"] for f in data["features"]], sorted(f.id for f in FEATURES))
        self.assertEqual(data["features"], expected["features"])
        self.assertEqual(len(data["domains"]), 8)


if __name__ == "__main__":
    unittest.main()
