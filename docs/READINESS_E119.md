# E119: linear semantic revision conflict propagation

Date: 2026-12-18. Candidate, not production-qualified.

In the existing authorized context snapshot selector, overlapping conflict
paths previously repeated traversal of the same revision chain. Each
revision edge is now followed at most once during propagation, after the
existing cycle, missing predecessor and branch validation. This preserves
the conservative rule that revision does not erase a recorded contradiction.
No storage permission, eligibility, provenance requirement, ranking, or
character budget is changed.

Three new tests cover:

- Overlapping contradictions and record/relation order invariance with an
  unrelated candidate still retrievable.
- A 10,000-node chain at the selector's snapshot bound: at most 10,000
  successor lookups during conflict propagation (operation count, not timing).
- Exact equivalence with the previous propagation algorithm in 100 seeded
  chain-forest fixtures.

Local focused readiness: 492 executed, 486 passed, six skipped (five SQLite
without local SQLAlchemy, one real Ollama), zero failures and errors. The
targeted context/recall/service suite passed 30 tests; Python compilation
passed. [Hosted CI](https://github.com/chadown62-glitch/apex-ia-/actions/runs/50268422575) at f6a75a95f3ccac9646e31b32e90aca2ecf7faa54 passed both focused jobs: 492 executed, 491 passed, one real Ollama skipped per OS. Full discovery compared 1,263 candidate tests with 1,025 on the PR base, with exactly the same 65 failure/error identities on both (31 failures, 34 errors, 78 skipped). Real workload performance remains unverified.

See [engineering status](ENGINEERING_STATUS.md).
