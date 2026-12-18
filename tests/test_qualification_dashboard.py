import json
import subprocess
import sys
import tempfile
import unittest
from html.parser import HTMLParser
from pathlib import Path

from apex.qualification_dashboard import render_html
from apex.qualification_register_report import load_report
from tests.test_qualification_register_report import fixture


class Tags(HTMLParser):
    def __init__(self, value):
        super().__init__()
        self.elements = []
        self.feed(value)

    def handle_starttag(self, name, attrs):
        self.elements.append((name, dict(attrs)))


class DashboardTests(unittest.TestCase):
    def display(self, data=None):
        return render_html(load_report(fixture() if data is None else data))

    def test_complete_table(self):
        value = self.display()
        self.assertIn("First delivery batch (25)", value)
        self.assertIn("Remaining roadmap proposals (25)", value)
        for i in range(1, 51):
            self.assertEqual(value.count(f"APEX-RD-{i:03d}"), 1)

    def test_declared_not_production(self):
        value = self.display()
        self.assertIn("Production qualification not established", value)
        self.assertIn("No release authorization", value)
        self.assertIn("caller declarations", value)
        self.assertIn(">1/25<", value)
        self.assertIn(">1/50<", value)

    def test_empty(self):
        data = fixture()
        data["entries"] = []
        value = self.display(data)
        self.assertIn(">0/25<", value)
        self.assertIn(">0/50<", value)
        self.assertEqual(value.count(">No evidence<"), 50)

    def test_escaped_scope(self):
        data = fixture()
        data["scope"]["build"] = '<img src="local" onerror="bad">'
        for row in data["entries"]:
            row["scope"]["build"] = data["scope"]["build"]
        value = self.display(data)
        self.assertNotIn("<img", value)
        self.assertIn("&lt;img src=&quot;local&quot;", value)

    def test_escaped_evidence(self):
        data = fixture()
        data["entries"][0]["evidence_ref"] = '<a href="https://invalid.example">ref & text</a>'
        value = self.display(data)
        self.assertNotIn("<a href=", value)
        self.assertIn("&lt;a href=&quot;https://invalid.example&quot;&gt;ref &amp; text&lt;/a&gt;", value)

    def test_no_active_content(self):
        value = self.display()
        tags = Tags(value).elements
        self.assertFalse(any(name in {"script", "iframe", "a", "link", "form", "img", "object"} for name, _ in tags))
        self.assertFalse(any(k.startswith("on") or k in {"href", "src"} for _, attrs in tags for k in attrs))
        self.assertIn("default-src 'none'", value)

    def test_table_headers(self):
        tags = Tags(self.display()).elements
        self.assertEqual(sum(name == "table" for name, _ in tags), 3)
        self.assertEqual(sum(name == "th" and attrs.get("scope") == "row" for name, attrs in tags), 55)

    def test_deterministic(self):
        data = fixture()
        expected = self.display(data)
        data["entries"].reverse()
        self.assertEqual(expected, self.display(data))

    def test_unicode(self):
        data = fixture()
        data["scope"]["model"] = "模型"
        for row in data["entries"]:
            row["scope"]["model"] = data["scope"]["model"]
        self.assertIn("模型", self.display(data))

    def test_cli_html(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "register.json"
            path.write_text(json.dumps(fixture()), encoding="utf-8")
            result = subprocess.run([sys.executable, "-m", "scripts.report_qualification", str(path),
                                     "--format", "html"], capture_output=True, encoding="utf-8", timeout=10)
        self.assertEqual(result.returncode, 0)
        self.assertTrue(result.stdout.startswith("<!doctype html>"))
        self.assertIn("No release authorization", result.stdout)

    def test_invalid_cli_html(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "register.json"
            path.write_text("{}", encoding="utf-8")
            result = subprocess.run([sys.executable, "-m", "scripts.report_qualification", str(path),
                                     "--format", "html"], capture_output=True, encoding="utf-8", timeout=10)
        self.assertEqual(result.returncode, 2)
        self.assertNotIn("<html", result.stdout)
