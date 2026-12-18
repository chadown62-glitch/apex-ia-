import unittest

from apex.model_acceptance import CASES, evaluate_model


def fixture(prompt):
    return "qwen:test", next(case.answer for case in CASES if case.prompt == prompt)


class TestAcceptance(unittest.TestCase):
    def test_all_pass(self):
        r = evaluate_model("qwen:test", fixture)
        self.assertTrue(r["success"])
        self.assertEqual(r["passed"], 4)

    def test_identity_fail_closed(self):
        r = evaluate_model("different", fixture)
        self.assertFalse(r["success"])
        self.assertEqual(r["cases"][0]["status"], "MODEL_MISMATCH")
        self.assertEqual(len(r["cases"]), 1)

    def test_bad_output(self):
        r = evaluate_model("qwen:test", lambda _: ("qwen:test", "incorrect"))
        self.assertFalse(r["success"])
        self.assertEqual(r["passed"], 0)

    def test_structured_type(self):
        def generate(prompt):
            actual, result = fixture(prompt)
            return actual, '{"sum":42.0}' if "JSON" in prompt else result
        r = evaluate_model("qwen:test", generate)
        self.assertEqual(r["passed"], 3)
        self.assertFalse(r["success"])

    def test_duplicate_json_keys(self):
        def generate(prompt):
            actual, result = fixture(prompt)
            return actual, '{"sum":0,"sum":42}' if "JSON" in prompt else result
        self.assertEqual(evaluate_model("qwen:test", generate)["passed"], 3)

    def test_error_no_private_text(self):
        def fail(_):
            raise RuntimeError("PRIVATE")
        r = evaluate_model("qwen:test", fail)
        self.assertEqual(r["cases"][0]["status"], "ERROR")
        self.assertNotIn("PRIVATE", str(r))

    def test_blank_identity(self):
        with self.assertRaises(ValueError):
            evaluate_model(" ", fixture)

    def test_model_output_not_logged(self):
        r = evaluate_model("qwen:test", lambda _: ("qwen:test", "arbitrary untrusted response"))
        self.assertNotIn("arbitrary untrusted response", str(r))


if __name__ == "__main__":
    unittest.main()
