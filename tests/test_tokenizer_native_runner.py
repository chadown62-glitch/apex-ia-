import io
import unittest
from contextlib import redirect_stderr, redirect_stdout
from importlib.metadata import PackageNotFoundError
from unittest.mock import Mock, patch

from scripts import run_tokenizer_native_tests as runner


class NativeRunnerTests(unittest.TestCase):
    def execute(self, *, version=runner.PINNED_VERSION, ok=True, skipped=(), tests=3):
        result = Mock(testsRun=tests, skipped=list(skipped))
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
