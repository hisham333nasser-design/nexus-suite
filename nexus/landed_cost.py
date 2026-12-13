"""Landed cost: allocate import charges to shipment lines.

A shipment carries the goods value plus freight, customs duty, VAT,
documentation and customs-window fees. Each line receives a share of every
charge (by value, quantity or weight) and the result is the true landed unit
cost, which can be compared with the sell price to expose negative margins.
"""

from __future__ import annotations

import sqlite3

from .allocate import allocate_charges

BASIS_COLUMNS = {"value": "value", "quantity": "quantity", "weight": "weight_kg"}


def _charges(row: sqlite3.Row, include_vat: bool) -> dict[str, float]:
    charges = {
        "freight": row["freight"],
        "customs_duty": row["customs_duty"],
        "documentation": row["documentation"],
        "window_charges": row["window_charges"],
    }
    if include_vat:
        charges["vat"] = row["vat"]
    return charges


def landed_cost(
    con: sqlite3.Connection,
    shipment_id: int | None = None,
    *,
    basis: str = "value",
    include_vat: bool = True,
) -> list[dict]:
    """Return per-line landed cost rows for one shipment or all of them."""
    if basis not in BASIS_COLUMNS:
        raise ValueError(f"basis must be one of {sorted(BASIS_COLUMNS)}")
    col = BASIS_COLUMNS[basis]

    where = "WHERE s.id = ?" if shipment_id is not None else ""
    params: tuple = (shipment_id,) if shipment_id is not None else ()
    shipments = con.execute(
        f"SELECT s.* FROM shipments s {where} ORDER BY s.id", params
    ).fetchall()

    out: list[dict] = []
    for ship in shipments:
        lines = con.execute(
            "SELECT * FROM shipment_lines WHERE shipment_id = ? ORDER BY id", (ship["id"],)
        ).fetchall()
        if not lines:
            continue
        weights = [float(line[col]) for line in lines]
        charge_total = _charges(ship, include_vat)
        allocated = allocate_charges(charge_total, weights)
        goods_total = sum(line["value"] for line in lines)
        goods_parts = _exact_goods(lines, ship["goods_value"]) if abs(goods_total - ship["goods_value"]) > 0.01 else [line["value"] for line in lines]

        for line, charge, goods in zip(lines, allocated, goods_parts):
            allocated_total = round(sum(charge.values()), 2)
            landed = round(goods + allocated_total, 2)
            qty = line["quantity"] or 1
            sell_total = round(line["sell_price"] * qty, 2)
            out.append({
                "shipment": ship["name"],
                "item_code": line["item_code"],
                "quantity": line["quantity"],
                "goods": round(goods, 2),
                "charges": round(allocated_total, 2),
                "landed_total": landed,
                "landed_unit": round(landed / qty, 4),
                "sell_total": sell_total,
                "margin": round(sell_total - landed, 2),
            })
    return out


def _exact_goods(lines: list[sqlite3.Row], goods_value: float) -> list[float]:
    """If line values drift from the shipment header, re-split the header exactly."""
    from .allocate import allocate_amounts

    return allocate_amounts(goods_value, [line["value"] for line in lines])


def landed_cost_summary(con: sqlite3.Connection, **kwargs) -> dict:
    rows = landed_cost(con, **kwargs)
    negatives = [r for r in rows if r["margin"] < 0]
    return {
        "lines": len(rows),
        "goods": round(sum(r["goods"] for r in rows), 2),
        "charges": round(sum(r["charges"] for r in rows), 2),
        "landed": round(sum(r["landed_total"] for r in rows), 2),
        "sell": round(sum(r["sell_total"] for r in rows), 2),
        "margin": round(sum(r["margin"] for r in rows), 2),
        "negative_margin_lines": len(negatives),
    }
