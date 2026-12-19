"""E145 edge-case measurement (E150): lexical selection with and without stop-word filtering.

Run from the repository root: python docs/measurements/e145_stopword_edge_cases.py
Deterministic; no model, network or database.
"""
import sys

sys.path.insert(0, ".")

import apex.memory_context as mc
from apex.memory_context import select_context
from tests.test_memory_context import NOW, record

# (query, target record, distractor records). "can" is not a listed stop word: control case.
CASES = [
    ("NOT gate", "NOT gate inverts its input",
     ["AND gate outputs 1 when both inputs are 1"]),
    ("OR gate truth table", "OR gate truth table: output is 1 if any input is 1",
     ["AND gate truth table: output is 1 only if both inputs are 1"]),
    ("DNS A record", "An A record maps a name to an IPv4 address",
     ["A CNAME record aliases one name to another"]),
    ("CAR in Lisp", "CAR returns the first element of a list in Lisp",
     ["CDR returns the rest of a list in Lisp"]),
    ("NOT", "NOT inverts a boolean value",
     ["Buffers keep a boolean value unchanged"]),
    ("CAN bus termination", "CAN bus needs 120 ohm termination at both ends",
     ["SPI bus needs no termination resistor"]),
]


def run(filtering):
    saved = mc.STOPWORDS
    if not filtering:
        mc.STOPWORDS = frozenset()
    try:
        out = []
        for query, target, distractors in CASES:
            rows = (record(target), *(record(d) for d in distractors))
            res = select_context(rows, (), domain="camera", query=query, now=NOW, max_items=5)
            terms = mc._tokens(query)
            overlap = [len(terms & mc._tokens(text)) for text in (target, *distractors)]
            if not res.items:
                rank = "none"
            elif overlap[0] > max(overlap[1:]):
                rank = "target first"
            elif overlap[0] == max(overlap[1:]):
                rank = "TIE (order decided by record id)"
            else:
                rank = "distractor first"
            out.append((query, res.status, rank, len(res.items), overlap))
        return out
    finally:
        mc.STOPWORDS = saved


for label, flag in (("before E145 (no filtering)", False), ("E145 (stop-word filtering)", True)):
    print("##", label)
    for query, status, rank, n, overlap in run(flag):
        print(f"{query!r:24} {status:10} returned={n} overlap(target,distractor)={overlap} -> {rank}")
