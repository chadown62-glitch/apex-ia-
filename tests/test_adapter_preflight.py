import unittest
from dataclasses import replace

from apex.adapter_preflight import preflight
from tests.test_corpus_preflight import setup
from tests.test_qualification_receipt import hardware


def check(**params):
    split, plan = setup()
    args = dict(gpu_index=0, ram_estimate_bytes=7000, ram_margin_bytes=1000,
                vram_estimate_bytes=3000, vram_margin_bytes=1000)
    args.update(params)
    return preflight(plan, split, hardware(), **args)


class AdapterPreflightTests(unittest.TestCase):
    def test_fit_not_authorization(self):
        value = check()
        self.assertTrue(value["within_declared_snapshot_budgets"])
        self.assertFalse(value["training_authorized"])
        self.assertFalse(value["licences_verified"])

    def test_memory_margin(self):
        value = check(vram_margin_bytes=2000)
        self.assertFalse(value["within_declared_snapshot_budgets"])
        self.assertEqual(value["vram"]["status"], "EXCEEDS_SNAPSHOT")

    def test_missing_gpu(self):
        value = check(gpu_index=9)
        self.assertEqual(value["vram"]["status"], "UNKNOWN")
        self.assertFalse(value["within_declared_snapshot_budgets"])

    def test_invalid_budget(self):
        for params in ({"vram_estimate_bytes": True}, {"ram_margin_bytes": -1}, {"gpu_index": None}):
            with self.subTest(params=params), self.assertRaises(ValueError):
                check(**params)

    def test_invalid_corpus(self):
        split, plan = setup()
        with self.assertRaises(ValueError):
            preflight(plan, replace(split, test=()), hardware(), gpu_index=0,
                      ram_estimate_bytes=1, vram_estimate_bytes=1,
                      ram_margin_bytes=0, vram_margin_bytes=0)
