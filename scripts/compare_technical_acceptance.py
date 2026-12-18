"""Compare two local technical benchmark JSON reports without executing a model."""
from __future__ import annotations

import argparse
import json
from pathlib import Path

from apex.technical_comparison import compare_technical_reports
from scripts.compare_acceptance import _read


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("reference", type=Path)
    parser.add_argument("candidate", type=Path)
    args = parser.parse_args()
    try:
        report = compare_technical_reports(_read(args.reference), _read(args.candidate))
    except (OSError, ValueError, TypeError, RecursionError, OverflowError):
        print(json.dumps({"error": "invalid or incomparable technical reports"}))
        return 2
    print(json.dumps(report, indent=2))
    return 0  # Descriptive comparison, not a promotion gate.


if __name__ == "__main__":
    raise SystemExit(main())
