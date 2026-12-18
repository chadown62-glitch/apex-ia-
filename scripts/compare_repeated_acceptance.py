"""Describe repeated, fixed-case before/after report pairs without running models."""
from __future__ import annotations

import argparse
import json
from pathlib import Path

from apex.repeated_acceptance import compare_repetitions
from scripts.compare_acceptance import _read


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("pairs", type=Path)
    args = parser.parse_args()
    try:
        result = compare_repetitions(_read(args.pairs))
    except (OSError, ValueError, TypeError, RecursionError, OverflowError):
        print(json.dumps({"error": "invalid or incomparable report pairs"}))
        return 2
    print(json.dumps(result, indent=2))
    return 0 if all((result["all_pairs_no_observed_regression"],
                     result["candidate_all_cases_pass_every_pair"])) else 1


if __name__ == "__main__":
    raise SystemExit(main())
