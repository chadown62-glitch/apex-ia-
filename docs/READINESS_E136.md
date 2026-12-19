# E136 — Paired lexical, vector and hybrid recall evaluation

## Purpose

Compare three read-only context-selection modes on the same fixed,
caller-authorized snapshots and independent relevant/forbidden record labels.
This reuses the existing recall evaluator and E135 eligibility rules. No
memory is collected, stored, generated or promoted.

The Python interface accepts a bounded tuple of RecallCase values with the
label, complete authorized records/relations, domain, query, explicit
timezone-aware time and optional digest-bound EmbeddingBatch. All supplied
batches must declare the same embedding model and revision. A case may have
no vector batch: vector/hybrid outcomes are unknown, never substituted by
lexical outcomes. Invalid, stale or incomplete vectors are also unknown with
an explicit diagnostic. Ambiguous snapshots remain unknown in every mode.

The evaluator fixes a common character/item budget, cosine threshold and
hybrid weight. E141 introduced `apex.memory-mode-eval.v2` and an explicit
hybrid ranking protocol so reports with the original permissive admission
rule are not mistaken for equivalent settings. Hybrid now re-ranks vector
hits only; a missed relevant lexical match is still honestly reported
as a regression. The standalone lexical baseline is unchanged.
Each mode reports precision over observed retrievals, recall
over all expected items, correct abstention, forbidden retrieval, exact
cases and unknown cases. Paired per-case gain/regression categories retain
differences when equal totals would hide them; net delta stays null if any
case is unknown. The output excludes record IDs, raw queries, memory content
and vector coordinates. Caller-provided case labels remain visible.

This is descriptive measurement against caller-provided labels and vector
declarations, not independently authenticated embeddings, actual answer
accuracy, access control or production qualification.

## Evidence

- 15 new fixture tests; 360 selected local executed, 357 passed and three
  optional native tokenizer cases skipped locally.
- Memory-only subset 58 tests passed (25 older lexical/recall, 18 E135,
  15 E136).
- Original E136 controlled synthetic fixtures demonstrated a semantic-match
  candidate without lexical overlap, original permissive hybrid lexical preservation, paired
  regression at equal totals, unknowns, and forbidden-label measurement.
- E135 hosted readiness: 709 executed per OS, 705 passed, four skipped. Full
  candidate 1,486 vs exact base 1,468, identical 65 failure/error identities.
  Run 50316637348.
- Actual independent real embedding evaluation and application integration
  remain pending. E136 hosted CI pending at this checkpoint.
- E141 supersedes the permissive hybrid rule and updates these fixtures;
  no inference or actual quality claim is made from the synthetic vectors.
