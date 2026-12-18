# APEX

**APEX is a local platform for enhancing, specializing and extending the
capabilities of open-weight AI models.** It is not a neural model: APEX is the
software layer around compatible models.

The definition is recorded in [ADR-0014](docs/adr/0014-open-weight-enhancement-platform.md)
and the [product vision](docs/PRODUCT_VISION.md). Product goals are not claims of
completed functionality. The [engineering status](docs/ENGINEERING_STATUS.md)
provides the current evidence and delivery state. Historical phase reports and the
`apex interfaces` command retain their original scope.

## Current development

- [Engineering status and roadmap progress](docs/ENGINEERING_STATUS.md)
- [Local model qualification guide](docs/LOCAL_MODEL_QUALIFICATION.md)
- [50 approved proposals](docs/ROADMAP_50_PROPOSALS.md)
- [Delivery plan and acceptance criteria](docs/DELIVERY_PLAN_50.md)

## Installation (WSL2)

```bash
# 1. Place the repository on the WSL2 ext4 filesystem.
#    NEVER under /mnt/c/: cross-filesystem I/O is significantly slower
#    for repositories containing many small files.
cd ~ && git clone <url> apex && cd apex

# 2. Configure WSL2 (see scripts/wsl/)
#    - .wslconfig -> %UserProfile%\.wslconfig (Windows host)
#    - wsl.conf   -> /etc/wsl.conf (distribution)
#    Then, from Windows: wsl --shutdown

# 3. Secrets and hardware
cp .env.example .env && $EDITOR .env

# 4. Infrastructure
docker compose up -d

# 5. Diagnostics
python -m apex.cli.main doctor
```

## Launch APEX

The launcher coordinates preflight infrastructure, `apex doctor` and
`apex gate` without duplicating their logic. It relays the actual results.

```bash
# From the repository root in WSL2/Linux:
./scripts/apex-launch.sh          # full preflight
./scripts/apex-launch.sh stop     # stop infrastructure started by the launcher only
```

```bat
:: From the repository root in Windows (delegates to WSL):
apex.bat
apex.bat stop
```

`apex.bat` targets the default WSL distribution. Set `APEX_WSL_DISTRO` to
choose another distribution.

Equivalent Make commands (WSL2/Linux): `make launch` / `make launch-stop`.

## Available commands

| Command | Purpose |
|---|---|
| `apex doctor` | Read-only environment diagnostics |
| `apex version` | Version and build information |
| `apex interfaces` | Actual abstraction status: implemented / stub / planned |
| `apex config` | Validated effective configuration |

Commands listed in architecture §52 will appear when their subsystem exists.
`apex --help` describes the system's actual capabilities.

## Architecture principles

- **Core / Genome** — the core code is human-authored; mutable configuration
  is data. Evolution does not modify the Core (ADR-0001).
- **Do not declare what does not exist** — tests verify the abstraction registry;
  it must not become optimistic (ADR-0007).
- **Fully local fallback** — external services are optional and context-bound;
  promotion evaluation is entirely local (ADR-0006).
- **Safety is not a slider** — if available isolation is inadequate for a feature,
  defer that feature (ADR-0005).

## Development

```bash
make test-readiness # targeted readiness regression suite (SQLAlchemy enables SQLite tests)
make test      # full repository suite (install required optional extras)
make lint      # ruff
make types     # mypy
make gate      # phase quality gate
```

## Documentation

- `docs/ENGINEERING_STATUS.md` — current English status, evidence and next gates
- `docs/adr/` — architectural decisions, one per file, never rewritten
- `docs/PHASE_1_REPORT.md` — historical phase report
- Phase 0 documents — general architecture and decision addendum
