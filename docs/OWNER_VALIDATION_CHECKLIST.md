# Owner validation checklist (target PC)

Sprint #70 S6. Live status: issue #71. Results go to issue #38.

This page lists the **only** steps that need the owner's own machine. Every
other item in the project is tested by agents in disposable cloud
containers and hosted CI. Those tests are not the owner's hardware, so
nothing below is claimed until the owner has run it.

**Ground rules**
- Nothing in this checklist downloads a model, installs a package, or
  changes a WSL, Windows, systemd, kernel, network or firewall setting.
- If a required model or tool is missing, the step is **BLOCKED**. Installing
  it is the owner's own decision.
- Post the JSON receipts **unedited** to #38. A receipt that is never posted
  counts as "not run".
- An exit code of 0 means a well-formed result was produced. It is never a
  release approval. Only the owner validates.

## Before you start

| Need | Where | Check |
|---|---|---|
| WSL2 distribution with `systemd=true` | Windows | `wsl -l -v` shows version 2 |
| APEX checkout on the Linux filesystem (not `/mnt/c`) | WSL2 | `pwd` starts with `/home/` |
| Python 3.12 venv with APEX installed (`pip install -e .`) | WSL2 | `python -c "import apex"` |
| `sudo` rights in the distribution (O3 only) | WSL2 | `sudo -v` |
| For O5/O6: Ollama or LM Studio already running, with the model already installed | the same environment as the command | see each step |

A runtime on Windows is usually **not** reachable from WSL2 at `127.0.0.1`
under the default NAT networking. Run each model recipe in the same
environment as its runtime (see READINESS_E134 and E137).

## O3 — Sandbox qualification on WSL2 (PR #40)

```bash
git fetch origin && git checkout claude/wsl2-sandbox-qualification
python scripts/qualify_sandbox_host.py --environment-only --output wsl2-environment.json
sudo -E env "PATH=$PATH" "$(command -v python)" scripts/qualify_sandbox_host.py --output wsl2-qualification.json
echo "exit code: $?"
```

| Result | Meaning |
|---|---|
| exit 0, `QUALIFIED` | All eight probes passed, and each one confirmed containment: privilege drop, read-only `/`, network cut, memory limit, pids limit, CPU quota, timeout kill, cgroup cleanup |
| exit 1, `NOT_QUALIFIED` | At least one probe failed. The JSON names it. Post it as is; it is a finding, not something to retry until green |
| exit 2 | Refused (for example without root). Nothing is written |

Post both JSON files to #38. About 10 seconds. Procedure details:
`docs/WSL2_SANDBOX_QUALIFICATION.md`.

## O4 — Rootless sandbox probe on WSL2 (PR #56)

```bash
git fetch origin && git checkout claude/rootless-sandbox-design
bash scripts/probe_rootless_sandbox.sh > rootless-probe.txt 2>&1
```

No `sudo`. The output answers whether unprivileged namespaces, the
subuid mapping and delegated cgroups work on the WSL kernel. Post
`rootless-probe.txt` to #38. Any result is useful; there is no "pass" to
reach. Design: `docs/ROOTLESS_SANDBOX_DESIGN.md`.

## O5 — Local model on the target PC (PR #55, recipe E134)

Use the top of the integration chain, which contains E134 and every later
fix. While nothing is merged, that is branch `claude/e148-tokenizer-gate`
(PR #74); #71 always names the current top.

```bash
git fetch origin && git checkout claude/e148-tokenizer-gate
# Ollama: the model must be the full name:tag exactly as `ollama list` prints it
python -m scripts.qualify_target_pc --build "$(git rev-parse HEAD)" --environment PC_LABEL \
  --model qwen3:latest --backend ollama --gpu-index 0 > target-pc.json
echo "exit code: $?"
```

- For LM Studio, use `--backend lmstudio --port 1234` and the exact model id
  listed by its `/v1/models` endpoint.
- Leave out `--gpu-index` on a CPU-only or non-NVIDIA run.
- For a reasoning model, raise the completion budget, for example
  `--max-tokens 2048` (at most the declared `--context` and 8192). The
  budget is recorded in the receipt.

| Result | Meaning |
|---|---|
| exit 0 (`ready_for_manual_review`) | The smoke gate passed, the technical suite ran, and the selected RAM/VRAM readings are present. **You** then review the receipt |
| exit 1 | Smoke failed or was incomplete, a preflight status other than READY, or missing GPU/RAM evidence. The JSON says which; check `runtime_preflight.status` first |
| exit 2 | Invalid arguments |

`MODEL_NOT_LISTED` usually means a short name was used (`qwen3` instead of
`qwen3:latest`). `UNAVAILABLE` usually means the runtime runs in the other
environment (Windows vs WSL2).

**Not proven even by exit 0:** GPU/CUDA support beyond the snapshot,
performance, context fit, or answer quality outside the 20 fixed public
prompts.

## O6 — BGE-M3 local recall (PR #59, recipe E137)

Requires `bge-m3:latest` already installed in a local Ollama. Read its full
digest first. This query is read-only:

```bash
curl -q --noproxy '*' --fail --silent --show-error http://127.0.0.1:11434/api/tags \
  | python3 -c 'import json,sys; print([(m["model"], m["digest"]) for m in json.load(sys.stdin)["models"] if m["model"]=="bge-m3:latest"])'
python -m scripts.qualify_memory_embedding --revision FULL_DIGEST --confirm-local-runtime > bge-m3.json
echo "exit code: $?"
```

The PowerShell equivalent is in READINESS_E137. Exit 0 means a complete
descriptive report on synthetic fixtures; exit 2 means invalid or
unavailable inputs. The report compares the lexical, vector and hybrid
modes. It does **not** tune the similarity threshold (0.5) and makes no
claim about relevance on real memories.

## After each step

Post the receipt to #38. Claude will then:
1. check the receipt against the criteria above;
2. update #71 (the 👤 column stays empty until you write "validated" on #38
   or #71);
3. open a fix PR for any finding, with a reproduction.
