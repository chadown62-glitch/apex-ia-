# E145 — Stop-word-aware lexical relevance

Follows up the pre-existing issue Claude raised during the PR #63 (E141)
re-review. The lexical selector `select_context` counted *any* shared word
as relevance, so a record that shared only a function word with the query
(`du`, `est`, `the`, `is`) was returned as a context candidate. For
example, `quelle est la résolution du capteur` matched `du pain`. This was
also the E136 lexical baseline, so the vector/hybrid "gains" were partly
measured against a handicapped baseline. The same path feeds
`MemoryService` context selection.

## Change

- `apex/memory_context.py`: relevance terms are the casefolded NFC word
  tokens minus a fixed, reviewed set of 149 French and English function
  words (`STOPWORDS`). Single letters cover elisions split by the tokenizer
  (`l'image` → `l`, `image`), so `image` still matches. A query made only of
  function words selects nothing (ABSTAIN).
- Ranking counts shared content words only, so a record that repeats many
  function words cannot outrank one that shares a real term.
- Hybrid re-ranking in `apex/memory_vector_context.py` uses the same term
  function. Its admission rule (the cosine gate from E141) is unchanged.
- Eligibility, revision/contradiction handling, provenance, budgets and
  output shape are unchanged.
- The mode-eval receipt is now `apex.memory-mode-eval.v3` and carries
  `settings.lexical_protocol = "stopword-filtered-v1"`. Do not compare v2 and
  v3 receipts as if they used the same lexical rule.

## Test changes (stated explicitly)

Three existing assertions encoded the defect itself, namely that lexical
selection *does* return a record sharing only function words. They now
assert the corrected behaviour. No other check in them was removed or
loosened:

- `tests/test_memory_vector_context.py` —
  `test_function_word_overlap_cannot_admit_below_threshold_record`: the
  lexical status changes from CANDIDATES to ABSTAIN. Every vector/hybrid
  ABSTAIN subtest is untouched.
- `tests/test_memory_mode_eval.py` — the renamed
  `test_unrelated_function_word_overlap_abstains_in_all_modes` asserts zero
  forbidden retrievals in all three modes (previously lexical = 1). The
  hybrid pairing becomes `unchanged_pass`.
- `tests/test_local_embedding_recipe.py` — the E137 `unrelated-query` public
  fixture: lexical changes from FAIL to PASS. Vector and hybrid stay PASS.

Six new tests (`TestLexicalStopwords` in `tests/test_memory_context.py`)
cover:
- French, English and elision function-word-only overlap;
- a genuine content match that is still selected;
- an elided content word that still matches;
- ranking by content words only;
- a stop-word-only query;
- list normalisation and protocol identity.

Counter-proof: against the previous `_tokens`, 7 of these subtests fail.

## Evidence

- Full unittest discovery on this branch, run as root in a disposable cloud
  container: 1572 tests, OK, 81 skipped.
- `ruff` on the touched files: no new findings compared with the base
  (the existing findings are unchanged).

## Limits

- The list is deliberately small and closed. It is not a language model, a
  stemmer or a synonym engine, and other languages are not filtered.
- A domain term that coincides with a listed word (for example "Or" as a
  proper noun) is no longer a lexical match. Vector mode can still find it.
- Lexical recall on real memories, BGE-M3 thresholds and target-PC
  behaviour remain unmeasured. No production qualification is claimed.
