import io
import sys
import unittest
from contextlib import redirect_stderr, redirect_stdout
from importlib.metadata import PackageNotFoundError
from unittest.mock import Mock, patch

from scripts import run_tokenizer_native_tests as runner


class NativeRunnerTests(unittest.TestCase):
    def execute(self, *, version=runner.PINNED_VERSION, ok=True, skipped=(), tests=3):
        result = Mock(testsRun=tests, skipped=list(skipped), expectedFailures=[],
                      unexpectedSuccesses=[])
        result.wasSuccessful.return_value = ok
        with patch.object(runner, "version", return_value=version), \
                patch.object(runner.unittest, "TextTestRunner") as test_runner, \
                redirect_stdout(io.StringIO()), redirect_stderr(io.StringIO()):
            test_runner.return_value.run.return_value = result
            return runner.main()

    def test_native_success(self):
        self.assertEqual(self.execute(), 0)

    def test_native_failure(self):
        self.assertEqual(self.execute(ok=False), 1)

    def test_missing_native_test(self):
        self.assertEqual(self.execute(tests=0), 1)

    def test_skip_not_success(self):
        self.assertEqual(self.execute(skipped=[("native_case", "no dependency")]), 1)

    def test_wrong_version(self):
        self.assertEqual(self.execute(version="0.0.0"), 2)

    def test_missing_dependency(self):
        with patch.object(runner, "version", side_effect=PackageNotFoundError), redirect_stderr(io.StringIO()):
            self.assertEqual(runner.main(), 2)


def _cases():
    """Built on demand so the loader never collects them as module tests."""
    class ExpectedFailureCase(unittest.TestCase):
        @unittest.expectedFailure
        def test_broken_native_behaviour(self):
            self.assertEqual(1, 2)

    class UnexpectedSuccessCase(unittest.TestCase):
        @unittest.expectedFailure
        def test_marked_but_passes(self):
            self.assertEqual(1, 1)

    class CleanCase(unittest.TestCase):
        def test_pass(self):
            self.assertEqual(1, 1)

    return ExpectedFailureCase, UnexpectedSuccessCase, CleanCase


def _run(case):
    suite = unittest.defaultTestLoader.loadTestsFromTestCase(case)
    return unittest.TextTestRunner(stream=io.StringIO(), verbosity=0).run(suite)


class RealResultAcceptanceTests(unittest.TestCase):
    """E148: decisions on real TestResult objects, not mocks."""

    def test_expected_failure_was_a_false_green(self):
        result = _run(_cases()[0])
        # The previous gate condition accepted this result.
        self.assertTrue(result.wasSuccessful())
        self.assertFalse(result.wasSuccessful() is False or bool(result.skipped)
                         or result.testsRun == 0)
        self.assertFalse(runner.accepted(result))

    def test_unexpected_success_rejected(self):
        self.assertFalse(runner.accepted(_run(_cases()[1])))

    def test_clean_pass_accepted(self):
        self.assertTrue(runner.accepted(_run(_cases()[2])))

    def test_expected_failure_fails_main(self):
        suite = unittest.defaultTestLoader.loadTestsFromTestCase(_cases()[0])
        with patch.object(runner, "version", return_value=runner.PINNED_VERSION), \
                patch.object(runner.unittest.defaultTestLoader, "loadTestsFromName",
                             return_value=suite), \
                redirect_stdout(io.StringIO()), redirect_stderr(io.StringIO()):
            self.assertEqual(runner.main(), 1)


class PinConsistencyTests(unittest.TestCase):
    def test_pyproject_pin_matches_supported_version(self):
        from pathlib import Path
        text = (Path(__file__).resolve().parents[1] / "pyproject.toml").read_text(encoding="utf-8")
        self.assertIn(f'tokenizer = ["tokenizers=={runner.PINNED_VERSION}"]', text)
        profile = sys.modules["apex.tokenizer_profile"]
        self.assertEqual(runner.PINNED_VERSION, profile.SUPPORTED_TOKENIZERS_VERSION)

