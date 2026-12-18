# E102–E104: inventory, competency and semantic recall

Date: 2026-12-18. Candidate features, not production-qualified.

| Milestone | Module | Roadmap | New tests |
|---|---|---|---:|
| E102 | apex.hardware_snapshot / scripts.hardware_snapshot | RD-040 | 10 |
| E103 | apex.competency_profile | RD-012, 029 | 8 |
| E104 | apex.memory_recall_eval | RD-021, 029 | 7 |

## E102

Read-only Linux /proc/meminfo and Windows GlobalMemoryStatusEx inventory, logical
CPU count, and optional fixed nvidia-smi query. No arbitrary commands, model loading,
or changes to the host. A missing or malformed measurement is unknown. A budget
comparison is an estimate versus an instantaneous snapshot, not an allocation
guarantee. Windows API and actual GPU remain untested in this environment.

## E103

Immutable case IDs, domain labels and minimum per-case scores with a canonical
plan digest. Per-domain coverage and sample-size minimums are visible. A high
average cannot hide an individual failing case. Missing results cannot qualify a
domain. Input labels and scores remain declared evidence, not authenticated.

## E104

Pure evaluation of authorized context selections against independently supplied
relevant and forbidden record IDs. Reports observed precision, recall against
all expected records, abstention accuracy, unknown cases and forbidden retrievals.
The evaluation does not expose memory text, perform writes, or replace access
control and storage validation. Ambiguous snapshots remain unknown.
The end-to-end fixture uses the existing lexical selection and verified records.

## Validation scope

25 additional unit and integration-fixture tests passed. The combined suite executed 176 tests: 175 passed, one skipped. Python compilation passed. The local combined suite
includes the readiness modules and selected historical memory/model/Ollama tests;
it is not the full repository CI. One real Ollama test is skipped when the runtime
is unavailable. A historical timeout fixture can print a BrokenPipe on the server
side without a failing test. No real Qwen/GPT-OSS, Windows or NVIDIA hardware
validation and no training are claimed.

See [engineering status](ENGINEERING_STATUS.md) and [local qualification guide](LOCAL_MODEL_QUALIFICATION.md).
