import io
import json
import sys
import unittest
from contextlib import redirect_stdout
from unittest.mock import MagicMock, patch

from apex.local_embedding_recipe import MODEL, FIXTURES, _inputs, qualify_local_embedding
from scripts.qualify_memory_embedding import main

REVISION = "a"*64


def tags(**overrides):
    row = {"name": MODEL, "model": MODEL, "digest": REVISION, "size": 1234,
           "details": {"format": "gguf"}}
    row.update(overrides)
    return {"models": [row]}


def embeddings(**overrides):
    result = {"model": MODEL, "embeddings": [[1., 0.] for _ in _inputs()]}
    result.update(overrides)
    return result


def response(payload):
    manager = MagicMock()
    manager.__enter__.return_value.read.return_value = (
        payload if isinstance(payload, bytes) else json.dumps(payload).encode("utf-8"))
    return manager


class LocalEmbeddingRecipeTests(unittest.TestCase):
    def run_recipe(self, values=None, **kwargs):
        opener = MagicMock()
        opener.open.side_effect = [response(value) for value in (values or [tags(), embeddings(), tags()])]
        options = {"expected_revision_sha256": REVISION, "local_runtime_confirmed": True, **kwargs}
        with patch("apex.local_embedding_recipe.urllib.request.build_opener", return_value=opener) as factory:
            result = qualify_local_embedding(**options)
        return result, opener, factory

    def test_public_fixture_recipe(self):
        report, opener, factory = self.run_recipe(timeout=30)
        self.assertEqual(report["fixture_inputs"], 12)
        self.assertEqual(report["dimension"], 2)
        self.assertEqual(report["fixture_evaluation"]["cases_total"], 4)
        self.assertFalse(report["production_qualified"])
        requests = [call.args[0] for call in opener.open.call_args_list]
        self.assertEqual([r.full_url for r in requests],
                         ["http://127.0.0.1:11434/api/tags",
                          "http://127.0.0.1:11434/api/embed",
                          "http://127.0.0.1:11434/api/tags"])
        self.assertEqual([r.get_method() for r in requests], ["GET", "POST", "GET"])
        data = json.loads(requests[1].data)
        self.assertEqual(data, {"model": MODEL, "input": list(_inputs()), "truncate": False})
        self.assertTrue(all(call.kwargs["timeout"] == 30 for call in opener.open.call_args_list))
        self.assertEqual(factory.call_args.args[0].proxies, {})
        self.assertEqual(factory.call_args.args[1].__class__.__name__, "_NoRedirect")

    def test_no_raw_text_or_vectors_exported(self):
        result, _, _ = self.run_recipe()
        wire = json.dumps(result)
        for text in _inputs():
            self.assertNotIn(text, wire)
        self.assertNotIn("query_vector", wire)
        self.assertNotIn("embeddings", wire)

    def test_explicit_opt_in(self):
        with patch("apex.local_embedding_recipe.urllib.request.build_opener") as factory:
            for opts in ({"local_runtime_confirmed": False}, {"local_runtime_confirmed": 1},
                         {"expected_revision_sha256": "bad"}, {"timeout": 301}):
                with self.subTest(opts=opts), self.assertRaises(ValueError):
                    qualify_local_embedding(**{"expected_revision_sha256": REVISION,
                                               "local_runtime_confirmed": True, **opts})
            factory.assert_not_called()

    def test_missing_model(self):
        with self.assertRaises(ValueError):
            self.run_recipe([{"models": []}])

    def test_wrong_revision(self):
        with self.assertRaises(ValueError):
            self.run_recipe([tags(digest="b"*64)])

    def test_cloud_like_or_nonlocal_metadata_rejected(self):
        for row in (tags(remote_model="remote"), tags(remote_host="remote"), tags(size=0),
                    tags(details={"format": "unknown"})):
            with self.subTest(row=row), self.assertRaises(ValueError):
                self.run_recipe([row])

    def test_duplicate_tag_rejected(self):
        row = tags()["models"][0]
        with self.assertRaises(ValueError):
            self.run_recipe([{"models": [row, row]}])

    def test_revision_change_rejected(self):
        with self.assertRaises(ValueError):
            self.run_recipe([tags(), embeddings(), tags(digest="b"*64)])

    def test_response_model_mismatch(self):
        with self.assertRaises(ValueError):
            self.run_recipe([tags(), embeddings(model="different")])

    def test_response_count_mismatch(self):
        with self.assertRaises(ValueError):
            self.run_recipe([tags(), embeddings(embeddings=[[1., 0.]])])

    def test_invalid_vector_rejected(self):
        for vector in ([0., 0.], [1., float("nan")], [True, 1.], [1.], {"bad": 1}):
            values = [[1., 0.] for _ in _inputs()]
            values[-1] = vector
            with self.subTest(vector=vector), self.assertRaises(ValueError):
                self.run_recipe([tags(), embeddings(embeddings=values)])

    def test_duplicate_json_key_rejected(self):
        with self.assertRaises(ValueError):
            self.run_recipe([b'{"models":[],"models":[]}'])

    def test_response_size_bound(self):
        with self.assertRaises(ValueError):
            self.run_recipe([b"x"*(4*1024*1024+1)])

    def test_runtime_failure_redacted(self):
        opener = MagicMock()
        opener.open.side_effect = OSError("private diagnostic")
        with patch("apex.local_embedding_recipe.urllib.request.build_opener", return_value=opener), \
                self.assertRaisesRegex(ValueError, "^local embedding runtime response unavailable or invalid$"):
            qualify_local_embedding(expected_revision_sha256=REVISION, local_runtime_confirmed=True)

    def test_fixed_labels(self):
        report, _, _ = self.run_recipe()
        rows = report["fixture_evaluation"]["modes"]["vector"]["cases"]
        self.assertEqual({row["case"] for row in rows}, {fixture.label for fixture in FIXTURES})

    def test_unrelated_fixture_hybrid_abstains_when_vectors_below_threshold(self):
        values = [[1., 0.] for _ in _inputs()]
        cursor = 0
        for fixture in FIXTURES:
            if fixture.label == "unrelated-query":
                for j in range(len(fixture.documents)):
                    values[cursor + 1 + j] = [0., 1.]
            cursor += 1 + len(fixture.documents)
        report, _, _ = self.run_recipe([tags(), embeddings(embeddings=values), tags()])
        modes = report["fixture_evaluation"]["modes"]
        statuses = {name: next(row["status"] for row in result["cases"]
                               if row["case"] == "unrelated-query")
                    for name, result in modes.items()}
        # E145: the lexical baseline also abstains on function-word-only overlap.
        self.assertEqual(statuses, {"lexical": "PASS", "vector": "PASS", "hybrid": "PASS"})


