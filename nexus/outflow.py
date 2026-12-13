"""Weekly cash outflow reporting by project, cost centre, client and PO.

One SQL pass returns the atomic slices; ISO-week bucketing happens in Python
so the same rows feed both the weekly table and the per-dimension breakdowns.
"""

from __future__ import annotations

import datetime as dt
import sqlite3

_SQL = """
SELECT pay.pay_date            AS pay_date,
       SUM(pay.amount)         AS amount,
       po.id                   AS po_id,
       po.name                 AS po_name,
       prj.id                  AS project_id,
       prj.code                AS project_code,
       cc.id                   AS cc_id,
       cc.code                 AS cc_code,
       cl.name                 AS client_name
FROM payments pay
JOIN bills b            ON b.id = pay.bill_id
LEFT JOIN purchase_orders po ON po.id = b.po_id
LEFT JOIN projects prj  ON prj.id = po.project_id
LEFT JOIN cost_centers cc ON cc.id = po.cost_center_id
LEFT JOIN clients cl    ON cl.id = prj.client_id
{where}
GROUP BY pay.pay_date, po.id, prj.id, cc.id, cl.name
"""


def _where(start: str | None, end: str | None) -> tuple[str, tuple]:
    clauses, params = [], []
    if start:
        clauses.append("pay.pay_date >= ?")
        params.append(start)
    if end:
        clauses.append("pay.pay_date <= ?")
        params.append(end)
    return ("WHERE " + " AND ".join(clauses)) if clauses else "", tuple(params)


def iso_week(day: str) -> str:
    """``2026-03-05`` -> ``2026-W10``."""
    y, w, _ = dt.date.fromisoformat(day).isocalendar()
    return f"{y}-W{w:02d}"


def weekly_outflow(
    con: sqlite3.Connection, start: str | None = None, end: str | None = None
) -> list[dict]:
    where, params = _where(start, end)
    rows = con.execute(_SQL.format(where=where), params).fetchall()
    buckets: dict[str, dict] = {}
    for r in rows:
        key = iso_week(r["pay_date"])
        bucket = buckets.setdefault(key, {
            "week": key, "amount": 0.0, "projects": set(), "clients": set(), "pos": set(),
        })
        bucket["amount"] += r["amount"]
        if r["project_id"] is not None:
            bucket["projects"].add(r["project_id"])
        if r["client_name"]:
            bucket["clients"].add(r["client_name"])
        if r["po_id"] is not None:
            bucket["pos"].add(r["po_id"])
    out = []
    for key in sorted(buckets):
        b = buckets[key]
        out.append({
            "week": key, "amount": round(b["amount"], 2),
            "projects": len(b["projects"]), "clients": len(b["clients"]), "pos": len(b["pos"]),
        })
    return out


_DIMENSIONS = {
    "project": ("prj.code", "prj.code"),
    "cost_center": ("cc.code", "cc.code"),
    "client": ("cl.name", "cl.name"),
    "po": ("po.name", "po.name"),
}


def outflow_by_dimension(con: sqlite3.Connection, dimension: str, limit: int = 10) -> list[dict]:
    if dimension not in _DIMENSIONS:
        raise ValueError(f"dimension must be one of {sorted(_DIMENSIONS)}")
    expr, alias = _DIMENSIONS[dimension]
    rows = con.execute(
        f"""
        SELECT {expr} AS key, SUM(pay.amount) AS amount, COUNT(*) AS payments
        FROM payments pay
        JOIN bills b ON b.id = pay.bill_id
        LEFT JOIN purchase_orders po ON po.id = b.po_id
        LEFT JOIN projects prj ON prj.id = po.project_id
        LEFT JOIN cost_centers cc ON cc.id = po.cost_center_id
        LEFT JOIN clients cl ON cl.id = prj.client_id
        GROUP BY {expr}
        HAVING key IS NOT NULL
        ORDER BY amount DESC
        LIMIT ?
        """,
        (limit,),
    ).fetchall()
    return [{"key": r["key"], "amount": round(r["amount"], 2), "payments": r["payments"]} for r in rows]


def outflow_kpis(con: sqlite3.Connection) -> dict:
    row = con.execute(
        "SELECT COALESCE(SUM(amount), 0) AS total, COUNT(*) AS n, "
        "MIN(pay_date) AS first_day, MAX(pay_date) AS last_day FROM payments"
    ).fetchone()
    weeks = con.execute(
        "SELECT COUNT(DISTINCT substr(pay_date, 1, 4) || '-W' || "
        "printf('%02d', CAST(strftime('%W', pay_date) AS INTEGER) + 1)) FROM payments"
    ).fetchone()[0]
    total = row["total"] or 0
    return {
        "total_paid": round(total, 2),
        "payments": row["n"],
        "weeks": weeks or 1,
        "avg_week": round(total / (weeks or 1), 2),
        "first_day": row["first_day"],
        "last_day": row["last_day"],
    }
