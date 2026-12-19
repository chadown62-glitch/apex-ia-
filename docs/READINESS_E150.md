# E150 — Sprint #70 S4: #50 doc clarifications and E145 edge-case measurements

Documentation and measurement only. No behaviour change.

## 1. #50 (E129) clarifications

READINESS_E129 now states two things:
- Lengths are code points of the **raw** strings, before normalization
  (`"  hello   world  "` counts 17, not 11).
- The normalized answer-reuse count is exact-match only: "Yes" equals "YES",
  "Yes" differs from "yes.", and paraphrases are never matched. It is
  therefore not a leakage measure.

The receipt protocol is unchanged, as ChatGPT's disposition requested: the
metric basis was not silently changed.

## 2. E145 stop-word filtering: measured trade-off

Script: `docs/measurements/e145_stopword_edge_cases.py`. It is
deterministic (two runs, identical output) and runs from the repository
root. Each case has one target record and one distractor. "can" is the
control: it is not in the list.

Output at this head:

```
## before E145 (no filtering)
'NOT gate'               CANDIDATES returned=2 overlap(target,distractor)=[2, 1] -> target first
'OR gate truth table'    CANDIDATES returned=2 overlap(target,distractor)=[4, 3] -> target first
'DNS A record'           CANDIDATES returned=2 overlap(target,distractor)=[2, 2] -> TIE (order decided by record id)
'CAR in Lisp'            CANDIDATES returned=2 overlap(target,distractor)=[3, 2] -> target first
'NOT'                    CANDIDATES returned=1 overlap(target,distractor)=[1, 0] -> target first
'CAN bus termination'    CANDIDATES returned=2 overlap(target,distractor)=[3, 2] -> target first
## E145 (stop-word filtering)
'NOT gate'               CANDIDATES returned=2 overlap(target,distractor)=[1, 1] -> TIE (order decided by record id)
'OR gate truth table'    CANDIDATES returned=2 overlap(target,distractor)=[3, 3] -> TIE (order decided by record id)
'DNS A record'           CANDIDATES returned=2 overlap(target,distractor)=[1, 1] -> TIE (order decided by record id)
'CAR in Lisp'            CANDIDATES returned=2 overlap(target,distractor)=[1, 1] -> TIE (order decided by record id)
'NOT'                    ABSTAIN    returned=0 overlap(target,distractor)=[0, 0] -> none
'CAN bus termination'    CANDIDATES returned=2 overlap(target,distractor)=[3, 2] -> target first
```

**Reading.** E145 removes function-word false positives, which was its
purpose (#63 finding). The cost: when the discriminating term of a technical
query *is* a listed function word (`NOT`, `OR`, `CAR`, `A`), that term no
longer separates the target from a distractor.
- In three cases the target went from clearly first to a tie, broken only by
  record id. The fixture ids are random, so the target was first in one run
  and second in another.
- A query made only of such a term (`NOT`) now abstains, where it previously
  found the target.
- The control (`CAN`) is unaffected.
- `DNS A record` was already a tie before E145.

**Not measured:** how often such queries occur in real APEX memories. Vector
mode is unaffected, because the E141 cosine gate decides admission.

**Candidate mitigation, not implemented:** keep a listed word as a content
term when it is written in capitals in the query, as in `NOT` or `OR`, which
is how operators and acronyms are usually written. This would need its own
CLAIM, tests on both the false-positive fixtures of #66 and these cases, and
a second-agent review.
