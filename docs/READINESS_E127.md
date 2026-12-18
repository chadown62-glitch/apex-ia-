# E127 — Static offline qualification dashboard

## Purpose

Present the E126 scoped evidence register as a readable, static local report.
The dashboard includes the build, environment and model identifiers, all five
declared states, counts for all 50 proposals and the first 25 target features,
and both detailed proposal tables with evidence references or "No evidence".

## Usage

Use the same validated UTF-8 register JSON as E126:

```sh
python -m scripts.report_qualification register.json --format html > qualification.html
```

Open the file locally in a browser. The output is UTF-8, responsive, and has
print-specific styles. The dashboard renders only the supplied register; it
has no JavaScript, external assets, clickable evidence links, network calls,
model loading, approval controls or release actions. Dynamic values are
escaped as text; a restrictive content security policy is included. Review
flags and references are caller declarations, not authenticated evidence.
The HTML format never indicates production qualification or release authorization.

## Evidence

- 11 new dashboard and CLI tests, covering all 50 IDs, empty input, scope and
  reference escaping, absence of active content, table headers, Unicode,
  determinism, explicit scope and failure/exit behavior.
- 208 selected local tests passed, including E126 and E127, on the pinned
  source subset.
- E126 hosted readiness: Windows and Ubuntu each executed 592 tests,
  passed 591, skipped one. Full Linux candidate discovery 1,363 vs exact base
  1,346, with identical 65 failure/error identities. CI run 50308353900.
- E127 hosted readiness, full comparison and browser visual review pending.
- No actual model, GPU, target PC or production qualification.

The dashboard is a standalone report, not yet integrated into the desktop UI.
