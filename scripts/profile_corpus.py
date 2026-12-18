"""Report aggregate statistics for a manually supplied digest-bound corpus."""
from __future__ import annotations

import argparse
import json
from pathlib import Path

from apex.corpus_profile import profile_corpus
from scripts.adapter_preflight import _read_corpus, _read_plan


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("plan", type=Path)
    parser.add_argument("corpus", type=Path)
    parser.add_argument("--max-characters", required=True, type=int)
    args = parser.parse_args()
    try:
        report = profile_corpus(_read_plan(args.plan), _read_corpus(args.corpus),
                                max_characters=args.max_characters)
    except (OSError, ValueError, TypeError, RecursionError, OverflowError):
        print(json.dumps({"error": "invalid or mismatched corpus profile inputs"}))
        return 2
    print(json.dumps(report, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
