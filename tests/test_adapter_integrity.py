import hashlib
import io
import unittest
from dataclasses import replace

from apex.adapter_integrity import CHUNK_BYTES, verify_adapter
from apex.adapter_manifest import AdapterCandidate
from tests.test_adapter_manifest import plan


class RecordingStream(io.BytesIO):
    def __init__(self, data):
        super().__init__(data)
        self.requests = []

    def read(self, size=-1):
        self.requests.append(size)
        return super().read(size)


class TestAdapterIntegrity(unittest.TestCase):
    def setUp(self):
        self.plan = plan()
        self.data = b"x" * (CHUNK_BYTES + 19)
        self.candidate = AdapterCandidate(
            self.plan.fingerprint, hashlib.sha256(self.data).hexdigest(),
            self.plan.base_revision_sha)

    def verify(self, stream, **kwargs):
        return verify_adapter(stream, kwargs.get("candidate", self.candidate),
                              kwargs.get("plan", self.plan),
                              max_bytes=kwargs.get("max_bytes", len(self.data)))

    def test_exact_budget_and_bounded_reads(self):
        stream = RecordingStream(self.data)
        report = self.verify(stream)
        self.assertTrue(report["digest_matches"])
        self.assertEqual(report["size_bytes"], len(self.data))
        self.assertEqual(report["actual_sha256"], self.candidate.adapter_sha)
        self.assertEqual(report["plan_sha256"], self.plan.fingerprint)
        self.assertFalse(stream.closed)
        self.assertTrue(all(0 < n <= CHUNK_BYTES for n in stream.requests))
        for key in ("origin_verified", "format_verified", "licence_verified",
                    "activation_authorized"):
            self.assertIs(report[key], False)

    def test_same_size_corruption(self):
        self.assertFalse(self.verify(io.BytesIO(b"y" + self.data[1:]))["digest_matches"])

    def test_truncation(self):
        self.assertFalse(self.verify(io.BytesIO(self.data[:-1]))["digest_matches"])

    def test_oversize_stops_at_budget_plus_one(self):
        stream = RecordingStream(self.data)
        with self.assertRaises(ValueError):
            self.verify(stream, max_bytes=10)
        self.assertEqual(stream.tell(), 11)

    def test_empty(self):
        with self.assertRaises(ValueError):
            self.verify(io.BytesIO())

    def test_bad_budget(self):
        for budget in (True, 0, -1, 1.5, None):
            with self.subTest(budget=budget), self.assertRaises(ValueError):
                self.verify(io.BytesIO(self.data), max_bytes=budget)

    def test_wrong_plan_never_reads(self):
        stream = RecordingStream(self.data)
        with self.assertRaises(ValueError):
            self.verify(stream, plan=replace(self.plan, rank=16))
        self.assertEqual(stream.requests, [])

    def test_wrong_base_never_reads(self):
        stream = RecordingStream(self.data)
        with self.assertRaises(ValueError):
            self.verify(stream, candidate=replace(self.candidate, base_revision_sha="f"*64))
        self.assertEqual(stream.requests, [])

    def test_offset_refused(self):
        stream = io.BytesIO(self.data)
        stream.seek(1)
        with self.assertRaises(ValueError):
            self.verify(stream)

    def test_text_stream_refused(self):
        with self.assertRaises(ValueError):
            self.verify(io.StringIO("text"))

    def test_oversized_read_response_refused(self):
        class Broken(io.BytesIO):
            def read(self, size):
                return b"x" * (size + 1)
        with self.assertRaises(ValueError):
            self.verify(Broken(self.data))

    def test_short_reads_supported(self):
        class Short(io.BytesIO):
            def read(self, size):
                return super().read(min(13, size))
        self.assertTrue(self.verify(Short(self.data))["digest_matches"])
