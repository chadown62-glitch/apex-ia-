# E111–E113: regression coverage and existing mission integration

Date: 2026-12-18. Candidate features, not production-qualified.

## E111 — package discovery correction

Three readiness test modules originally imported other test modules as top-level
modules. This works under one discovery layout, but not the repository's official
`unittest discover -s tests -t .` package layout. Use package-qualified imports.
The prior 249-test scope was rerun successfully under package discovery before
adding historical tests. No baseline file was intentionally replaced.

The tracked Python source was expanded in the test workspace from the exact
candidate Git tree. Git blob hashes were checked for 219 materialized tracked
Python files: all matched except the three intentional test-import edits at that
point. This is a source-integrity check, not a full checkout of other assets.

## E112 — explicit regression suite

```powershell
python -m scripts.run_readiness_tests
```

Also available via `make test-readiness`. The maintained list includes the
readiness modules, historical model and memory tests, and 214 additional
historical tests covering calibration, cost/gain, curriculum, statistics,
hypothesis, weakness, configuration, policy, observations, and domain models.
These existing historical tests are not newly developed capabilities.
The three runner tests enforce unique resolvable module names and core coverage.

The suite is intentionally a subset: database, full API, Windows GUI and
deployment validation require separate environments. The normal PyYAML dependency
is required; the database extras are not needed for this subset.

## E113 — existing mission provider path

Actual `generate_mission_response` is exercised with a loopback LM Studio HTTP
fixture, the existing provider factory, policy engine, domain state machine and a
service double (no database). A provider-construction ValueError now closes an
already running mission as FAILED without persisting raw endpoint details.
A differing model identity cannot enter REVIEW. Valid text still reaches REVIEW,
not COMPLETED; the existing human validation gate remains in place. No arbitrary
actions, tool calls or automatic promotion are introduced.

Five new tests cover the existing path and error handling. This is not a real
model or production database integration test. Full DB/API tests remain required.

## Validation

Latest selected regression suite: 471 tests executed, 470 passed, one real Ollama
test skipped. Python compilation passed. The historical Ollama timeout fixture
may emit a server-side BrokenPipe diagnostic without failing. No full repository
CI or actual target-machine acceptance performed in this workspace.

See [engineering status](ENGINEERING_STATUS.md).
