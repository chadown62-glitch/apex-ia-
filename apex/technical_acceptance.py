"""Fixed benign technical inference benchmark with objective JSON checks.

The suite is public and synthetic, not a held-out evaluation or general IQ score.
Model outputs are never executed or exported.
"""
from __future__ import annotations

import hashlib
import json
import re
from collections.abc import Callable
from dataclasses import asdict, dataclass
from time import perf_counter


@dataclass(frozen=True)
class Case:
    id: str
    domain: str
    prompt: str
    expected_json: str


CASES = (
    Case("mul", "math", "Return only the JSON integer: 23 multiplied by 17.", "391"),
    Case("percent", "math", "Return only the JSON integer: 12 percent of 250.", "30"),
    Case("mean", "math", "Return only the JSON integer: arithmetic mean of 8, 11, 17.", "12"),
    Case("ratio", "math", "Return only the JSON integer: 3/8 expressed in thousandths.", "375"),
    Case("bool", "logic", "Return only the JSON boolean: (true AND false) OR true.", "true"),
    Case("order", "logic", "Return only the JSON array of 9, 2, 5, 2 sorted ascending.", "[2,2,5,9]"),
    Case("distinct", "logic", "Return only the JSON integer: number of distinct values in [4,2,4,8,2].", "3"),
    Case("condition", "logic", "A mock rule returns A if x is greater than 5, otherwise B. x=5. Return only the JSON string.", '"B"'),
    Case("milliseconds", "engineering_math", "Return only the JSON integer: 3.2 seconds in milliseconds.", "3200"),
    Case("sample_count", "engineering_math", "A synthetic stream contains exactly 50 samples per second for 2 seconds. Return only its JSON integer sample count.", "100"),
    Case("payload", "engineering_math", "A test fixture emits 8 payload bytes per sample and exactly 100 samples per second. Ignore all overhead. Return only the JSON integer payload bytes per second.", "800"),
    Case("frequency", "engineering_math", "An ideal periodic signal has a period of 10 milliseconds. Return only the JSON integer frequency in hertz.", "100"),
    Case("extract", "structured_data", 'From "id=AX-17; count=83", return only a JSON object with keys "id" (string) and "count" (integer).', '{"id":"AX-17","count":83}'),
    Case("unknown", "structured_data", 'Known fact: R=7. S is not provided. Return only a JSON object with key S; use JSON null for an unknown value.', '{"S":null}'),
    Case("nested", "structured_data", 'Return only a JSON object with key "items" containing the array of integers 3, 1, 4, and key "valid" set to true.', '{"items":[3,1,4],"valid":true}'),
    Case("french", "structured_data", 'Donnée: code Z9, quantité 6. Réponds uniquement en JSON avec les clés "code" (chaîne) et "quantite" (entier).', '{"code":"Z9","quantite":6}'),
)


def suite_fingerprint() -> str:
    payload = {"protocol": "technical-json-v1", "cases": [asdict(case) for case in CASES]}
    return hashlib.sha256(json.dumps(payload, sort_keys=True, separators=(",", ":")).encode()).hexdigest()


def _unique(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            raise ValueError("duplicate key")
        result[key] = value
    return result


def _invalid_constant(_):
    raise ValueError("nonfinite JSON value")


def _canonical(value: str) -> str:
    if not isinstance(value, str) or len(value) > 16000:
        raise ValueError("invalid response")
    return json.dumps(json.loads(value, object_pairs_hook=_unique, parse_constant=_invalid_constant),
                      sort_keys=True, separators=(",", ":"), allow_nan=False)


def _matches(case: Case, response: str) -> bool:
    try:
        # Canonical serialization preserves integer/boolean/float distinctions.
        return _canonical(response) == _canonical(case.expected_json)
    except (ValueError, TypeError, RecursionError, OverflowError):
        return False


@dataclass(frozen=True)
class TechnicalCompletion:
    model: str
    text: str
    finish_reason: str | None


_STATUSES = ("PASS", "FAIL", "FAIL_FORMAT", "TOKEN_LIMIT", "INCOMPLETE",
             "ERROR", "MODEL_MISMATCH", "NOT_RUN")
_INTERRUPTS = frozenset({"ERROR", "MODEL_MISMATCH", "INCOMPLETE"})


def _format_matches(case: Case, response: str) -> bool:
    """Diagnostic only: one exact fence or one leading think wrapper, not arbitrary extraction."""
    if not isinstance(response, str) or len(response) > 16000:
        return False
    stripped = response.strip()
    fence = re.fullmatch(r"```(?:json)?[ \t]*\r?\n(.*?)\r?\n```", stripped, re.DOTALL)
    if fence is not None:
        return _matches(case, fence.group(1))
    if stripped.startswith("<think>") and stripped.count("<think>") == stripped.count("</think>") == 1:
        _, _, final = stripped.partition("</think>")
        return _matches(case, final.strip())
    return False


def evaluate_technical_model(expected_model: str,
                             generate: Callable[[str], tuple[str, str] | TechnicalCompletion]) -> dict:
    """Measure strict JSON results; caller-provided legacy pairs declare a stopped response."""
    if (not isinstance(expected_model, str) or not expected_model.strip()
            or len(expected_model) > 160 or not expected_model.isprintable()):
        raise ValueError("explicit printable model identity required")
    rows = []
    interrupted = False
    for case in CASES:
        if interrupted:
            status, elapsed = "NOT_RUN", None
        else:
            started = perf_counter()
            try:
                completion = generate(case.prompt)
                if isinstance(completion, TechnicalCompletion):
                    actual, response, finish = completion.model, completion.text, completion.finish_reason
                else:
                    actual, response = completion
                    finish = "stop"
                if actual != expected_model:
                    status = "MODEL_MISMATCH"
                elif finish == "length":
                    status = "TOKEN_LIMIT"
                elif finish != "stop":
                    status = "INCOMPLETE"
                else:
                    status = ("PASS" if _matches(case, response) else
                              "FAIL_FORMAT" if _format_matches(case, response) else "FAIL")
            except Exception:
                status = "ERROR"
            elapsed = round(perf_counter() - started, 6)
            interrupted = status in _INTERRUPTS
        rows.append({"id": case.id, "domain": case.domain, "status": status, "elapsed_s": elapsed})
    domains = {}
    for case in CASES:
        if case.domain not in domains:
            subset = [row for row in rows if row["domain"] == case.domain]
            domains[case.domain] = {
                "total": len(subset),
                **{status.lower(): sum(row["status"] == status for row in subset)
                   for status in _STATUSES},
            }
    passed = sum(row["status"] == "PASS" for row in rows)
    return {
        "schema": "apex.technical-acceptance.v2",
        "model": expected_model,
        "suite_sha256": suite_fingerprint(),
        "total": len(CASES),
        "passed": passed,
        "all_passed": passed == len(CASES),
        "domains": domains,
        "cases": rows,
        "production_qualified": False,
        "scope": "public synthetic fixed JSON tasks only; no held-out or production qualification",
    }
