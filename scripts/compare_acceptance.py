"""Compare two local JSON reports written by qualify_local_model."""
from __future__ import annotations

import argparse
import json
from pathlib import Path

from apex.acceptance_comparison import compare_reports


def _read(path: Path) -> dict:
    with path.open("rb") as stream:
        raw = stream.read(65537)
    if len(raw) > 65536:
        raise ValueError("report exceeds 64 KiB")

    def unique(pairs):
        result = {}
        for key, value in pairs:
            if key in result:
                raise ValueError("duplicate key")
            result[key] = value
        return result

    return json.loads(raw, object_pairs_hook=unique)


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("reference", type=Path)
    parser.add_argument("candidate", type=Path)
    args = parser.parse_args()
    try:
        result = compare_reports(_read(args.reference), _read(args.candidate))
    except (OSError, ValueError, RecursionError):
        print(json.dumps({"error": "invalid or incomparable report"}))
        return 2
    print(json.dumps(result, indent=2, ensure_ascii=False))
    return 0 if result["no_observed_regression"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
