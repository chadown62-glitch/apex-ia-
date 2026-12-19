"""Explicit, read-only qualification on a selected local model and host.

No generated content is executed. No training, download, deployment or
production qualification is authorized by this descriptive test.
"""
from __future__ import annotations

import json
import os
import urllib.request
from dataclasses import replace
from http.client import HTTPException
from time import perf_counter
from urllib.error import HTTPError

from apex.config.schema import ModelEndpoint
from apex.hardware_snapshot import snapshot
from apex.inference_metrics import summarize_inference
from apex.local_model_probe import _NoRedirect
from apex.model_acceptance import evaluate_model
from apex.models.model import GenerationRequest, GenerationResult
from apex.models.provider import get_default_provider
from apex.qualification_receipt import hardware_available
from apex.qualification_register import Scope
from apex.technical_acceptance import TechnicalCompletion, evaluate_technical_model


_LISTING_LIMIT = 1024 * 1024


def _unique_listing_keys(pairs):
    seen = {}
    for key, value in pairs:
        if key in seen:
            raise ValueError("duplicate listing key")
        seen[key] = value
    return seen


def _reject_listing_constant(_value):
    raise ValueError("invalid listing constant")


def _runtime_preflight(backend: str, port: int, model: str, timeout: int) -> dict:
    """One bounded model-listing request; never export the inventory or error body."""
    url = ("http://127.0.0.1:11434/api/tags" if backend == "ollama"
           else f"http://127.0.0.1:{port}/v1/models")
    headers = {"Accept": "application/json"}
    if backend == "lmstudio":
        token = os.environ.get("APEX_LOCAL_MODEL_TOKEN")
        if token:
            headers["Authorization"] = f"Bearer {token}"
    result = {"runtime_reachable": False, "status": "UNAVAILABLE",
              "selected_model_listed": None, "timeout_s": min(timeout, 2)}
    try:
        opener = urllib.request.build_opener(urllib.request.ProxyHandler({}), _NoRedirect())
        req = urllib.request.Request(url, headers=headers, method="GET")
        with opener.open(req, timeout=result["timeout_s"]) as response:
            result["runtime_reachable"] = True
            result["status"] = "LISTING_INVALID"
            raw = response.read(_LISTING_LIMIT + 1)
        if len(raw) > _LISTING_LIMIT:
            return result
        decoded = json.loads(raw, object_pairs_hook=_unique_listing_keys,
                             parse_constant=_reject_listing_constant)
        rows = decoded.get("models" if backend == "ollama" else "data") if isinstance(decoded, dict) else None
        if not isinstance(rows, list) or any(not isinstance(row, dict) for row in rows):
            return result
        field = "name" if backend == "ollama" else "id"
        if any(not isinstance(row.get(field), str) or not row[field] for row in rows):
            return result
        matches = [row for row in rows if row[field] == model]
        if len(matches) > 1:
            return result
        result["selected_model_listed"] = bool(matches)
        result["status"] = "READY" if matches else "MODEL_NOT_LISTED"
        if backend == "ollama" and matches:
            row = matches[0]
            if row.get("remote_model") or row.get("remote_host") or (
                "model" in row and row["model"] != model
            ):
                result["status"] = "MODEL_IDENTITY_UNCONFIRMED"
    except HTTPError:
        result["runtime_reachable"] = True
        result["status"] = "LISTING_HTTP_ERROR"
    except (OSError, ValueError, HTTPException, RecursionError, OverflowError):
        pass
    return result


def _validate(scope: Scope, backend: str, port: int, context: int,
              timeout: int, gpu_index: int | None, max_tokens: int) -> None:
    if (not isinstance(scope, Scope)
            or not all(s.isprintable() for s in (scope.build, scope.environment, scope.model))
            or backend not in ("ollama", "lmstudio")
            or type(port) is not int or not 1 <= port <= 65535
            or type(context) is not int or not 512 <= context <= 131072
            or type(timeout) is not int or not 1 <= timeout <= 300
            or type(max_tokens) is not int or not 1 <= max_tokens <= min(context, 8192)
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
                   gpu_index: int | None = None, max_tokens: int = 256) -> dict:
    _validate(scope, backend, port, context, timeout, gpu_index, max_tokens)
    url = f"http://127.0.0.1:{port}/v1" if backend == "lmstudio" else "http://127.0.0.1:11434"
    endpoint = ModelEndpoint(pool_id="local", runtime=backend, url=url,
                             served_model=scope.model, max_context=context)
    settings = {"context": context, "timeout": timeout, "max_tokens": max_tokens, "temperature": 0.0}
    before, before_available = _inventory(gpu_index)
    smoke, technical = None, None
    setup_error = False
    provider = None
    smoke_termination = None
    preflight = _runtime_preflight(backend, port, scope.model, timeout)
    if preflight["status"] == "READY":
        try:
            provider = get_default_provider(endpoint, local_qualification=True)
        except Exception:
            setup_error = True

    if provider is not None:
        observations: list[GenerationResult] = []

        def generate_result(prompt: str) -> GenerationResult:
            started = perf_counter()
            result = provider.generate(GenerationRequest(
                endpoint=endpoint, prompt=prompt, max_tokens=max_tokens,
                temperature=0.0, timeout_s=timeout,
            ))
            if result.finish_reason == "stop" and result.model_used == scope.model:
                observations.append(replace(result, elapsed_s=perf_counter() - started))
            return result

        def generate_smoke(prompt: str) -> tuple[str, str]:
            nonlocal smoke_termination
            result = generate_result(prompt)
            if result.model_used != scope.model:
                return result.model_used, result.text
            if result.finish_reason != "stop":
                smoke_termination = "TOKEN_LIMIT" if result.finish_reason == "length" else "INCOMPLETE"
                raise ValueError("incomplete provider response")
            return result.model_used, result.text

        def generate_technical(prompt: str) -> TechnicalCompletion:
            result = generate_result(prompt)
            return TechnicalCompletion(result.model_used, result.text, result.finish_reason)

        def enrich(report: dict) -> dict:
            report["backend"] = backend
            report["settings"] = dict(settings)
            report["measurements"] = summarize_inference(tuple(observations))
            return report

        smoke = enrich(evaluate_model(scope.model, generate_smoke))
        # Do not continue to more inference if the basic gate cannot pass.
        if smoke["success"]:
            observations.clear()
            technical = enrich(evaluate_technical_model(scope.model, generate_technical))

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
        "runtime_preflight": preflight,
        "runtime_reachable": preflight["runtime_reachable"],
        "runtime_hint": None if preflight["status"] == "READY" else
                        "Check the selected local runtime and exact model listing from the same Windows or WSL environment. See docs/READINESS_E134.md.",
        "provider_setup_error": setup_error,
        "smoke_status": "NOT_RUN" if smoke is None else "PASS" if smoke_pass else "NOT_PASSED",
        "smoke_termination_diagnostic": smoke_termination,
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
