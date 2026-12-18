# E114: Linux and Windows readiness CI

Date: 2026-12-18.

The focused readiness regression workflow now runs for pull requests and
manual dispatch on Ubuntu and Windows using Python 3.12. It uses read-only
repository permissions, no secrets, a bounded job duration, no persistent
checkout credential, and cancels superseded runs of the same ref.
It installs only PyYAML, compiles Python files and executes the maintained
readiness subset.

## Verified CI evidence

Tested commit: `220299402bfdb30413ea30d8390d779ab32eb425`.
[GitHub Actions run 50265523104](https://github.com/chadown62-glitch/apex-ia-/actions/runs/50265523104).

| Job | Tests executed | Passed | Failed/errors | Skipped | Conclusion |
|---|---:|---:|---:|---:|---|
| Ubuntu | 471 | 470 | 0 | 1 | Success |
| Windows | 471 | 470 | 0 | 1 | Success |

Both job conclusions and the runner summary were checked in the actual remote
GitHub Actions logs. The skipped test is real Ollama availability, not a
successful inference. These results validate the selected cross-platform
regression scope (including the host Windows RAM API if available), not
Windows desktop installation, the full database/API suite, real models or
GPU training. No newly fully qualified production feature is asserted.

Subsequent documentation-only commits may trigger an additional run; this
evidence remains tied to the exact code commit above.
