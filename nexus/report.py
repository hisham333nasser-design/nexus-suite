"""Self-contained HTML dashboard and CSV exports.

No JavaScript framework and no external assets: one HTML file that opens
anywhere, generated from the same query functions the CLI uses.
"""

from __future__ import annotations

import csv
import html
import sqlite3
from pathlib import Path

from . import eta_match, landed_cost, outflow

_CSS = """
:root{--bg:#0b1120;--panel:#111a2e;--line:#1e2a44;--ink:#e6edf7;--muted:#8fa3c1;
--accent:#4cc9f0;--good:#37d67a;--warn:#f7b731;--bad:#ff5c7a}
*{box-sizing:border-box}body{margin:0;background:var(--bg);color:var(--ink);
font:14px/1.5 "Segoe UI",system-ui,sans-serif}
.wrap{max-width:1100px;margin:0 auto;padding:32px 24px}
header{display:flex;justify-content:space-between;align-items:flex-end;border-bottom:1px solid var(--line);padding-bottom:18px;margin-bottom:24px}
h1{margin:0;font-size:26px;letter-spacing:.3px}h1 span{color:var(--accent)}
.sub{color:var(--muted);margin-top:4px}.tag{font:11px/1 ui-monospace,monospace;color:var(--muted);border:1px solid var(--line);border-radius:999px;padding:6px 10px}
.kpis{display:grid;grid-template-columns:repeat(4,1fr);gap:14px;margin-bottom:26px}
.kpi{background:var(--panel);border:1px solid var(--line);border-radius:14px;padding:16px}
.kpi .label{color:var(--muted);font-size:11px;text-transform:uppercase;letter-spacing:.8px}
.kpi .value{font-size:24px;font-weight:700;margin-top:6px}
.kpi .hint{color:var(--muted);font-size:11px;margin-top:2px}
section{margin:26px 0}section h2{font-size:15px;text-transform:uppercase;letter-spacing:1px;color:var(--muted);margin:0 0 12px}
table{width:100%;border-collapse:collapse;background:var(--panel);border:1px solid var(--line);border-radius:12px;overflow:hidden}
th,td{padding:9px 12px;text-align:left;border-bottom:1px solid var(--line);font-size:13px}
th{color:var(--muted);font-weight:600;font-size:11px;text-transform:uppercase;letter-spacing:.7px}
tr:last-child td{border-bottom:0}td.num{text-align:right;font-family:ui-monospace,Consolas,monospace}
.bar{height:6px;border-radius:3px;background:linear-gradient(90deg,var(--accent),#7b61ff);min-width:2px}
.pill{display:inline-block;padding:2px 8px;border-radius:999px;font-size:11px;font-weight:600}
.good{background:rgba(55,214,122,.14);color:var(--good)}.warn{background:rgba(247,183,49,.14);color:var(--warn)}
.bad{background:rgba(255,92,122,.14);color:var(--bad)}.info{background:rgba(76,201,240,.14);color:var(--accent)}
.two{display:grid;grid-template-columns:1fr 1fr;gap:18px}
footer{color:var(--muted);font-size:11px;border-top:1px solid var(--line);margin-top:34px;padding-top:14px}
@media(max-width:800px){.kpis{grid-template-columns:repeat(2,1fr)}.two{grid-template-columns:1fr}}
"""

_VERDICT_STYLE = {
    "MATCHED": "good", "AMOUNT_MISMATCH": "warn", "REFERENCE_MISMATCH": "warn",
    "DUPLICATE": "bad", "MISSING_IN_ODOO": "bad", "ODOO_ONLY": "info",
    "ETA_REJECTED": "bad", "ETA_CANCELLED": "info",
}


def _money(x: float) -> str:
    return f"{x:,.2f}"


def _bar(value: float, max_value: float) -> str:
    width = 0 if max_value <= 0 else max(2, round(value / max_value * 100))
    return f'<div class="bar" style="width:{width}%"></div>'


