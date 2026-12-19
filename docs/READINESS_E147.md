# E147 — Race in the scheduler test fixture (root cause of the #36 CI error)

## Symptom

The hosted full-discovery job on the #36 head (`8671fdc`) reported one error
that no later head reported:
`tests.test_scheduler_service.TestDependencyEligibility.test_blocked_mission_is_never_deleted_or_silently_lost`,
with `sqlite3.InterfaceError: bad parameter or other API misuse`, raised in
`SchedulerService._record_scheduler_event` during `tick()`.

## Root cause

`sqlite_session_factory()` in `tests/test_scheduler_service.py` shared one
SQLite `:memory:` connection between all threads
(`StaticPool` + `check_same_thread=False`). `SchedulerService.tick()`
dispatches missions to `ThreadPoolExecutor` workers that use the database,
while the test thread keeps calling `tick()` on the same connection. A
single sqlite3 connection used concurrently by two threads is undefined
behaviour: sometimes `InterfaceError`, and sometimes a crash of the
interpreter.

The defect is in the test fixture and is also present on `main`. Production
is not affected: `apex/db/engine.py` builds a regular pooled engine on
PostgreSQL.

## Fix

The fixture now creates a temporary *file* SQLite database with
SQLAlchemy's default pool, so each thread gets its own connection. SQLite
file locking plus a 30 s busy timeout serialise writes, and every thread
still sees the same rows. The engine is disposed and the directory removed
after each test. **No assertion was changed.**

## Evidence

| Fixture | Loop of the failing test |
|---|---|
| Old fixture on the #36 tree | 4 `InterfaceError` in 300 runs |
| Old fixture on this tree (counter-proof) | interpreter **segmentation fault** during a 300-run loop |
| New fixture | **600 / 600 pass** |

- The whole `tests.test_scheduler_service` file was run 25 times with the
  new fixture: 0 failing runs.
- Full discovery and lint results: see the PR.

## Follow-up (not in this change)

Seventeen other test files define their own `sqlite_session_factory`. Some
use the same `StaticPool` + `check_same_thread=False` pattern with threaded
services, for example `test_scheduler_recovery`, `test_missions_execution`
and `test_scheduler_heartbeat`. They are not reproduced as failing yet. They
should be audited with the same loop method before being changed.
