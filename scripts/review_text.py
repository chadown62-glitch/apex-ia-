"""Review two explicitly supplied UTF-8 documents using exact structural checks."""
from __future__ import annotations

import argparse
import json
from pathlib import Path

from apex.text_review import TextReviewPlan, compare_documents


def _read(path: Path) -> str:
    with path.open("rb") as stream:
        raw = stream.read(400001)
    if len(raw) > 400000:
        raise ValueError("input exceeds byte bound")
    return raw.decode("utf-8-sig")


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("reference", type=Path)
    parser.add_argument("candidate", type=Path)
    parser.add_argument("--required-line", action="append", required=True)
    parser.add_argument("--min-chars", type=int, default=1)
    parser.add_argument("--max-chars", type=int, default=100000)
    args = parser.parse_args()
    try:
        plan = TextReviewPlan(tuple(args.required_line), args.min_chars, args.max_chars)
        result = compare_documents(plan, _read(args.reference), _read(args.candidate))
    except (OSError, ValueError):
        print(json.dumps({"error": "invalid document or review plan"}))
        return 2
    print(json.dumps(result, indent=2))
    return 0 if result["decision"] == "review" else 1


if __name__ == "__main__":
    raise SystemExit(main())
