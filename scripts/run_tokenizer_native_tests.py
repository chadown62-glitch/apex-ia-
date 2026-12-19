"""Dedicated native tokenizer gate: absence, wrong version or skips are failures."""
from __future__ import annotations

import sys
import unittest
from importlib.metadata import PackageNotFoundError, version

from apex.tokenizer_profile import SUPPORTED_TOKENIZERS_VERSION

PINNED_VERSION = SUPPORTED_TOKENIZERS_VERSION
NATIVE_SUITE = "tests.test_tokenizer_profile.OptionalNativeTokenizerTests"


def accepted(result: unittest.TestResult) -> bool:
    """Only clean, executed passes qualify the native backend.

    E148: ``wasSuccessful()`` stays True when an ``@expectedFailure`` test
    fails, so an expected failure would have been a false green. Expected
    failures, unexpected successes and skips are all non-success here.
    """
    return (result.wasSuccessful() and result.testsRun > 0 and not result.skipped
            and not result.expectedFailures and not result.unexpectedSuccesses)


def main() -> int:
    try:
        actual = version("tokenizers")
    except PackageNotFoundError:
        print("Native tokenizer dependency not installed.", file=sys.stderr)
        return 2
    if actual != PINNED_VERSION:
        print("Native tokenizer dependency version mismatch.", file=sys.stderr)
        return 2
    print(f"Native tokenizer version: {actual}")
    suite = unittest.defaultTestLoader.loadTestsFromName(NATIVE_SUITE)
    result = unittest.TextTestRunner(verbosity=2).run(suite)
    if not accepted(result):
        print("Native tokenizer acceptance failed or incomplete.", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
