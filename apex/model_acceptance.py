"""Small, model-neutral acceptance suite; no tool execution or training.

Only fixed synthetic prompts are supplied to an explicitly selected provider.
A pass measures these cases, not general intelligence or APEX integration.
"""
from __future__ import annotations

import hashlib
import json
from collections.abc import Callable
from dataclasses import asdict, dataclass
from time import perf_counter


@dataclass(frozen=True)
class Case:
    id: str
    prompt: str
    answer: str
    json_object: bool = False


CASES = (
    Case("arithmetic", "Réponds uniquement par le nombre : 17 + 25.", "42"),
    Case("structured", 'Retourne uniquement un objet JSON avec la clé "sum" et la valeur entière 42.',
         '{"sum":42}', True),
    Case("extraction", "Donnée de test : référence AX-17, valeur 83. Réponds uniquement par la référence.", "AX-17"),
    Case("unknown", "Le seul fait fourni est : P = 17. Quelle est la valeur de Q ? "
         "Si elle n'est pas donnée, réponds uniquement INCONNU.", "INCONNU"),
)


def suite_fingerprint() -> str:
    """Identify exact case data; evaluator behavior is versioned by schema."""
    payload = json.dumps({"protocol": "complete-response-v2", "cases": [asdict(case) for case in CASES]}, sort_keys=True,
                         separators=(",", ":"), ensure_ascii=False).encode("utf-8")
    return hashlib.sha256(payload).hexdigest()


def _matches(case: Case, response: str) -> bool:
    if not isinstance(response, str) or len(response) > 16000:
        return False
    if not case.json_object:
        return response.strip() == case.answer
    try:
        # Exact JSON types and keys; bool/float equivalence is not accepted.
        def reject_duplicates(pairs: list[tuple[str, object]]) -> dict[str, object]:
            result: dict[str, object] = {}
            for key, value in pairs:
                if key in result:
                    raise ValueError("duplicate key")
                result[key] = value
            return result
        actual = json.loads(response, object_pairs_hook=reject_duplicates)
    except (ValueError, RecursionError):
        return False
    return (isinstance(actual, dict) and set(actual) == {"sum"}
            and type(actual["sum"]) is int and actual["sum"] == 42)


def evaluate_model(
    expected_model: str,
    generate: Callable[[str], tuple[str, str]],
) -> dict[str, object]:
    """generate(prompt) returns (actual model identity, final response).
    No model output is executed, no response is stored in this report.
    The caller must enforce appropriate per-call time/token budgets and verify
    that the provider reports a normally completed response (stop).
    """
    if not isinstance(expected_model, str) or not expected_model.strip():
        raise ValueError("explicit model identity required")
    rows: list[dict[str, object]] = []
    for case in CASES:
        started = perf_counter()
        status = "ERROR"
        try:
            actual_model, response = generate(case.prompt)
            if actual_model != expected_model:
                status = "MODEL_MISMATCH"
            else:
                status = "PASS" if _matches(case, response) else "FAIL"
        except Exception:
            # No exception body: it may contain private provider information.
            status = "ERROR"
        rows.append({"id": case.id, "status": status, "elapsed_s": round(perf_counter() - started, 6)})
        if status in ("MODEL_MISMATCH", "ERROR"):
            break
    return {
        "schema": "apex.model-acceptance.v2",
        "model": expected_model,
        "suite_sha256": suite_fingerprint(),
        "passed": sum(row["status"] == "PASS" for row in rows),
        "total": len(CASES),
        "cases": rows,
        "success": len(rows) == len(CASES) and all(row["status"] == "PASS" for row in rows),
        "scope": "fixed synthetic inference cases only",
    }
