# Local model qualification

Use this guide on the intended PC from the repository root, with the candidate
branch checked out. These commands do not install or train a model.

## 0. Run the readiness regression suite

From the repository root with Python 3.12+, PyYAML and SQLAlchemy installed (without SQLAlchemy, the SQLite tests are skipped):

```powershell
python -m scripts.run_readiness_tests
```

This runs an explicit, tested subset using package-qualified module names. It includes local HTTP fixtures, historical pure-module tests and a service-double mission integration. It is not the full repository suite or real inference.

## 1. Inspect available hardware

```powershell
python -m scripts.hardware_snapshot --nvidia
```

On Windows and Linux this includes host-visible physical RAM. NVIDIA memory is
queried only when explicitly requested and when nvidia-smi is installed. A
missing GPU or unavailable metric is reported as unknown, not as zero.
Container/WSL limits and process peak memory need separate measurements.
The hardware snapshot cannot guarantee that a model or training job will fit.

## 2. Run a fixed synthetic smoke test

For LM Studio, start its local server and select an installed model, then run:

```powershell
python -m scripts.qualify_local_model --backend lmstudio --model EXACT_MODEL_ID --port 1234
```

For Ollama:

```powershell
python -m scripts.qualify_local_model --backend ollama --model EXACT_MODEL_ID
```

Replace the placeholder with the actual reported model ID. Check all four cases:
arithmetic, strict JSON, extraction and abstention. Exit code 0 means these
four fixed synthetic tasks passed; it does not qualify the whole APEX platform.
The report includes provider-call durations and declared token counts where
available. No generated answer text is retained. The v2 qualification protocol requires an explicit normal completion reason (stop); missing or truncated completion is an error even when the answer text matches.

## 3. Compare two configurations

Regenerate both reports using the v2 protocol; earlier v1 reports are not comparable. Run both with the same context and time/token budgets and save the JSON reports
to UTF-8 files (e.g. `reference.json` and `candidate.json`).
Use separate runs, manually loading the intended model before each run.

```powershell
python -m scripts.compare_acceptance reference.json candidate.json
```

Exit codes: 0 = no observed case regression, 1 = regression or unknown case,
2 = invalid/incomparable report. Also check candidate_all_cases_pass: two
equally poor models can have no observed regression. A report is not a
cryptographically authenticated attestation.

## 4. Collect a review receipt

Save the acceptance and hardware JSON reports as UTF-8 files from the same
intended test environment. Then combine them (replace all placeholders):

```powershell
python -m scripts.qualification_receipt acceptance.json hardware.json --build COMMIT_ID --environment PC_LABEL --model EXACT_MODEL_ID --gpu-index 0
```

Omit --gpu-index for a CPU-only smoke-test receipt. The optional GPU index
refers to a single explicitly selected NVIDIA device; memory is never summed
across devices. A ready-for-review receipt binds the JSON data by digest and
checks the declared identity and required measurements. It is not authenticated
and does not prove that the declared reports came from the same machine/build.
It never qualifies a production feature or guarantees model/training fit.

## 5. Check a planned fine-tuning workload

See [offline adapter preflight](READINESS_E120.md) for the local JSON CLI.
This only tests corpus integrity and declared memory budgets; it never trains.

## 6. Before claiming readiness

- Record the actual model ID, runtime version, build and test environment.
- Run a larger independent evaluation, including domain-specific and recall cases.
- Measure real GPU/RAM peaks under the intended context and workload.
- Run the full repository test suite and review its CI results.
- Qualify each feature separately with reviewed evidence.

No real model acceptance or training run is performed by the development fixtures.
