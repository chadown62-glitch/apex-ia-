# E138 — Explicit shared-memory vector/hybrid selection

## Scope and compatibility

The existing lexical `MemoryService.select_shared_context` remains the default.
A separate `select_shared_vector_context` method accepts a caller-supplied
`EmbeddingBatch` with exact query and content SHA-256 digests, declared model
revision, and complete eligible-record vectors. A vector weight of 1 selects
vector-only ranking; a lower positive weight enables hybrid ranking.
No embedding client, automatic collection, data export, cache, database write,
promotion, or default-mode switch is introduced.

Both entry points now share one read boundary: authorize the existing
`READ_SHARED_MEMORY` action, validate common parameters, query the existing
bounded isolated-root repository method, and fail closed on overflow or
unexpected row containers or invariant violations. The existing SQL query
excludes nonshared rows, wrong domains, nonsemantic kinds, successors, and
incoming/outgoing relationships, including hidden edges; it has not changed.
No new policy permissions or repository paths were added.

The lexical and vector selectors retain the preexisting shared eligibility,
evidence, verification, expiry, content digest and item/character budget rules.
Incomplete, stale, unknown or duplicate embeddings are invalid; there is no
silent lexical fallback. An ambiguous snapshot returns no items. Embedding
model and vector declarations are not authenticated, and context candidates
are not evidence of answer correctness. A domain is not a user/project ACL.

## Evidence and remaining gates

- Ten new mocked service tests: authorization and common validation before
  storage, no writes, vector-only and hybrid selection, bounded snapshot,
  malformed repository output, stale query/content, unknown/ineligible
  embeddings, thresholds, budgets, no fallback and empty snapshot.
- One new SQLite integration case exercises exclusion of own memory, wrong
  domain, hidden successors and hidden relationships with exact eligible
  embeddings. SQLite ORM dependency is absent locally, so this test and five
  existing SQLite tests are skipped locally, not claimed as passed.
- Focused local regression: 99 executed, 93 passed, 6 skipped, including
  two explicit readiness-suite registration assertions. Both existing shared
  context test modules are already part of hosted readiness.
- Hosted candidate CI, actual SQLite run for this change, PostgreSQL,
  target-machine and real model runs remain pending. No broader graph
  retrieval, live production integration, or release approval is asserted.
