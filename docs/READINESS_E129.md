# E129 — Digest-bound local corpus profile

## Purpose

Add a descriptive report for the fine-tuning preparation path. Reuse the
existing adapter plan and corpus-integrity checks before calculating aggregate
partition statistics. This helps identify length outliers, limited source or
licence diversity, and normalized exact answer reuse across partitions.

## Usage (from repository root)

```sh
python -m scripts.profile_corpus plan.json corpus.json --max-characters 4096
```

Use the same plan and three-partition corpus JSON as the adapter preflight CLI.
The existing reader bounds the corpus to 8 MiB and 100,000 rows. The caller
must explicitly choose a character threshold from 1 to 64,000. The profile
reports combined prompt and answer character lengths (Python string code
points of the **raw** strings, before any normalization, and not tokens;
for example `"  hello   world  "` counts 17, not 11), minimum/median/maximum, number strictly above threshold,
counts of normalized distinct sources and licences, and distinct normalized
answer values shared between partitions. Unicode normalization, whitespace
normalization and case folding are used for distinct-label/answer counts.

No prompt, answer, group, source or licence label is included in the output.
Corpus integrity checks require nonempty partitions, unique normalized prompts,
no declared group crossing and exact plan-bound partition digests. Normalized
answer reuse may be legitimate; it is a review signal only, not a semantic
leakage verdict. The normalization is exact-match only: "Yes" and "YES" count
as the same value, while "Yes" and "yes." do not, and paraphrases are never
matched. `normalized_answer_values_shared_between_partitions` is therefore
not a leakage measure (E150 clarification of the #50 review). Source and licence labels are not legally verified; real
tokenizer lengths and held-out semantic quality need independent evaluation.

Exit 0 means the profile was generated. Exit 2 means invalid or mismatched
inputs. The profile never authorizes or launches training.

## Evidence

- 11 new unit and CLI tests, 232 selected local tests passed.
- E128 hosted focused readiness: Windows and Ubuntu each executed 616,
  passed 615, skipped one. Full Linux 1,387 vs exact base 1,374, identical
  65 failure/error identities. CI run 50309114983.
- E127 hosted focused readiness: Windows and Ubuntu each executed 603,
  passed 602, skipped one. Full Linux 1,374 vs exact base 1,363, identical
  65 failure/error identities. CI run 50308822583.
- E129 hosted readiness and exact-base comparison pending.
- No real model, tokenizer, training or target PC test was run.

No change to the actual desktop UI or training runtime.