class LocalEmbeddingCLITests(unittest.TestCase):
    def test_cli_no_confirmation(self):
        with patch.object(sys, "argv", ["qualify_memory_embedding", "--revision", REVISION]), \
                redirect_stdout(io.StringIO()) as out:
            self.assertEqual(main(), 2)
        self.assertIn("error", json.loads(out.getvalue()))

    def test_cli_failure_has_local_topology_hint_without_private_details(self):
        with patch.object(sys, "argv", ["qualify_memory_embedding", "--revision", REVISION,
                                         "--confirm-local-runtime"]), \
                patch("scripts.qualify_memory_embedding.qualify_local_embedding",
                      side_effect=ValueError("private diagnostic")), redirect_stdout(io.StringIO()) as out:
            self.assertEqual(main(), 2)
        report = json.loads(out.getvalue())
        self.assertIn("127.0.0.1:11434", report["hint"])
        self.assertIn("Windows or WSL", report["hint"])
        self.assertNotIn("private diagnostic", out.getvalue())

    def test_cli_report_success_descriptive(self):
        with patch.object(sys, "argv", ["qualify_memory_embedding", "--revision", REVISION,
                                         "--confirm-local-runtime"]), \
                patch("scripts.qualify_memory_embedding.qualify_local_embedding",
                      return_value={"production_qualified": False}), redirect_stdout(io.StringIO()) as out:
            self.assertEqual(main(), 0)
        self.assertFalse(json.loads(out.getvalue())["production_qualified"])
