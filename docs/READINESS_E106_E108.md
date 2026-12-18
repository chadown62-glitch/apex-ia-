# E106–E108: quality-engine integration and offline text review

Date: 2026-12-18. Candidate features, not production-qualified.

| Milestone | Outcome | Evidence |
|---|---|---|
| E106 | Import the existing goal/evidence gate into the readiness candidate | 37 original tests rerun |
| E107 | Two-document mechanical comparison using the actual scoped gate | 10 new tests |
| E108 | Read-only CLI with explicit document inputs and fixed plan | 4 new process tests |

## Architecture

The four E095 source/test files are copied byte-for-byte from PR #34 commit
55087996502ea8fee55acff48863f6c8ac0b7329. No merging of the PR into main
is performed. When eventually integrating both branches, deduplicate identical
files and review any independent edits. The existing quality gate binds a frozen
contract, evidence scope, candidate hash, round budget and minimum per-judge
scores; regression is checked per judge, not just by average.

```mermaid
flowchart LR
    A[Reference document] --> C[Fixed structural checks]
    B[Candidate document] --> C
    P[Immutable review plan] --> C
    C --> G[Scoped quality gate]
    G --> R[Retained candidate hash and reasons]
    R --> H[Human review]
```

The concrete text reviewer checks only the presence of exact single lines and
document character bounds. Exact lines are literal text lines, not a Markdown
parser or semantic fact checks. A successful score is not a judgement of truth,
style, safety or specialist quality. This demonstration uses one deterministic
structural checker, not multiple independent model judges. The supplied text
is not executed, changed, or included in the resulting report. If the reference
already meets all specified requirements it enters review and the second document
is not assessed. Otherwise the supplied candidate is checked, and a regression
on any criterion prevents retention even if another criterion improves.

## Try it locally

From the repository root with two explicitly supplied UTF-8 files:

```powershell
python -m scripts.review_text reference.txt candidate.txt --required-line "Overview" --required-line "Evidence" --min-chars 30 --max-chars 10000
```

Exit 0 = a document meets the mechanical criteria and awaits review; inspect
candidate_evaluated and retained_sha256 to determine which. Exit 1 = requirements
not met in the two-document budget; exit 2 = invalid input. No document is
automatically overwritten or released.

## Validation

37 previously developed goal/evidence tests rerun successfully; 14 additional
unit/process tests passed. Combined suite: 236 executed, 235 passed, 1 skipped (real Ollama unavailable). Python compilation passed. Combined local test scope:
readiness modules plus selected historical memory/model/Ollama tests; full
repository CI and real models not run. The existing Ollama timeout fixture can
emit a server-side BrokenPipe diagnostic without failing.

See [engineering status](ENGINEERING_STATUS.md).
