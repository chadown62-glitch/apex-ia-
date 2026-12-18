"""Combine explicitly supplied local JSON reports for manual review."""
import argparse
import json
from pathlib import Path

from apex.qualification_receipt import make_receipt
from apex.qualification_register import Scope
from scripts.compare_acceptance import _read


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("acceptance", type=Path)
    parser.add_argument("hardware", type=Path)
    parser.add_argument("--build", required=True, help="declared build/commit ID")
    parser.add_argument("--environment", required=True, help="declared test environment label")
    parser.add_argument("--model", required=True, help="exact reported model ID")
    parser.add_argument("--gpu-index", type=int)
    args = parser.parse_args()
    try:
        result = make_receipt(Scope(args.build, args.environment, args.model),
                              _read(args.acceptance), _read(args.hardware), gpu_index=args.gpu_index)
    except (OSError, ValueError, RecursionError):
        print(json.dumps({"error": "invalid or mismatched reports"}))
        return 2
    print(json.dumps(result, indent=2))
    return 0 if result["ready_for_manual_review"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
