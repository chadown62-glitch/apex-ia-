# E120: offline fine-tuning preflight CLI

Date: 2026-12-18. Candidate, not production-qualified.

The CLI binds a previously prepared immutable LoRA/QLoRA plan to the exact
ordered train, validation and test partitions, then compares explicitly
declared RAM and selected-GPU VRAM estimates and margins with the existing
hardware snapshot. This exposes the existing Python preflight through a
local command. It neither trains nor downloads nor activates an adapter;
it does not authorize training or inspect the real model weights or licences.

## Usage

Prepare an authorized corpus, split it with `apex.corpus_quality.split_corpus`,
and construct an `apex.adapter_manifest.AdapterPlan` using the three partition
SHA-256 values from `split.summary()["partitions"]`. Save `dataclasses.asdict(split)`
and `dataclasses.asdict(plan)` as separate UTF-8 JSON files with `json.dumps`.
The plan JSON has exactly the AdapterPlan fields; the corpus has exactly the
train, validation and test arrays containing Example fields. Preserve row
order. Use the existing hardware snapshot CLI to save hardware.json.

Example with illustrative (not measured) byte estimates and margins:

```powershell
python -m scripts.adapter_preflight plan.json corpus.json hardware.json --gpu-index 0 --ram-estimate-bytes 1073741824 --vram-estimate-bytes 1073741824 --ram-margin-bytes 536870912 --vram-margin-bytes 536870912
```

Replace estimates with the intended workload estimates; the example does not
assert that any model fits the user's GPU. Exit 0 means declared budgets fit
the snapshot, 1 means unknown or exceeds snapshot, 2 means invalid input.
The CLI limits corpus JSON to 8 MiB and plan/hardware reports to 64 KiB each,
rejects duplicate JSON keys, malformed partitions and corrupted digests,
and returns no corpus text in success or error output.

## Evidence

Six subprocess tests cover success without training authorization, unknown
or exceeded budget, altered data, duplicate keys, oversized input and
incorrect partition shapes. Targeted CLI/adapter/corpus tests: 19 passed. Full local readiness subset: 498 executed, 492 passed, six skipped (five SQLite tests without local SQLAlchemy, one real Ollama), zero failures or errors. Python compilation passed. Hosted E120 CI remains to be verified.
Real training, licence checks, measured peaks and independent retention
evaluation remain separate.
