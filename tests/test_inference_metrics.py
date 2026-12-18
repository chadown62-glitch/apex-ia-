import unittest
from dataclasses import replace

from apex.inference_metrics import summarize_inference
from apex.models.model import GenerationResult
from apex.obs.status import Measurement


def result(elapsed=2, prompt=10, completion=4):
    return GenerationResult("private fixture response", "fixture", Measurement.real(prompt),
                            Measurement.real(completion), "stop", elapsed)


class TestMetrics(unittest.TestCase):
    def test_complete(self):
        value = summarize_inference((result(), result(elapsed=4, completion=8)))
        self.assertEqual(value["wall_time_s"], {"value": 6, "status": "real"})
        self.assertEqual(value["completion_tokens_per_provider_second"]["value"], 2)
        self.assertEqual(value["prompt_tokens"]["value"], 20)
        self.assertNotIn("private fixture response", str(value))

    def test_unknown_not_zero(self):
        value = summarize_inference((result(), replace(result(), tokens_completion=Measurement.unknown())))
        self.assertEqual(value["completion_tokens"]["status"], "unknown")
        self.assertEqual(value["completion_tokens_per_provider_second"]["value"], None)
        self.assertEqual(value["prompt_tokens"]["value"], 20)

    def test_simulated_token_count_not_real(self):
        value = summarize_inference((replace(result(), tokens_prompt=Measurement.simulated(10)),))
        self.assertEqual(value["prompt_tokens"]["status"], "unknown")

    def test_empty(self):
        value = summarize_inference(())
        self.assertEqual(value["completed_calls"], 0)
        self.assertEqual(value["wall_time_s"]["status"], "unknown")

    def test_zero_time_no_rate(self):
        value = summarize_inference((result(elapsed=0),))
        self.assertEqual(value["completion_tokens_per_provider_second"]["status"], "unknown")

    def test_invalid_token_counts(self):
        for count in (True, -1, 0.1, "12", None):
            with self.subTest(count=count):
                value = summarize_inference((result(completion=count),))
                self.assertEqual(value["completion_tokens"]["status"], "unknown")

    def test_invalid_elapsed(self):
        for seconds in (True, -1, float("nan"), float("inf"), "12"):
            with self.subTest(seconds=seconds), self.assertRaises(ValueError):
                summarize_inference((result(elapsed=seconds),))

    def test_hardware_unknown(self):
        value = summarize_inference((result(),))
        for key in ("cpu_usage", "ram_bytes", "vram_bytes"):
            self.assertEqual(value[key], {"value": None, "status": "unknown"})


if __name__ == "__main__":
    unittest.main()
