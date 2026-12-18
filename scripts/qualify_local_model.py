"""Opt-in local smoke test of Ollama or LM Studio, not a training run."""
from __future__ import annotations

import argparse
import json
import os

from apex.model_acceptance import evaluate_model


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--model", required=True, help="exact installed model identifier")
    parser.add_argument("--backend", choices=("ollama", "lmstudio"), default="ollama")
    parser.add_argument("--port", type=int, default=1234, help="LM Studio loopback port")
    parser.add_argument("--context", type=int, default=2048)
    parser.add_argument("--timeout", type=int, default=120)
    args = parser.parse_args()
    if not 512 <= args.context <= 131072 or not 1 <= args.timeout <= 300:
        parser.error("context or timeout outside test bounds")
    if args.backend == "lmstudio":
        from apex.local_model_probe import LocalChatProbe

        probe = LocalChatProbe(args.model, port=args.port, timeout=args.timeout,
                               api_token=os.environ.get("APEX_LOCAL_MODEL_TOKEN"))
        report = evaluate_model(args.model, probe.generate)
    else:
        from apex.config.schema import ModelEndpoint
        from apex.models.model import GenerationRequest
        from apex.models.ollama import OllamaProvider

        endpoint = ModelEndpoint(pool_id="local", runtime="ollama", url="http://127.0.0.1:11434",
                                 served_model=args.model, max_context=args.context)
        provider = OllamaProvider(endpoint)

        def generate(prompt: str) -> tuple[str, str]:
            result = provider.generate(GenerationRequest(
                endpoint=endpoint, prompt=prompt, max_tokens=256, temperature=0.0, timeout_s=args.timeout,
            ))
            return result.model_used, result.text

        report = evaluate_model(args.model, generate)
    report["backend"] = args.backend
    print(json.dumps(report, ensure_ascii=False, indent=2))
    return 0 if report["success"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