def build_dashboard(con: sqlite3.Connection, path: str | Path) -> dict:
    kpis = outflow.outflow_kpis(con)
    weekly = outflow.weekly_outflow(con)
    by_project = outflow.outflow_by_dimension(con, "project", 8)
    by_cc = outflow.outflow_by_dimension(con, "cost_center", 6)
    by_client = outflow.outflow_by_dimension(con, "client", 6)
    eta = eta_match.reconcile(con)
    lc = landed_cost.landed_cost_summary(con)

    max_week = max((w["amount"] for w in weekly), default=0)
    max_proj = max((p["amount"] for p in by_project), default=0)

    weeks_rows = "".join(
        f"<tr><td>{w['week']}</td><td class='num'>{_money(w['amount'])}</td>"
        f"<td>{_bar(w['amount'], max_week)}</td><td class='num'>{w['projects']}</td>"
        f"<td class='num'>{w['pos']}</td></tr>"
        for w in weekly[-14:]
    )
    project_rows = "".join(
        f"<tr><td>{html.escape(str(p['key']))}</td><td class='num'>{_money(p['amount'])}</td>"
        f"<td>{_bar(p['amount'], max_proj)}</td></tr>"
        for p in by_project
    )
    cc_rows = "".join(
        f"<tr><td>{html.escape(str(c['key']))}</td><td class='num'>{_money(c['amount'])}</td></tr>"
        for c in by_cc
    )
    client_rows = "".join(
        f"<tr><td>{html.escape(str(c['key']))}</td><td class='num'>{_money(c['amount'])}</td></tr>"
        for c in by_client
    )
    verdict_rows = "".join(
        f"<tr><td><span class='pill {_VERDICT_STYLE.get(v, 'info')}'>{v}</span></td>"
        f"<td class='num'>{n}</td></tr>"
        for v, n in eta["summary"].items() if n
    )

    doc = f"""<!DOCTYPE html>
<html lang="en"><head><meta charset="utf-8"/>
<meta name="viewport" content="width=device-width,initial-scale=1"/>
<title>Nexus Suite - Finance Dashboard</title><style>{_CSS}</style></head>
<body><div class="wrap">
<header><div><h1>Nexus <span>Suite</span></h1>
<div class="sub">Internal finance operations - public demo with synthetic data</div></div>
<span class="tag">generated from SQLite &middot; no external assets</span></header>

<div class="kpis">
  <div class="kpi"><div class="label">Cash paid</div><div class="value">{_money(kpis['total_paid'])}</div><div class="hint">EGP &middot; {kpis['payments']:,} payments</div></div>
  <div class="kpi"><div class="label">Avg / week</div><div class="value">{_money(kpis['avg_week'])}</div><div class="hint">{kpis['weeks']} ISO weeks</div></div>
  <div class="kpi"><div class="label">ETA matched</div><div class="value">{eta['summary']['MATCHED']:,}</div><div class="hint">of {eta['eta_documents']:,} portal documents</div></div>
  <div class="kpi"><div class="label">Landed margin</div><div class="value">{_money(lc['margin'])}</div><div class="hint">{lc['negative_margin_lines']} lines below cost</div></div>
</div>

<section><h2>Weekly cash outflow (last 14 weeks)</h2>
<table><thead><tr><th>Week</th><th>Amount</th><th></th><th>Projects</th><th>POs</th></tr></thead>
<tbody>{weeks_rows}</tbody></table></section>

<div class="two">
<section><h2>Top projects</h2>
<table><thead><tr><th>Project</th><th>Paid</th><th></th></tr></thead><tbody>{project_rows}</tbody></table></section>
<section><h2>Cost centres</h2>
<table><thead><tr><th>Cost centre</th><th>Paid</th></tr></thead><tbody>{cc_rows}</tbody></table></section>
</div>

<div class="two">
<section><h2>Clients</h2>
<table><thead><tr><th>Client</th><th>Paid</th></tr></thead><tbody>{client_rows}</tbody></table></section>
<section><h2>AP x ETA verdicts</h2>
<table><thead><tr><th>Verdict</th><th>Documents</th></tr></thead><tbody>{verdict_rows}</tbody></table></section>
</div>

<footer>All figures are fabricated by the seeded generator in <code>nexus/synth.py</code>.
No real company, vendor, invoice or amount is represented.</footer>
</div></body></html>"""

    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(doc, encoding="utf-8")
    return {
        "path": str(path),
        "weeks": len(weekly),
        "eta_matched": eta["summary"]["MATCHED"],
        "landed_lines": lc["lines"],
    }


def export_csv(rows: list[dict], path: str | Path) -> Path:
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    if not rows:
        path.write_text("", encoding="utf-8")
        return path
    with path.open("w", newline="", encoding="utf-8") as fh:
        writer = csv.DictWriter(fh, fieldnames=list(rows[0].keys()))
        writer.writeheader()
        writer.writerows(rows)
    return path
