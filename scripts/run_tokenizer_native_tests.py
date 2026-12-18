"""Dedicated native tokenizer gate: absence, wrong version or skips are failures."""
from __future__ import annotations

import sys
import unittest
from importlib.metadata import PackageNotFoundError, version

PINNED_VERSION = "0.23.3"
NATIVE_SUITE = "tests.test_tokenizer_profile.OptionalNativeTokenizerTests"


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
    if not result.wasSuccessful() or result.skipped or result.testsRun == 0:
        print("Native tokenizer acceptance failed or incomplete.", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
