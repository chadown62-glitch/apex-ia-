# E135 — Authorized-snapshot vector and hybrid memory ranking

## Purpose

Add a standalone vector/hybrid context selector while preserving the existing
lexical selector and its conservative eligibility rules. Both selectors share
revision graph validation, contradiction propagation, verification, freshness,
provenance and character/item budget logic. A domain is not an access-control
boundary; the host must authorize the entire snapshot before this code is used.

The new interface accepts an immutable EmbeddingBatch with caller-declared
embedding model label and revision SHA-256, exact query UTF-8 SHA-256, query
vector and RecordVector entries tied to each eligible record's exact content
SHA-256 and ID. This is a declared binding, not authenticated model identity or
proof that the vector was produced by the designated embedding model. All
eligible records must have exactly one embedding; missing, extra, duplicate or
stale vectors are rejected. No vectors for ineligible records are accepted.

## Ranking

- Vector-only mode: vector_weight=1; positive cosine similarity must meet the
  configured threshold (default 0.5).
- Hybrid mode: 0 < vector_weight < 1 re-ranks only records meeting the
  same cosine threshold as vector-only mode, using cosine and the fraction
  of query terms overlapping the record. This is the E141 correction:
  the original E135 weighted sum could admit a below-threshold record
  solely through function-word overlap.
- Ties are deterministic by record ID. The existing whole-record character
  budget includes evidence/source/ID fields; no content is truncated.
- Vector dimensions 1–2048, at most 2,000,000 total coordinates per batch;
  nonfinite, zero-norm and out-of-bound coordinates are rejected.

The interface does not generate embeddings, read other users' memory, fetch
data, persist vectors, migrate database schema or change MemoryService
permissions. The existing service continues to use the lexical selection path.
Real vector generation and held-out relevance evaluation are still required.

## Evidence

- 18 new fixture tests plus 25 pre-existing lexical/recall tests fetched from
  the exact repository revision and rerun successfully after the refactor.
- 345 selected local tests executed, 342 passed, three optional native cases
  skipped locally. Compared with E134, the selected scope includes the 25
  pre-existing tests in addition to the 18 new ones.
- E134 hosted readiness: 691 executed per OS, 687 passed, four skipped; full
  1,468 candidate vs 1,452 exact base, identical 65 failure/error identities.
  Run 50315920835.
- E135 hosted CI pending. No real embedding model, live database or target
  workload evaluation performed.
