# E116: conservative shared semantic context through persisted memory

Date: 2026-12-18. Candidate, not production-qualified.

The existing `MemoryService.select_shared_context` now reuses the existing
READ_SHARED_MEMORY permission before accessing storage. The database repository
selects only shared semantic roots in the requested domain, without any revision
predecessor, successor or relation. The successor and relation existence
checks are evaluated in the same SQL statement and include non-shared records;
private text and relationship provenance are not selected. This deliberately
excludes shared revision chains and related records rather than risk a stale,
incomplete or unauthorized graph traversal. Full graph support is separate.

The service rejects a truncated snapshot, defensively rejects private or
wrong-domain records even if the repository is incorrect, and delegates
provenance, verification, expiry, lexical relevance and character budgets to
the existing context selector. No write, promotion, new permission or model
call is introduced. Domain is not a user/project ACL. This feature performs
lexical selection, not vector retrieval or neural transfer.

## Validation

Five storage-double tests cover permission denial, bounded reads, invalid
requests, current shared candidates and defensive checks. Five in-memory
SQLite tests cover the actual SQL/storage path, including hidden successors,
incoming/outgoing relations, expired/unverified/private rows and truncation.
SQLAlchemy is unavailable locally; the SQLite tests are explicitly skipped
locally, and the focused CI workflow now installs SQLAlchemy so that the tests
run on both hosted Linux and Windows. CI outcome must be verified before
claiming SQLite success. PostgreSQL and real workload validation remain separate.

See [engineering status](ENGINEERING_STATUS.md).
