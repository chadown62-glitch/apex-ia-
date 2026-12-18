"""Observations of completed ModelProvider calls, not hardware estimates."""
from __future__ import annotations

import math

from apex.models.model import GenerationResult
from apex.obs.status import DataStatus, Measurement


def _tokens(measurement: Measurement) -> int | None:
    if measurement.status is DataStatus.REAL and type(measurement.value) is int and 0 <= measurement.value <= 2**53 - 1:
        return measurement.value
    return None


def summarize_inference(results: tuple[GenerationResult, ...]) -> dict:
    """Summarize only provided results; missing token counts remain unknown.

    Rates include full sequential provider-call latency, not decode-only throughput.
    No token count or CPU/GPU usage is inferred from generated text.
    """
    if not isinstance(results, tuple):
        raise ValueError("immutable observations required")
    if len(results) > 10000:
        raise ValueError("too many observations")
    if any(not isinstance(item, GenerationResult) for item in results):
        raise ValueError("invalid result")
    elapsed = [item.elapsed_s for item in results]
    if any(type(value) not in (int, float) or not 0 <= value <= 86400
           or not math.isfinite(value) for value in elapsed):
        raise ValueError("invalid elapsed observation")
    prompt = [_tokens(item.tokens_prompt) for item in results]
    completion = [_tokens(item.tokens_completion) for item in results]

    def aggregate(values):
        if not values or any(value is None for value in values):
            return Measurement.unknown()
        return Measurement.real(sum(values))

    total_elapsed = Measurement.real(sum(elapsed)) if elapsed else Measurement.unknown()
    prompt_total = aggregate(prompt)
    completion_total = aggregate(completion)
    rate = Measurement.unknown()
    if (completion_total.status is DataStatus.REAL and total_elapsed.status is DataStatus.REAL
            and total_elapsed.value > 0):
        try:
            computed = completion_total.value / total_elapsed.value
        except OverflowError:
            computed = math.inf
        if math.isfinite(computed):
            rate = Measurement.real(computed)
    return {
        "schema": "apex.inference-metrics.v1",
        "completed_calls": len(results),
        "wall_time_s": total_elapsed.to_dict(),
        "prompt_tokens": prompt_total.to_dict(),
        "completion_tokens": completion_total.to_dict(),
        "completion_tokens_per_provider_second": rate.to_dict(),
        "cpu_usage": Measurement.unknown().to_dict(),
        "ram_bytes": Measurement.unknown().to_dict(),
        "vram_bytes": Measurement.unknown().to_dict(),
        "scope": "provider observations only; includes provider overhead, excludes failed calls",
    }
