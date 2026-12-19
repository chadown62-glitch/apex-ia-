# APEX engineering status

**Last updated: 2026-12-19 · Latest candidate: E143 (stacked review branch)**

APEX is a local enhancement platform for open-weight models, not a neural model.
It separates model providers, quality evaluation, semantic memory, data preparation
and training research. The target is interchangeable local Qwen and GPT-OSS models.

## Start here

| Task | Entry point |
|---|---|
| Product direction | [Product vision](PRODUCT_VISION.md) · [50-feature roadmap](ROADMAP_50_PROPOSALS.md) |
| Delivery criteria and target batch | [Delivery plan](DELIVERY_PLAN_50.md) |
| Local-model smoke test | [Model qualification guide](LOCAL_MODEL_QUALIFICATION.md) |
| Engineering evidence | [E143](READINESS_E143.md) · [E142](READINESS_E142.md) · [E141](READINESS_E141.md) · [E140](READINESS_E140.md) · [E139](READINESS_E139.md) · [E138](READINESS_E138.md) · [E137](READINESS_E137.md) · [E136](READINESS_E136.md) · [E135](READINESS_E135.md) · [E134](READINESS_E134.md) · [E133](READINESS_E133.md) · [E132](READINESS_E132.md) · [E131](READINESS_E131.md) · [E130](READINESS_E130.md) · [E129](READINESS_E129.md) · [E128](READINESS_E128.md) · [E127](READINESS_E127.md) · [E126](READINESS_E126.md) · [E125](READINESS_E125.md) · [E124](READINESS_E124.md) · [E123](READINESS_E123.md) · [E122](READINESS_E122.md) · [E121](READINESS_E121.md) · [E120](READINESS_E120.md) · [E119](READINESS_E119.md) · [E117–E118](READINESS_E117_E118.md) · [E116](READINESS_E116.md) · [E115](READINESS_E115.md) · [E114](READINESS_E114.md) · [E111–E113](READINESS_E111_E113.md) · [E109–E110](READINESS_E109_E110.md) · [E106–E108](READINESS_E106_E108.md) · [E105](READINESS_E105.md) · [E102–E104](READINESS_E102_E104.md) |
| Objective/quality engine research | [PR #34](https://github.com/chadown62-glitch/apex-ia-/pull/34) |
| Previous research archives | [PR #33](https://github.com/chadown62-glitch/apex-ia-/pull/33) |

## Delivery state

| Track | Implemented candidate | Evidence | Still required |
|---|---|---|---|
| Model portability | Ollama and local LM Studio text provider | Local HTTP fixtures; historical Ollama tests; existing mission path with service double | Real model, OS and runtime validation |
| Model evaluation | Fixed acceptance cases, 16-case technical JSON suite and strict paired comparison, complete-response protocol v2, paired and repeated comparisons, fixed-case retention audit, competency profiles | Synthetic fixtures and CLI integration tests | Independent, broader held-out benchmarks |
| Semantic memory | Verified-record lexical selection, standalone digest-bound vector/hybrid ranking, paired three-mode labelled recall evaluation, opt-in local BGE-M3 public-fixture recipe and explicit lexical/vector/hybrid selection plus bounded complete embedding input preparation on isolated authorized shared-memory roots | Revision, contradiction, expiry, budget, recall and policy/service fixtures; SQLite tests passed on Linux and Windows | Full shared graph retrieval, PostgreSQL, actual embedding generation and target-runtime wiring |
| Fine-tuning | Grouped split, immutable adapter plan, aggregate corpus and local tokenizer segment profiles, native tokenizer CI gate, corpus integrity, declared-memory preflight CLI and read-only adapter digest and declared metadata compatibility checks | Leakage, digest and CLI tests | Authorized training data, real LoRA/QLoRA runs and retention evaluation |
| Hardware | Provider latency/declared token counts, host-visible RAM and optional NVIDIA inventory, target PC before/after recipe | Linux local CLI and synthetic NVIDIA parser/timeout fixtures; no Windows run | Target-machine inventory, measured VRAM/RAM peaks and loading tests |
| Goal/quality engine | Deterministic quality/evidence contracts integrated into candidate; fixed judge qualification, descriptive panel audit and offline text review CLI | E095, E105 and E106–E108 tests | Independent judge calibration on real models; integrated product/runtime validation |
| Release assurance | Two-build qualification declaration comparison, offline dashboard and CLI, declared evidence register, strict regression comparison and local qualification receipt | Unit and fixture tests; focused Linux and Windows CI passed | Full repository CI, database and target-machine acceptance, review and merge |

**Release status:** 50 proposals approved for development; 25 targeted for the first
delivery. No newly fully qualified production feature is asserted by this status
page. Code, passing unit tests and simulated integration are not equivalent to
production qualification. The active candidate is [PR #36](https://github.com/chadown62-glitch/apex-ia-/pull/36);
PR #34's four source/test files are now also carried into the candidate unchanged; its other documentation and PR remain separate. PR #33 remains separate. Main has not been changed by these lots.

**E143 selected local evidence:** 231 executed, 224 passed, seven skipped (six SQLite, one actual Ollama). Six new qualification-only transport tests; existing generic model provider tests rerun. Hosted and physical target runtime pending.

**E142 hosted evidence:** 783 executed, 779 passed, four skipped on each OS, full 1560 vs 1549 exact base, identical 65 failure/error identities. Run 50462878027.

**E142 selected local evidence:** 192 executed, 186 passed, six SQLite skips. Eleven new tests; recorded reasoning budget, TOKEN_LIMIT and FAIL_FORMAT technical diagnostics with strict PASS, same-protocol paired comparison. Hosted and physical target pending.

**E141 hosted evidence:** 772 executed, 768 passed, four skipped on each OS, full 1549 vs 1545 exact base, identical 65 failure/error identities. Run 50462559551.

**E141 selected local evidence:** 165 executed, 159 passed, six existing SQLite skips. Four new tests and two corrected expectations; hybrid lexical re-ranking cannot admit below-threshold candidates. Legacy lexical mode unchanged; real embedding quality pending.

**E140 hosted evidence:** 768 executed, 764 passed, four skipped on each OS, full 1545 vs 1538 exact base, identical 65 failure/error identities. Run 50462402988.

**E140 selected local evidence:** 56/56 focused tests passed (seven new); local model-listing preflight and distinct diagnostic states. Physical target validation pending.

**E139 hosted evidence:** dbaaba2, 757 passed/four skipped per OS. Full 1,538 vs 1,530 exact base, identical 65 failure/error identities (run 50321834910). Claude independently passed all 47 vector/service/SQLite tests; no blocking finding.

**E139 selected local evidence:** 107 executed, 101 passed, six existing SQLite tests skipped locally. Eight new tests; no model invocation, transmission or writes. Actual target runtime pending.

**E138 hosted evidence:** exact 588a480 readiness 753 executed, 749 passed, four skipped per OS. Full 1,530 vs 1,519 exact base; identical 65 failure/error identities and 81 skips. Run 50320938552. Claude independently ran six SQLite and 15 shared-service tests, all 21 passed; no blocking finding. Tuple return-contract comment addressed in E139.

**E138 selected local evidence:** 99 executed, 93 passed, six SQLite cases skipped (SQLAlchemy absent). Eleven new tests: ten service tests and one SQLite case. No new permission, model call, storage write or widened graph. Exact-head hosted and physical validation pending.

**E137 selected local evidence:** original head 377 executed, 374 passed, three optional native cases skipped locally. 17 new local embedding recipe tests with transport doubles. Hosted original head b507ed7: 737 passed / four skipped per OS; full 1,518 vs 1,501 base, identical 65 failure/error identities (run 50317782910). Claude's PR #59 follow-up clarifies WSL/Windows loopback and adds a static redacted CLI hint, with 76 focused tests passed locally (one additional test). Corrected head 226c538: 738 passed / four skipped per OS, unchanged 65 full failure/error identities (run 50320564584); Claude re-reviewed and confirmed finding resolved. Real BGE-M3 and target PC run pending.

**E136 hosted evidence:** Ubuntu and Windows focused readiness each executed 724, passed 720, skipped four. Full Linux 1,501 candidate vs 1,486 exact base; identical 65 failure/error identities. [Run 50317209038](https://github.com/chadown62-glitch/apex-ia-/actions/runs/50317209038), code commit b79ef07.

**E136 selected local evidence:** 360 executed, 357 passed, three optional native cases skipped locally. 15 new recall comparison tests; synthetic vectors only.

**E135 hosted evidence:** Ubuntu and Windows focused readiness each executed 709, passed 705, skipped four. Full Linux 1,486 candidate vs 1,468 exact base; identical 65 failure/error identities. [Run 50316637348](https://github.com/chadown62-glitch/apex-ia-/actions/runs/50316637348), code commit 4eea08b.

**E135 selected local evidence:** 345 executed, 342 passed, three optional native cases skipped locally; 18 new vector tests and 25 pre-existing lexical/recall tests added to selected scope. No actual embeddings or live DB path.

**E134 hosted evidence:** Ubuntu and Windows focused readiness each executed 691, passed 687, skipped four. Full Linux 1,468 candidate vs 1,452 exact base; identical 65 failure/error identities. [Run 50315920835](https://github.com/chadown62-glitch/apex-ia-/actions/runs/50315920835), code commit 8c09b47.

**E134 selected local evidence:** 302 executed, 299 passed, three optional native cases skipped locally. 16 new target PC recipe tests using doubles; target device not tested.

**E133 hosted evidence:** Ubuntu and Windows focused readiness each executed 675, passed 671, skipped four. Full Linux 1,452 candidate vs 1,436 exact base; identical 65 failure/error identities. [Run 50311858969](https://github.com/chadown62-glitch/apex-ia-/actions/runs/50311858969), code commit fc4450b.

**E133 selected local evidence:** 286 executed, 283 passed, three optional native cases skipped locally. 16 new technical comparison tests. No actual model comparison.

**E132 hosted evidence:** Ubuntu and Windows focused readiness each executed 659, passed 655, skipped four. Full Linux 1,436 candidate vs 1,421 exact base; identical 65 failure/error identities. [Run 50311418560](https://github.com/chadown62-glitch/apex-ia-/actions/runs/50311418560), code commit 59b46ed.

**E132 selected local evidence:** 270 executed, 267 passed, three optional native tokenizer cases skipped locally. 15 new technical benchmark tests. No real model run.

**E131 hosted native evidence:** dedicated [run 50310848829](https://github.com/chadown62-glitch/apex-ia-/actions/runs/50310848829): six runner tests and three native tokenizer fixture tests passed without skips on both Ubuntu and Windows, tokenizers 0.23.3. Normal readiness [run 50310848638](https://github.com/chadown62-glitch/apex-ia-/actions/runs/50310848638): 644 executed, 640 passed, four skipped on each OS; full 1,421 candidate vs exact base 1,413, identical 65 failure/error identities. Code commit 98b5c3b.

**E131 selected local evidence:** 255 executed, 252 passed, three optional native cases skipped. Eight new tests; dedicated native gate rejects absent dependency correctly. Dedicated native workflow verified separately above.

**E130 hosted evidence:** Ubuntu and Windows focused readiness each executed 642, passed 640, skipped two. Full Linux 1,413 candidate vs 1,398 exact base; identical 65 failure/error identities, one additional optional native skip. [Run 50310283865](https://github.com/chadown62-glitch/apex-ia-/actions/runs/50310283865), code commit 09df556.

**E130 selected local evidence:** 247 executed, 246 passed, one optional native tokenizer skipped (backend absent). 15 new tests. No actual model tokenizer or serialized chat template qualification.

**E129 hosted evidence:** Ubuntu and Windows focused readiness each executed 627, passed 626, skipped one. Full Linux 1,398 candidate vs 1,387 exact base; identical 65 failure/error identities. [Run 50309564682](https://github.com/chadown62-glitch/apex-ia-/actions/runs/50309564682), code commit 4d357e3.

**E129 selected local evidence:** 232 tests passed, including 11 new corpus profile tests. No raw corpus export or tokenizer/training claim.

**E128 hosted evidence:** Ubuntu and Windows focused readiness each executed 616, passed 615, skipped one. Full Linux 1,387 candidate vs 1,374 exact base; identical 65 failure/error identities. [Run 50309114983](https://github.com/chadown62-glitch/apex-ia-/actions/runs/50309114983), code commit 3cf3ea7.

**E128 selected local evidence:** 221 tests passed, including 13 new two-build comparison tests. Real-model qualification pending. Declaration transitions are not measured regressions.

**E127 hosted evidence:** Ubuntu and Windows focused readiness each executed 603, passed 602, skipped one. Full Linux 1,374 candidate vs 1,363 exact base; identical 65 failure/error identities. [Run 50308822583](https://github.com/chadown62-glitch/apex-ia-/actions/runs/50308822583), code commit 15a9bc9.

**E127 selected local evidence:** 208 tests passed, including 11 new dashboard tests. Browser visual review pending (Chromium executable unavailable locally). Standalone HTML report, not desktop UI integration.

**E126 hosted evidence:** Ubuntu and Windows focused readiness each executed 592, passed 591, skipped one. Full Linux 1,363 candidate vs 1,346 exact base; identical 65 failure/error identities. [Run 50308353900](https://github.com/chadown62-glitch/apex-ia-/actions/runs/50308353900), code commit 4a1a639.

**E126 selected local evidence:** 197 tests passed, including 17 new scoped report and CLI tests. Target-machine validation pending. Reported review flags are declarations, not authenticated production evidence.

**E125 hosted evidence:** Ubuntu and Windows focused readiness each executed 575, passed 574, skipped one. Full Linux 1,346 candidate vs 1,333 exact base; identical 65 failure/error identities. [Run 50307109071](https://github.com/chadown62-glitch/apex-ia-/actions/runs/50307109071), code commit 2e42c12.

**E125 selected local evidence:** 180 tests passed, including 13 new panel audit tests and 16 original judge tests added to the selected scope relative to E124. Real judge calibration pending.

**E124 hosted evidence:** Ubuntu and Windows focused readiness each executed 562, passed 561, skipped one. Full Linux 1,333 candidate vs 1,325 exact base; identical 65 failure/error identities. [Run 50306573600](https://github.com/chadown62-glitch/apex-ia-/actions/runs/50306573600).

**E124 selected local evidence:** 151 tests passed, eight new retention audit tests versus E123. Actual catastrophic-forgetting evidence pending.

**E123 hosted evidence:** Ubuntu and Windows focused readiness each executed 554, passed 553, skipped one. Full Linux 1,325 candidate vs 1,308 exact base; identical 65 failure/error identities. [Run 50306137639](https://github.com/chadown62-glitch/apex-ia-/actions/runs/50306137639).

**E123 selected local evidence:** 143 tests passed, including 17 new tests compared with E122. Real repeated model measurements pending.

**E122 hosted evidence:** Ubuntu and Windows focused readiness each executed 537, passed 536, skipped one. Full Linux 1,308 candidate vs 1,290 exact base; identical 65 failure/error identities. [Run 50305622249](https://github.com/chadown62-glitch/apex-ia-/actions/runs/50305622249).

**E122 selected local evidence:** 126 tests passed, including 18 new tests relative to E121. Actual runtime compatibility remains pending.

**E121 hosted evidence:** Ubuntu and Windows focused readiness each executed 519, passed 518, skipped one. Full Linux candidate discovery 1,290 vs exact PR base 1,269; identical 65 failure/error identities. [Run 50304926720](https://github.com/chadown62-glitch/apex-ia-/actions/runs/50304926720).

**E121 selected local evidence:** 108 tests passed, including 21 new tests, on the pinned E120 source subset. Complete repository CI and target model acceptance are pending. Claude’s separate draft PR #39 has a verified experimental Linux run at 4c4a3fa: 1,284 executed, 1,206 passed, 78 skipped ([run 50306731787](https://github.com/chadown62-glitch/apex-ia-/actions/runs/50306731787)). Its changes are not merged here; WSL2 acceptance and containment review remain separate.

**Prior test evidence:** E120 local readiness: 498 executed, 492 passed, six skipped (five SQLite without local SQLAlchemy, one real Ollama). No observed failure in that subset. Hosted [E119 CI](https://github.com/chadown62-glitch/apex-ia-/actions/runs/50268422575) at f6a75a95f3ccac9646e31b32e90aca2ecf7faa54 passed both focused jobs: 492 tests executed, 491 passed and one skipped per OS. Full discovery compared 1,263 candidate tests vs 1,025 on the PR base and found exactly the same 65 failure/error identities (31 failures, 34 errors, 78 skipped on both). Full discovery is not green; runner isolation remains a blocker. E120 hosted results require separate verification.

## Chronological engineering log

| Milestone | Outcome | Evidence |
|---|---|---|
| E095 | Goal quality gate and scoped evidence contracts | PR #34 |
| E096 | Fixed model acceptance, local probe, corpus split, paired comparison, adapter/evidence metadata | [E096](READINESS_E096.md) |
| E097 | Conservative memory context selection and judge calibration | [E097](READINESS_E097.md) |
| E098 | LM Studio central text provider integration | [E098](READINESS_E098.md) |
| E099–E100 | Comparable CLI reports and corpus/adapter plan integrity | [E099–E100](READINESS_E099_E100.md) |
| E101 | Measured inference latency and explicit unknown resource counters | [E101](READINESS_E101.md) |
| E102–E104 | Hardware inventory, frozen competency requirements and recall evaluation | [E102–E104](READINESS_E102_E104.md) |
| E105 | Judge qualification with fixed domain thresholds and unknown handling | [E105](READINESS_E105.md) |
| E106–E108 | Goal-gate candidate integration, mechanical text review and CLI | [E106–E108](READINESS_E106_E108.md) |
| E109–E110 | Local-test receipt and corpus/resource preflight | [E109–E110](READINESS_E109_E110.md) |
| E111–E113 | Package discovery fix, explicit regression suite, mission provider wiring and state correction | [E111–E113](READINESS_E111_E113.md) |
| E114 | Cross-platform focused CI, Linux and Windows successful | [E114](READINESS_E114.md) |
| E115 | Official full repository discovery; hosted runner isolation blocker and baseline comparison | [E115](READINESS_E115.md) |
| E116 | Policy-gated, read-only shared context through the existing repository | [E116](READINESS_E116.md) |
| E117–E118 | Strict non-streaming Ollama response integrity and completion-aware model qualification | [E117–E118](READINESS_E117_E118.md) |
| E119 | Linear revision-conflict propagation with equivalence tests | [E119](READINESS_E119.md) |
| E120 | Offline CLI binding a prepared fine-tuning plan, corpus and memory snapshot | [E120](READINESS_E120.md) |
| E121 | Bounded read-only adapter artifact integrity and explicit CLI | [E121](READINESS_E121.md) |
| E122 | Explicit declared adapter/base compatibility with unknown/mismatch handling | [E122](READINESS_E122.md) |
| E123 | Repeated paired fixed-case comparisons with explicit unknown and regression counts | [E123](READINESS_E123.md) |
| E124 | Fixed-case retention transition audit, explicit denominator and unknown handling | [E124](READINESS_E124.md) |
| E125 | Offline judge-panel agreement and shared-error audit on frozen labels | [E125](READINESS_E125.md) |
| E126 | Scoped qualification report CLI across all 50 proposals | [E126](READINESS_E126.md) |
| E127 | Static offline dashboard for scoped proposal evidence | [E127](READINESS_E127.md) |
| E128 | Scoped two-build declaration comparison | [E128](READINESS_E128.md) |
| E129 | Aggregate digest-bound corpus profile | [E129](READINESS_E129.md) |
| E130 | Digest-bound local tokenizer raw segment profile | [E130](READINESS_E130.md) |
| E131 | Dedicated native tokenizer CI and non-skipping acceptance gate | [E131](READINESS_E131.md) |
| E132 | Local 16-case objective technical inference benchmark | [E132](READINESS_E132.md) |
| E133 | Strict paired technical benchmark comparison | [E133](READINESS_E133.md) |
| E134 | One-command local target PC qualification recipe | [E134](READINESS_E134.md) |
| E135 | Shared conservative eligibility with standalone vector/hybrid context ranking | [E135](READINESS_E135.md) |
| E136 | Paired lexical/vector/hybrid recall evaluation | [E136](READINESS_E136.md) |
| E137 | Local BGE-M3 public synthetic embedding recipe | [E137](READINESS_E137.md) |
| E138 | Explicit shared vector/hybrid retrieval through existing isolated-root policy boundary | [E138](READINESS_E138.md) |
| E139 | Complete bounded shared embedding input preparation | [E139](READINESS_E139.md) |
| E140 | Local model listing preflight and topology diagnostics | [E140](READINESS_E140.md) |
| E141 | Cosine-gated hybrid relevance, versioned recall receipt | [E141](READINESS_E141.md) |
| E142 | Recorded completion budget and strict technical stop/format diagnostics | [E142](READINESS_E142.md) |
| E143 | Qualification-only local Ollama transport restriction | [E143](READINESS_E143.md) |

## Quality policy

- Keep acceptance criteria and benchmark sets fixed before evaluation.
- Report missing observations as unknown; never substitute zero or a pass.
- Block promotion on unexplained regressions, missing evidence or unavailable required validation.
- Do not interpret equal failed scores as successful qualification.
- Preserve the previous working build and require review before promotion.
- Maintain permission separation and explicit approval for external or irreversible actions.
- Use evidence scoped to the exact build, model, environment and test suite.

This page is the current English overview. Earlier French research and architecture
records are retained as historical evidence rather than silently rewritten. Update
this status, the matching milestone report and the PR after every tested lot.

Coordination: [issue #38](https://github.com/chadown62-glitch/apex-ia-/issues/38).
E121–E125 are stacked review candidates: PRs #41, #42, #43, #44, #46; 77 new tests, 180 selected local tests passed. No changed-path intersection with Claude’s PRs #39/#40 was observed during the coordination check. No candidate has been merged into main or declared production-qualified.

E126 extends E125 as a separate review candidate; 17 new tests, 197 selected local tests passed.

E127 extends E126 as a separate review candidate; 11 new tests, 208 selected local tests passed.

E128 extends E127 as a separate review candidate; 13 new tests, 221 selected local tests passed.

E129 extends E128 as a separate review candidate; 11 new tests, 232 selected local tests passed.

E130 extends E129 as a separate review candidate; 15 new tests, 247 selected local executed, 246 passed and one skipped.

E131 extends E130 as a separate review candidate; eight new tests, 255 selected local executed, 252 passed and three skipped.

E132 extends E131 as a separate review candidate; 15 new tests, 270 selected local executed, 267 passed and three skipped.

E133 extends E132 as a separate review candidate; 16 new tests, 286 selected local executed, 283 passed and three skipped.

E134 extends E133 as a separate review candidate; 16 new tests, 302 selected local executed, 299 passed and three skipped.

E135 extends E134 as a separate review candidate; 18 new tests, 345 selected local executed, 342 passed and three skipped, including 25 existing memory tests newly included locally.

E136 extends E135 as a separate review candidate; 15 new tests, 360 selected local executed, 357 passed and three skipped.

E137 extends E136 as a separate review candidate; 17 new tests, 377 selected local executed, 374 passed and three skipped.

E138 extends corrected E137 as a separate review candidate: ten new service tests and one SQLite test; 99 focused local executed, 93 passed, six SQLite skips.

E139 extends E138 as a separate review candidate: eight new tests, 107 focused local executed, 101 passed, six SQLite skips.

E140 addresses Claude's PR #55 review; seven new tests, 56 focused tests passed.

E141 addresses Claude's PR #57 finding; four new tests, 165 focused executed, 159 passed, six skipped.

E142 addresses Claude's PR #53 review; eleven new tests, 192 focused executed, 186 passed, six skipped.

E143 restricts the explicit Ollama qualification transport; six new tests, 231 focused executed, 224 passed, seven skipped.

E143 hosted evidence (cf889ef): 789 executed, 785 passed, four skipped on each OS; full 1,566 vs 1,560 exact base, identical 65 failure/error identities and 81 skips, run 50463214832.

E144 is Claude-assigned review-only work: TOKEN_LIMIT is now an observed strict non-pass in matched technical comparisons (v3 comparison receipt, legacy v1 preserved); 21 focused comparator tests passed after two counter-proof failures on the previous code. The exact Ollama model-tag usage and existing LM Studio transport are documented. Hosted review/CI pending. See [E144](READINESS_E144.md). No new feature or merge.

E145 (Claude) makes lexical relevance ignore a fixed French/English function-word list; six new tests, three defect-encoding assertions corrected, full discovery 1572 executed, OK, 81 skipped.

E146 (Claude) makes evidence-reference changes visible in the two-build register diff (schema v2, #49 finding); three new tests, no existing assertion changed.

E147 (Claude) fixes the shared-SQLite-connection race in the scheduler test fixture (root cause of the extra #36 CI error); no assertion changed; failing test loop 600/600 after the fix (old fixture: 4/300 InterfaceError, plus an interpreter crash).

E148 (Claude) closes the native tokenizer gate false-green on expected failures and records/enforces the qualified tokenizers backend version (receipt v2); real backend 0.23.3 passes the gate, 1.0.0 is refused.

E149 (Claude) adds docs/OWNER_VALIDATION_CHECKLIST.md: the four owner-only target-PC steps (O3–O6) with exact commands, expected receipts and pass/fail/blocked criteria; docs only.

E150 (Claude) documents the #50 length/normalization basis and measures the E145 trade-off on technical function words (NOT/OR/CAR/A become ties, a bare "NOT" abstains; control unaffected); docs and a deterministic measurement script only.

E151 (Claude, sprint L #79) adds `GET /api/v1/local-models` and streaming `POST /api/v1/chat` against the local LM Studio server (loopback only, text only, bounded, unknown token counts kept unknown); 43 new tests against a scripted fake server, 12/12 defence counter-proofs, full discovery 1626 OK. Real LM Studio not yet observed (owner check O8). See [E151](READINESS_E151.md).

E152 (Claude, sprint L #79) adds the panel pages Discussion (`/chat`: LM Studio model picker, streamed multi-turn chat with Stop, separate reasoning, measured per-reply metrics, token counts only when reported, context gauge) and Local models (`/models`); 17 new vitest tests, 9/9 counter-proofs, tsc and build pass, browser run against the fake LM Studio. Real LM Studio not yet observed (owner check O8). See [E152](READINESS_E152.md).

E153 (Claude, sprint L #79, issue #78) adds the roadmap traceability matrix (`apex/feature_matrix.py`, `GET /api/v1/features`, generated `docs/FEATURE_MATRIX.md`) and the panel page Fonctionnalités: 1 in_menu, 5 read_only, 25 offline, 19 planned, 0 owner-validated; consistency with the catalog, evidence documents, backend modules and menu routes is tested. See [E153](READINESS_E153.md).
