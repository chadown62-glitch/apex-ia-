"""Static, offline presentation of a scoped qualification register.

This is a display of declared observations, not an evidence verifier or release gate.
"""
from __future__ import annotations

from html import escape

from apex.qualification_register_report import _STATES

_LABELS = {
    "reviewed_real_pass": "Declared reviewed pass",
    "real_pass": "Unreviewed real pass",
    "real_fail": "Real failure",
    "simulated": "Simulated",
    "not_run": "Not run",
}

_CSS = """
:root { color-scheme: dark; font: 16px/1.5 system-ui,sans-serif; background: #10101a; color: #eeedf5 }
* { box-sizing: border-box }
body { margin: 0; padding: 32px 20px; }
main { max-width: 1152px; margin: auto }
h1 { font-size: clamp(1.7rem,4vw,2.4rem); margin: 0 0 8px; line-height: 1.15 }
h2 { font-size: 1.15rem; margin: 28px 0 12px }
p { margin: 0 0 14px; color: #c1bfd0 }
.notice { padding: 14px 18px; border: 1px solid #d6a959; background: #292219;
  color: #ffe2aa; border-radius: 12px; margin: 20px 0; overflow-wrap: anywhere }
.scope, .metrics { display: grid; grid-template-columns: repeat(auto-fit,minmax(min(100%,240px),1fr));
  gap: 12px; margin: 16px 0 }
.scope div, .metrics div { min-width: 0; border-radius: 14px; padding: 16px;
  border: 1px solid #37354b; background: #1d1b2c }
dt { color: #c1bfd0; font-size: .9rem }
dd { margin: 5px 0 0; overflow-wrap: anywhere; }
.metric { font-size: 2rem; font-weight: 650; color: #d3ceff; font-variant-numeric: tabular-nums }
.table-wrap { overflow-x: auto; border: 1px solid #37354b; border-radius: 12px }
table { width: 100%; border-collapse: collapse; text-align: left; min-width: 480px }
th, td { padding: 10px 14px; vertical-align: top; border-bottom: 1px solid #37354b; }
thead { background: #27243b; color: #f0eefb }
tbody tr:last-child td, tbody tr:last-child th { border-bottom: none }
tbody th { white-space: nowrap; font-weight: 550 }
.num { text-align: right; font-variant-numeric: tabular-nums }
.ref { overflow-wrap: anywhere; max-width: 26rem; }
.status { font-weight: 600 }
.reviewed_real_pass { color: #8fe4bd }
.real_pass { color: #afc5ff }
.real_fail { color: #ffaaa9 }
.simulated { color: #f2cc89 }
.not_run { color: #bfbac9 }
footer { margin-top: 24px; color: #c1bfd0; font-size: .9rem }
@media print {
  :root { color-scheme: light; background: white; color: #191919 }
  body { padding: 0 } .scope div,.metrics div,thead,.notice { background: white; color: #191919 }
  p, dt, footer,.metric,.status { color: #191919 } .table-wrap { overflow: visible }
  table { min-width: 0 } tr { break-inside: avoid }
}
"""


def _text(value: object) -> str:
    return escape(str(value), quote=True)


def _status(value: str) -> str:
    # Only a statically recognized state is inserted into a class attribute.
    return f'<span class="status {value}">{_LABELS[value]}</span>'


def _observations(report: dict, first_batch: bool) -> str:
    rows = []
    for row in report["observations"]:
        if row["first_batch"] != first_batch:
            continue
        reference = _text(row["evidence_ref"]) if row["evidence_ref"] is not None else "No evidence"
        rows.append(
            f'<tr><th scope="row">{_text(row["proposal"])}</th>'
            f'<td>{_status(row["declared_status"])}</td>'
            f'<td class="ref">{reference}</td></tr>'
        )
    return (
        '<div class="table-wrap"><table><thead><tr>'
        '<th scope="col">Proposal</th><th scope="col">Declared status</th>'
        '<th scope="col">Evidence reference</th></tr></thead><tbody>'
        + "".join(rows) + '</tbody></table></div>'
    )


def render_html(report: dict) -> str:
    """Render a report produced by load_report; no scripts, links or remote assets."""
    scope = report["scope"]
    scope_html = "".join(
        f'<div><dt>{label}</dt><dd>{_text(scope[key])}</dd></div>'
        for key, label in (("build", "Build"), ("environment", "Environment"), ("model", "Model"))
    )
    counts = "".join(
        f'<tr><th scope="row">{_status(state)}</th>'
        f'<td class="num">{_text(report["counts_all"][state])}</td>'
        f'<td class="num">{_text(report["counts_first_batch"][state])}</td></tr>'
        for state in _STATES
    )
    total = _text(report["target_total"])
    first = _text(report["first_batch_target"])
    total_pass = _text(report["declared_reviewed_real_pass_total"])
    first_pass = _text(report["declared_reviewed_real_pass_first_batch"])
    remaining = _text(len(report["first_batch_remaining"]))
    return f"""<!doctype html>
<html lang="en"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<meta http-equiv="Content-Security-Policy" content="default-src 'none'; style-src 'unsafe-inline'; base-uri 'none'; form-action 'none'">
<title>APEX | Qualification register</title><style>{_CSS}</style></head>
<body><main>
<h1>APEX Qualification register</h1>
<p>Declared observations for one build, environment and model.</p>
<div class="notice" role="note"><strong>Production qualification not established.</strong>
No release authorization. Review flags and evidence references are caller declarations, not authenticated here.</div>
<dl class="scope">{scope_html}</dl>
<dl class="metrics">
<div><dt>Declared reviewed passes — first batch</dt><dd class="metric">{first_pass}/{first}</dd></div>
<div><dt>Declared reviewed passes — all proposals</dt><dd class="metric">{total_pass}/{total}</dd></div>
<div><dt>First batch without declared reviewed pass</dt><dd class="metric">{remaining}</dd></div>
</dl>
<h2>Evidence breakdown</h2>
<div class="table-wrap"><table><thead><tr><th scope="col">Declared status</th>
<th class="num" scope="col">All</th><th class="num" scope="col">First batch</th>
</tr></thead><tbody>{counts}</tbody></table></div>
<h2>First delivery batch ({first})</h2>{_observations(report, True)}
<h2>Remaining roadmap proposals ({_text(report["target_total"] - report["first_batch_target"])})</h2>{_observations(report, False)}
<footer>Offline report. Validate referenced evidence independently against the exact scope before any release decision.</footer>
</main></body></html>"""
