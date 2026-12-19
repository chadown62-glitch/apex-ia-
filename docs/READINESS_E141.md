# E141 — Cosine-gated hybrid relevance

Addresses the reproduced PR #57 Claude peer finding: in the original hybrid
weighted sum, an orthogonal record could be admitted when it shared common
function words with an unrelated query (camera width vs battery voltage).

Both vector-only and hybrid now require cosine similarity greater than or
equal to the explicitly configured minimum before ranking. Lexical overlap
only re-ranks qualifying candidates in hybrid mode; it cannot admit records
below the floor. Eligibility, provenance, all-or-none vector binding, exact
digests, row ordering, read authorization and budgets are unchanged.

The original lexical-only path is intentionally unchanged. This means
the lexical baseline can still return a function-word false hit, and a
relevant lexical-only match can be missed if its vector is below threshold.
The paired evaluator honestly reports that recall tradeoff rather than
preserving an incorrect old expected result. The nested mode receipt is
versioned as `apex.memory-mode-eval.v2`, with
`hybrid_protocol=cosine-gated-rerank-v2`; do not directly compare v1 and v2
as identical ranking rules. Labels and public fixed prompts are unchanged.

## Evidence

- Four additional tests and two existing fixture expectations corrected
  for the intended semantics. English and French common-word overlap,
  negative/orthogonal/low similarity, threshold bounds, genuine lexical
  re-ranking of hits, paired loss/gain and the E137 unrelated public fixture
  are covered using deterministic synthetic vectors.
- Focused local regression: 165 executed, 159 passed, six existing SQLite
  tests skipped locally (SQLAlchemy absent). Includes target qualification,
  model/technical smoke and hardware regressions from E140.
- This fixes candidate admission in the reproduced case; actual BGE-M3
  relevance, threshold tuning, hosted CI and target-device tests remain.
- No new permission, graph traversal, runtime invocation, memory write or
  data transmission. No production qualification or release promotion.
