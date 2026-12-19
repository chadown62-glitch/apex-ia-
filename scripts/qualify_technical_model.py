"""Opt-in local fixed technical smoke test via the existing APEX provider."""
from __future__ import annotations

import argparse
import json
from dataclasses import replace
from time import perf_counter

from apex.technical_acceptance import TechnicalCompletion, evaluate_technical_model


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--model", required=True, help="exact installed model identifier")
    parser.add_argument("--backend", choices=("ollama", "lmstudio"), default="ollama")
    parser.add_argument("--port", type=int, default=1234, help="LM Studio loopback port")
    parser.add_argument("--context", type=int, default=2048)
    parser.add_argument("--timeout", type=int, default=120)
    parser.add_argument("--max-tokens", type=int, default=256)
    args = parser.parse_args()
    if (not args.model.strip() or len(args.model) > 160 or not args.model.isprintable()
            or not 512 <= args.context <= 131072 or not 1 <= args.timeout <= 300
            or not 1 <= args.max_tokens <= min(args.context, 8192)
            or not 1 <= args.port <= 65535):
        parser.error("model identity, context, timeout, token budget or port outside test bounds")
    from apex.config.schema import ModelEndpoint
    from apex.inference_metrics import summarize_inference
    from apex.models.model import GenerationRequest, GenerationResult
    from apex.models.provider import get_default_provider

    url = f"http://127.0.0.1:{args.port}/v1" if args.backend == "lmstudio" else "http://127.0.0.1:11434"
    endpoint = ModelEndpoint(pool_id="local", runtime=args.backend, url=url,
                             served_model=args.model, max_context=args.context)
    provider = get_default_provider(endpoint, local_qualification=True)
    observations: list[GenerationResult] = []

    def generate(prompt: str) -> TechnicalCompletion:
        started = perf_counter()
        result = provider.generate(GenerationRequest(
            endpoint=endpoint, prompt=prompt, max_tokens=args.max_tokens,
            temperature=0.0, timeout_s=args.timeout,
        ))
        if result.finish_reason == "stop" and result.model_used == args.model:
            observations.append(replace(result, elapsed_s=perf_counter() - started))
        return TechnicalCompletion(result.model_used, result.text, result.finish_reason)

    report = evaluate_technical_model(args.model, generate)
    report["backend"] = args.backend
    report["settings"] = {"context": args.context, "timeout": args.timeout,
                          "max_tokens": args.max_tokens, "temperature": 0.0}
    report["measurements"] = summarize_inference(tuple(observations))
    print(json.dumps(report, indent=2))
    return 0 if report["all_passed"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
