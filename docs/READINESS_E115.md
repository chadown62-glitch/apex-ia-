# E115: official full discovery — diagnostic evidence

Date: 2026-12-18.

The Linux full-discovery job installs the declared database, API and developer
extras and invokes the official package-layout command without provisioning
external services. The focused Linux/Windows jobs remain separate.

## Initial candidate result

[Run 50265966555](https://github.com/chadown62-glitch/apex-ia-/actions/runs/50265966555),
commit `42a29cbe814b2ca105f8b1105b01cf87c9a70502`.

| Scope | Executed | Passed | Failures | Errors | Skipped |
|---|---:|---:|---:|---:|---:|
| Full repository discovery, Linux | 1,242 | Not separately reported | 31 | 34 | 78 |
| Focused Linux | 471 | 470 | 0 | 0 | 1 |
| Focused Windows | 471 | 470 | 0 | 0 | 1 |

The failure/error counts include subtest entries, so exact successful test count is not inferred by subtraction. The full job is **not green**. The principal observed blocker is that the
hosted runner lacks the mandatory isolation capabilities required by the
existing sandbox tests and the dependent mission, scheduler, evaluation,
self-model and skill-integration tests. Neither relaxing isolation nor
silently skipping the failures is acceptable. Tests cannot substitute
mock success for actual isolation. The full suite does not provision real
PostgreSQL or local models.

## Baseline comparison

A separate Linux job checks out the exact PR base SHA, installs the same
dependency extras, and runs the same official command. Both candidate
and base jobs retain their actual exit status. Compare the failure/error
test identities rather than assuming equal counts imply no regressions.
The result is pending as of this report; no blanket claim of no
full-suite regression is made before the baseline comparison.
