"""Run an opt-in fixed local model and host recipe for manual review."""
from __future__ import annotations

import argparse
import json

from apex.qualification_register import Scope
from apex.target_qualification import qualify_target


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--build", required=True, help="declared build/commit ID")
    parser.add_argument("--environment", required=True, help="declared test environment label")
    parser.add_argument("--model", required=True, help="exact already installed model identifier")
    parser.add_argument("--backend", choices=("ollama", "lmstudio"), default="ollama")
    parser.add_argument("--port", type=int, default=1234, help="LM Studio loopback port")
    parser.add_argument("--context", type=int, default=2048, help="declared context limit")
    parser.add_argument("--timeout", type=int, default=120, help="per-call timeout, seconds")
    parser.add_argument("--max-tokens", type=int, default=256, help="per-call completion budget, at most context and 8192")
    parser.add_argument("--gpu-index", type=int, help="optional selected NVIDIA index for read-only snapshots")
    args = parser.parse_args()
    try:
        report = qualify_target(Scope(args.build, args.environment, args.model),
                                backend=args.backend, port=args.port, context=args.context,
                                timeout=args.timeout, gpu_index=args.gpu_index, max_tokens=args.max_tokens)
    except (ValueError, TypeError, RecursionError, OverflowError):
        print(json.dumps({"error": "invalid target qualification inputs"}))
        return 2
    print(json.dumps(report, indent=2))
    return 0 if report["ready_for_manual_review"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
