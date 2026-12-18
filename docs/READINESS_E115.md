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
## Verified comparison

[GitHub Actions run 50266395788](https://github.com/chadown62-glitch/apex-ia-/actions/runs/50266395788)
tested candidate commit `60f5d529fd29a092fc322e19e68b35266d26214f` and PR base
`ca3479a949428cd29837b20b693787b791bd3621` on separate hosted Ubuntu
runners using the same workflow and declared dependency extras.

| Discovery | Tests executed | Failure entries | Error entries | Skipped |
|---|---:|---:|---:|---:|
| PR base | 1,025 | 31 | 34 | 78 |
| Candidate | 1,242 | 31 | 34 | 78 |
| Difference | +217 | 0 | 0 | 0 |

All 65 error/failure identities in the candidate logs match the base logs
exactly, including individual subtest identities. No new or removed
failure/error identity was observed. Eleven affected test modules and all six
tracked sandbox Python files were also confirmed byte-identical to the PR
base. Both focused Windows and Linux jobs succeeded again.

This comparison is positive regression evidence for this hosted environment;
it does not establish zero potential regressions or full production
readiness. Both full jobs remain failed. External infrastructure, mandatory
sandbox qualification, and actual local models remain acceptance requirements.
No runtime safety check was bypassed, no failing test was removed, and this
report does not promote or merge the candidate.
