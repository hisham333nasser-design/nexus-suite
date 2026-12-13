"""Micro-benchmark of the whole pipeline on an in-memory workspace.

Run with ``python -m nexus bench``. Numbers are wall-clock on the machine
that runs it; the point is the shape (linear in documents, one SQL pass per
report), not a fixed constant.
"""

from __future__ import annotations

import time

from . import db, eta_match, landed_cost, outflow, report, synth


def _timed(stage: str, fn, *args, **kwargs):
    t0 = time.perf_counter()
    result = fn(*args, **kwargs)
    return stage, (time.perf_counter() - t0) * 1000, result


def run(bills: int = 12_000, seed: int = 7) -> list[tuple[str, float]]:
    rows: list[tuple[str, float]] = []
    con = db.connect(":memory:")

    stage, ms, _ = _timed("generate workspace", synth.generate, con, seed=seed, bills=bills)
    rows.append((stage, ms))

    stage, ms, eta = _timed("AP x ETA reconcile", eta_match.reconcile, con)
    rows.append((stage, ms))

    stage, ms, weekly = _timed("weekly outflow", outflow.weekly_outflow, con)
    rows.append((stage, ms))

    for dim in ("project", "cost_center", "client", "po"):
        stage, ms, _ = _timed(f"outflow by {dim}", outflow.outflow_by_dimension, con, dim)
        rows.append((stage, ms))

    stage, ms, lc = _timed("landed cost (all shipments)", landed_cost.landed_cost, con)
    rows.append((stage, ms))

    import tempfile
    from pathlib import Path

    tmp = Path(tempfile.mkdtemp()) / "dashboard.html"
    stage, ms, _ = _timed("dashboard HTML", report.build_dashboard, con, tmp)
    rows.append((stage, ms))

    counts = db.table_counts(con)
    lines = counts["bill_lines"] + counts["eta_invoices"] + counts["payments"] + counts["shipment_lines"]
    rows.append((f"documents processed ({lines:,})", sum(ms for _, ms in rows)))
    con.close()
    return rows


def render(rows: list[tuple[str, float]]) -> str:
    out = ["| Stage | Time |", "|---|---:|"]
    for stage, ms in rows:
        out.append(f"| {stage} | {ms:,.1f} ms |")
    return "\n".join(out)
