"""AP x ETA reconciliation.

Matches Odoo vendor bills against incoming Egyptian Tax Authority e-invoices
and assigns one verdict per pair or per orphan document:

    MATCHED             same issuer, same reference, same amount
    AMOUNT_MISMATCH     same issuer + reference, amount outside tolerance
    REFERENCE_MISMATCH  same issuer + amount, reference differs
    DUPLICATE           the portal holds the same invoice more than once
    MISSING_IN_ODOO     valid on the portal, absent from Odoo
    ODOO_ONLY           in Odoo, never seen on the portal
    ETA_REJECTED        portal document rejected by the authority
    ETA_CANCELLED       portal document cancelled

The engine is a single pass over both sides with hash indexes, so it stays
linear in the number of documents.
"""

from __future__ import annotations

import sqlite3
from collections import defaultdict

from .normalize import money_equal, normalize_ref, normalize_tax_id

VERDICTS = (
    "MATCHED", "AMOUNT_MISMATCH", "REFERENCE_MISMATCH", "DUPLICATE",
    "MISSING_IN_ODOO", "ODOO_ONLY", "ETA_REJECTED", "ETA_CANCELLED",
)

_OPEN_ETA = ("VALID",)


def _load_bills(con: sqlite3.Connection) -> list[sqlite3.Row]:
    return con.execute(
        "SELECT b.id, b.name, b.amount_total, v.tax_id AS issuer_tax_id "
        "FROM bills b JOIN vendors v ON v.id = b.vendor_id ORDER BY b.id"
    ).fetchall()


def _load_eta(con: sqlite3.Connection) -> list[sqlite3.Row]:
    return con.execute(
        "SELECT id, uuid, issuer_tax_id, internal_id, total, status "
        "FROM eta_invoices ORDER BY id"
    ).fetchall()


def reconcile(con: sqlite3.Connection, tolerance: float = 0.01) -> dict:
    """Run the match and return summary + per-document results."""
    bills = _load_bills(con)
    eta = _load_eta(con)

    by_ref: dict[tuple, list[int]] = defaultdict(list)
    by_amount: dict[tuple, list[int]] = defaultdict(list)
    for idx, e in enumerate(eta):
        tax = normalize_tax_id(e["issuer_tax_id"])
        by_ref[(tax, normalize_ref(e["internal_id"]))].append(idx)
        by_amount[(tax, round(e["total"], 2))].append(idx)

    used: set[int] = set()
    results: list[dict] = []

    for b in bills:
        tax = normalize_tax_id(b["issuer_tax_id"])
        ref = normalize_ref(b["name"])
        exact = [i for i in by_ref.get((tax, ref), []) if i not in used]
        if exact:
            # Two portal rows with the same reference are a duplicate even
            # if one of them happens to match the bill.
            i = exact[0]
            used.add(i)
            e = eta[i]
            if len(by_ref[(tax, ref)]) > 1:
                verdict = "DUPLICATE"
            elif not money_equal(b["amount_total"], e["total"], tolerance):
                verdict = "AMOUNT_MISMATCH"
            else:
                verdict = "MATCHED"
            results.append(_pair(verdict, b, e))
            continue

        same_amount = [i for i in by_amount.get((tax, round(b["amount_total"], 2)), []) if i not in used]
        if same_amount:
            i = same_amount[0]
            used.add(i)
            results.append(_pair("REFERENCE_MISMATCH", b, eta[i]))
            continue

        results.append(_pair("ODOO_ONLY", b, None))

    for idx, e in enumerate(eta):
        if idx in used:
            continue
        if e["status"] == "REJECTED":
            verdict = "ETA_REJECTED"
        elif e["status"] == "CANCELLED":
            verdict = "ETA_CANCELLED"
        else:
            verdict = "MISSING_IN_ODOO"
        results.append(_pair(verdict, None, e))

    summary = {v: 0 for v in VERDICTS}
    odoo_total = 0.0
    eta_total = 0.0
    for r in results:
        summary[r["verdict"]] += 1
        if r["verdict"] in ("MISSING_IN_ODOO",):
            eta_total += r["eta_total"] or 0.0
        if r["verdict"] == "ODOO_ONLY":
            odoo_total += r["bill_total"] or 0.0
    return {
        "summary": summary,
        "bills": len(bills),
        "eta_documents": len(eta),
        "missing_in_odoo_value": round(eta_total, 2),
        "odoo_only_value": round(odoo_total, 2),
        "results": results,
    }


def _pair(verdict: str, bill, eta) -> dict:
    return {
        "verdict": verdict,
        "bill_id": bill["id"] if bill is not None else None,
        "bill_name": bill["name"] if bill is not None else None,
        "bill_total": bill["amount_total"] if bill is not None else None,
        "eta_id": eta["id"] if eta is not None else None,
        "eta_uuid": eta["uuid"] if eta is not None else None,
        "eta_ref": eta["internal_id"] if eta is not None else None,
        "eta_total": eta["total"] if eta is not None else None,
    }
