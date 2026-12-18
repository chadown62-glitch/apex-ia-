"""Explicit, read-only qualification on a selected local model and host.

No generated content is executed. No training, download, deployment or
production qualification is authorized by this descriptive test.
"""
from __future__ import annotations

from dataclasses import replace
from time import perf_counter

from apex.config.schema import ModelEndpoint
from apex.hardware_snapshot import snapshot
from apex.inference_metrics import summarize_inference
from apex.model_acceptance import evaluate_model
from apex.models.model import GenerationRequest, GenerationResult
from apex.models.provider import get_default_provider
from apex.qualification_receipt import hardware_available
from apex.qualification_register import Scope
from apex.technical_acceptance import evaluate_technical_model


def _validate(scope: Scope, backend: str, port: int, context: int,
              timeout: int, gpu_index: int | None) -> None:
    if (not isinstance(scope, Scope)
            or not all(s.isprintable() for s in (scope.build, scope.environment, scope.model))
            or backend not in ("ollama", "lmstudio")
            or type(port) is not int or not 1 <= port <= 65535
            or type(context) is not int or not 512 <= context <= 131072
            or type(timeout) is not int or not 1 <= timeout <= 300
            or (gpu_index is not None and (type(gpu_index) is not int or gpu_index < 0))):
        raise ValueError("invalid target qualification settings")


def _inventory(gpu_index: int | None) -> tuple[dict | None, dict]:
    try:
        reading = snapshot(include_nvidia=gpu_index is not None)
        ram, vram = hardware_available(reading, gpu_index)
        return reading, {"ram_available_bytes": ram, "selected_vram_available_bytes": vram}
    except Exception:
        # Keep an inventory failure distinguishable from measured zero.
        return None, {"ram_available_bytes": None, "selected_vram_available_bytes": None}


def qualify_target(scope: Scope, *, backend: str, port: int = 1234,
                   context: int = 2048, timeout: int = 120,
                   gpu_index: int | None = None) -> dict:
    _validate(scope, backend, port, context, timeout, gpu_index)
    url = f"http://127.0.0.1:{port}/v1" if backend == "lmstudio" else "http://127.0.0.1:11434"
    endpoint = ModelEndpoint(pool_id="local", runtime=backend, url=url,
                             served_model=scope.model, max_context=context)
    settings = {"context": context, "timeout": timeout, "max_tokens": 256, "temperature": 0.0}
    before, before_available = _inventory(gpu_index)
    smoke, technical = None, None
    setup_error = False
    try:
        provider = get_default_provider(endpoint)
    except Exception:
        provider = None
        setup_error = True

    if provider is not None:
        observations: list[GenerationResult] = []

        def generate(prompt: str) -> tuple[str, str]:
            started = perf_counter()
            result = provider.generate(GenerationRequest(
                endpoint=endpoint, prompt=prompt, max_tokens=256,
                temperature=0.0, timeout_s=timeout,
            ))
            if result.finish_reason != "stop":
                raise ValueError("incomplete provider response")
            observations.append(replace(result, elapsed_s=perf_counter() - started))
            return result.model_used, result.text

        def enrich(report: dict) -> dict:
            report["backend"] = backend
            report["settings"] = dict(settings)
            report["measurements"] = summarize_inference(tuple(observations))
            return report

        smoke = enrich(evaluate_model(scope.model, generate))
        # Do not continue to more inference if the basic gate cannot pass.
        if smoke["success"]:
            observations.clear()
            technical = enrich(evaluate_technical_model(scope.model, generate))

    after, after_available = _inventory(gpu_index)
    hardware_complete = all(
        values["ram_available_bytes"] is not None
        and (gpu_index is None or values["selected_vram_available_bytes"] is not None)
        for values in (before_available, after_available)
    )
    smoke_pass = smoke is not None and smoke["success"]
    technical_pass = technical is not None and technical["all_passed"]
    return {
        "schema": "apex.target-qualification.v1",
        "scope": {"build": scope.build, "environment": scope.environment, "model": scope.model},
        "backend": backend,
        "settings": settings,
        "provider_setup_error": setup_error,
        "smoke_status": "NOT_RUN" if smoke is None else "PASS" if smoke_pass else "NOT_PASSED",
        "technical_status": "NOT_RUN" if technical is None else "PASS" if technical_pass else "NOT_PASSED",
        "smoke": smoke,
        "technical": technical,
        "hardware": {
            "selected_gpu_index": gpu_index,
            "before": before,
            "after": after,
            "before_available": before_available,
            "after_available": after_available,
            "required_snapshot_fields_present": hardware_complete,
        },
        "ready_for_manual_review": smoke_pass and technical_pass and hardware_complete,
        "production_qualified": False,
        "training_authorized": False,
        "note": "Scope and context are declared settings. Host-visible before/after snapshots are not process peaks or fit evidence. "
                "Fixed public tests are not production acceptance; runtime may load an already installed model.",
    }
