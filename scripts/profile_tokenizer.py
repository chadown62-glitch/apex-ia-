"""Profile a reviewed local corpus using a pinned local tokenizer JSON artifact."""
from __future__ import annotations

import argparse
import json
from pathlib import Path

from apex.tokenizer_profile import profile_tokenizer
from scripts.adapter_preflight import _read_corpus, _read_plan


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("plan", type=Path)
    parser.add_argument("corpus", type=Path)
    parser.add_argument("tokenizer", type=Path)
    parser.add_argument("--tokenizer-sha256", required=True)
    args = parser.parse_args()
    try:
        report = profile_tokenizer(_read_plan(args.plan), _read_corpus(args.corpus),
                                   tokenizer_path=args.tokenizer,
                                   tokenizer_sha256=args.tokenizer_sha256)
    except (OSError, ValueError, TypeError, RecursionError, OverflowError):
        print(json.dumps({"error": "invalid, changed or unavailable local tokenizer/profile inputs"}))
        return 2
    print(json.dumps(report, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
