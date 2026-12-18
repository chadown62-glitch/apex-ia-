"""Opt-in local smoke test via the existing OllamaProvider, not a training run."""
from __future__ import annotations

import argparse
import json

from apex.config.schema import ModelEndpoint
from apex.model_acceptance import evaluate_model
from apex.models.model import GenerationRequest
from apex.models.ollama import OllamaProvider


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--model", required=True, help="exact installed Ollama tag")
    parser.add_argument("--context", type=int, default=2048)
    parser.add_argument("--timeout", type=int, default=120)
    args = parser.parse_args()
    if not 512 <= args.context <= 131072 or not 1 <= args.timeout <= 300:
        parser.error("context or timeout outside test bounds")
    endpoint = ModelEndpoint(pool_id="local", runtime="ollama", url="http://127.0.0.1:11434",
                             served_model=args.model, max_context=args.context)
    provider = OllamaProvider(endpoint)

    def generate(prompt: str) -> tuple[str, str]:
        result = provider.generate(GenerationRequest(
            endpoint=endpoint, prompt=prompt, max_tokens=256, temperature=0.0, timeout_s=args.timeout,
        ))
        return result.model_used, result.text

    report = evaluate_model(args.model, generate)
    print(json.dumps(report, ensure_ascii=False, indent=2))
    return 0 if report["success"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
