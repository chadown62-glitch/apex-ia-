"""Compare two local, manually supplied build qualification registers."""
from __future__ import annotations

import argparse
import json
from pathlib import Path

from apex.qualification_register_diff import compare_registers
from scripts.compare_acceptance import _read


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("before", type=Path)
    parser.add_argument("after", type=Path)
    args = parser.parse_args()
    try:
        report = compare_registers(_read(args.before), _read(args.after))
    except (OSError, ValueError, TypeError, RecursionError, OverflowError):
        print(json.dumps({"error": "invalid or incomparable qualification registers"}))
        return 2
    print(json.dumps(report, indent=2))
    # Status is report-generation success, never an acceptance verdict.
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
