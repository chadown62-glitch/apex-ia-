"""Explicit synthetic BGE-M3 localhost receipt; no user memory is accepted."""
from __future__ import annotations

import argparse
import json

from apex.local_embedding_recipe import qualify_local_embedding


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--revision", required=True, help="exact full local BGE-M3 tag SHA-256")
    parser.add_argument("--confirm-local-runtime", action="store_true",
                        help="confirm the already installed model is running locally, not cloud-forwarded")
    parser.add_argument("--timeout", type=int, default=120)
    args = parser.parse_args()
    try:
        report = qualify_local_embedding(expected_revision_sha256=args.revision,
                                         local_runtime_confirmed=args.confirm_local_runtime,
                                         timeout=args.timeout)
    except (ValueError, TypeError, RecursionError, OverflowError):
        print(json.dumps({
            "error": "local embedding recipe unavailable, invalid or revision mismatch",
            "hint": "Check explicit confirmation, exact digest and local Ollama at "
                    "127.0.0.1:11434 from the same environment as this command "
                    "(Windows or WSL). See docs/READINESS_E137.md.",
        }))
        return 2
    print(json.dumps(report, indent=2))
    return 0  # Descriptive fixture evaluation, not automatic promotion.


if __name__ == "__main__":
    raise SystemExit(main())
