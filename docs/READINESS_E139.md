# E139 — Explicit bounded shared embedding inputs

The E138 vector/hybrid selection method expects complete query- and content-
bound embeddings. E139 adds a separate read-only preparation method for the
authorized in-process caller, so it can identify the exact eligible record
IDs, SHA-256 digests and complete text before supplying vectors.

`MemoryService.prepare_shared_embedding_inputs` uses the identical
`READ_SHARED_MEMORY` policy and isolated-root query. It passes only the
complete eligible snapshot to the pure preparation helper. Its immutable
result identifies the query digest and record ID, digest and text for each
eligible record, in deterministic ID order. Text is excluded from default
record repr; the caller must still treat the returned shared text as data,
not log or send it elsewhere. The method does not invoke Ollama or another
model, collect own memory, transmit data, persist vectors, or grant access.

The character budget and `used_chars` count query text, query digest, record IDs, record
digests and complete input text (not serialized byte size or pure content length). Item and
repository bounds also apply. A budget violation or ambiguous snapshot yields
no record inputs, never a partial batch. An empty eligible set abstains.
The later E138 selection re-reads current authorized roots and validates the
submitted vectors and digests, so changed eligible content or membership
invalidates stale batches. This is not a transaction held across calls or
attestation of model identity. No defaults or permissions changed.

## Evidence

- Eight new tests: four preparation tests and four service tests covering
  stable complete digests, eligibility, no partial input, authorization,
  read-only behavior, and preparation-to-selection with stale-content refusal.
- Focused local regression 107 executed, 101 passed, six existing SQLite
  tests skipped (SQLAlchemy absent). Exact hosted E139 dbaaba2: 761 executed,
  757 passed, four skipped on each OS, full 1,538 vs 1,530 exact base with
  identical 65 failure/error identities. Run 50321834910. Claude independently
  passed all 47 vector/shared-service/SQLite tests without skips on this head.
  Actual runtime pending; no blocking peer finding.
- E138 exact head 588a480: hosted readiness 753 executed, 749 passed, four
  skipped per OS. Full 1,530 vs 1,519 base; identical 65 failures/errors and
  81 skips. Run 50320938552. E137 review correction at 226c538: Claude
  re-reviewed and confirmed the finding resolved; 738 passed, four skipped
  per OS; identical 65 full failure/error identities. Run 50320564584.
- Claude's E138 peer review independently ran six SQLite tests with
  SQLAlchemy 2.1.10 (six passed, zero skipped) and all 15 shared-service
  tests. No blocking finding. His tuple-contract maintainability comment
  is addressed in E139 by explicitly documenting the wrapper's immutable
  return type at the common guard.
- No production qualification, actual embedding generation, or merge.
