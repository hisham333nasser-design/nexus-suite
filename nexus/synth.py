"""Deterministic synthetic data generator.

Every number produced here is fabricated for the public demo: the generator
is seeded, so the same seed always rebuilds the same workspace. No real
company, vendor, invoice or figure is represented.
"""

from __future__ import annotations

import datetime as dt
import random
import sqlite3

PROJECT_NAMES = [
    "Electromechanical", "Automation", "Automation Service", "Spare Parts",
    "Training Center", "Solar Retrofit", "Warehouse Expansion", "Metro Line 3",
]
COST_CENTER_NAMES = ["Operations", "Projects", "Service", "Procurement", "Admin", "Logistics"]
CLIENT_NAMES = [
    "Alpha Industrial Group", "Beta Contracting", "Gamma Foods",
    "Delta Logistics", "Epsilon Manufacturing", "Zeta Energy",
    "Eta Hospitality", "Theta Commerce",
]
VENDOR_STEMS = [
    "Nile Delta", "Cairo Metalworks", "Red Sea Supply", "Delta Electric",
    "Giza Components", "Sahara Trading", "Pyramid Tools", "Alexandria Marine",
    "Suez Industrial", "Luxor Materials", "Aswan Hydraulics", "Mansoura Fasteners",
]
VENDOR_SUFFIX = ["Co.", "LLC", "Group", "Industries", "Partners"]
ITEM_FAMILIES = ["ELM", "AUT", "SRV", "SPR", "TRN"]


def _iso_day(rng: random.Random, start: dt.date, days: int) -> str:
    return (start + dt.timedelta(days=rng.randrange(days))).isoformat()


def generate(
    con: sqlite3.Connection,
    *,
    seed: int = 7,
    bills: int = 12_000,
    eta_ratio: float = 0.92,
) -> dict[str, int]:
    """Fill an empty workspace and return the row counts.

    ``bills`` is the main scale knob; every other table is derived from it so
    the ratios stay realistic at any size.
    """
    rng = random.Random(seed)
    start = dt.date(2026, 1, 1)
    span = 300
    cur = con.cursor()

    # ---- master data -------------------------------------------------------
    clients = [(i + 1, n) for i, n in enumerate(CLIENT_NAMES)]
    cur.executemany("INSERT INTO clients(id, name) VALUES (?, ?)", clients)

    projects = []
    for i in range(1, 41):
        base = PROJECT_NAMES[(i - 1) % len(PROJECT_NAMES)]
        projects.append((i, f"PRJ-{i:03d}", f"{base} #{i:03d}", (i % len(clients)) + 1))
    cur.executemany("INSERT INTO projects(id, code, name, client_id) VALUES (?, ?, ?, ?)", projects)

    centers = [(i + 1, f"CC-{i + 1:02d}", n) for i, n in enumerate(COST_CENTER_NAMES)]
    cur.executemany("INSERT INTO cost_centers(id, code, name) VALUES (?, ?, ?)", centers)

    vendors = []
    for i in range(1, 121):
        stem = VENDOR_STEMS[(i - 1) % len(VENDOR_STEMS)]
        suffix = VENDOR_SUFFIX[(i - 1) % len(VENDOR_SUFFIX)]
        tax_id = f"{600 + i:03d}-{rng.randrange(100, 999)}-{rng.randrange(100, 999)}"
        vendors.append((i, f"{stem} {suffix} {i:03d}", tax_id))
    cur.executemany("INSERT INTO vendors(id, name, tax_id) VALUES (?, ?, ?)", vendors)

    n_po = max(50, bills // 6)
    pos = []
    for i in range(1, n_po + 1):
        pos.append((
            i, f"PO/2026/{i:05d}", rng.randrange(1, len(vendors) + 1),
            rng.randrange(1, len(projects) + 1), rng.randrange(1, len(centers) + 1),
            _iso_day(rng, start, span), round(rng.uniform(5_000, 900_000), 2),
        ))
    cur.executemany(
        "INSERT INTO purchase_orders(id, name, vendor_id, project_id, cost_center_id, order_date, amount) "
        "VALUES (?, ?, ?, ?, ?, ?, ?)", pos,
    )

    # ---- bills + lines -----------------------------------------------------
    bill_rows: list[tuple] = []
    line_rows: list[tuple] = []
    line_id = 0
    for b in range(1, bills + 1):
        po = pos[rng.randrange(len(pos))]
        vendor_id = po[2]
        lines = rng.randint(1, 5)
        total = 0.0
        for _ in range(lines):
            line_id += 1
            qty = rng.randint(1, 40)
            price = round(rng.uniform(80, 12_000), 2)
            amount = round(qty * price, 2)
            total += amount
            fam = ITEM_FAMILIES[rng.randrange(len(ITEM_FAMILIES))]
            line_rows.append((
                line_id, b, f"{fam}-{rng.randrange(1, 4000):04d}",
                f"{fam} component batch {rng.randrange(1, 900)}", qty, price, amount,
                po[3], po[4],
            ))
        total = round(total, 2)
        state = rng.choices(["draft", "posted", "paid"], weights=[5, 35, 60])[0]
        bill_rows.append((
            b, f"BILL/2026/{b:06d}", vendor_id, po[0], _iso_day(rng, start, span),
            state, total, "EGP",
        ))
    cur.executemany(
        "INSERT INTO bills(id, name, vendor_id, po_id, bill_date, state, amount_total, currency) "
        "VALUES (?, ?, ?, ?, ?, ?, ?, ?)", bill_rows,
    )
    cur.executemany(
        "INSERT INTO bill_lines(id, bill_id, item_code, description, quantity, price_unit, amount, "
        "project_id, cost_center_id) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)", line_rows,
    )

    # ---- ETA portal invoices ----------------------------------------------
    # Most bills appear on the ETA portal; a slice is reference-mismatched,
    # duplicated, rejected, cancelled, or only present on one of the sides.
    eta_rows: list[tuple] = []
    eta_id = 0
    for row in bill_rows:
        b_id, b_name, vendor_id, _po, b_date, _state, total, _cur = row
        roll = rng.random()
        if roll > eta_ratio:
            continue  # Odoo only
        eta_id += 1
        tax_id = vendors[vendor_id - 1][2]
        internal = b_name
        status = "VALID"
        if roll > eta_ratio - 0.02:
            internal = b_name.replace("BILL/", "INV/")  # reference mismatch
        elif roll > eta_ratio - 0.03:
            internal = b_name.replace("000", "00", 1)  # cosmetic variant
        elif roll > eta_ratio - 0.04:
            status = "REJECTED"
        elif roll > eta_ratio - 0.05:
            status = "CANCELLED"
        elif roll > eta_ratio - 0.07:
            # duplicate portal entry for the same bill
            eta_rows.append((eta_id, f"ETA-{eta_id:08d}", tax_id, internal, b_date, total, "VALID"))
            eta_id += 1
        amount = total if rng.random() > 0.03 else round(total + rng.uniform(-40, 40), 2)
        eta_rows.append((eta_id, f"ETA-{eta_id:08d}", tax_id, internal, b_date, amount, status))
    # a few ETA-only invoices (never entered in Odoo)
    for _ in range(max(10, bills // 40)):
        eta_id += 1
        v = vendors[rng.randrange(len(vendors))]
        eta_rows.append((
            eta_id, f"ETA-{eta_id:08d}", v[2],
            f"INV/EXT/{rng.randrange(100000, 999999)}", _iso_day(rng, start, span),
            round(rng.uniform(1_000, 250_000), 2), "VALID",
        ))
    cur.executemany(
        "INSERT INTO eta_invoices(id, uuid, issuer_tax_id, internal_id, issue_date, total, status) "
        "VALUES (?, ?, ?, ?, ?, ?, ?)", eta_rows,
    )

    # ---- payments ----------------------------------------------------------
    payments = []
    pay_id = 0
    for row in bill_rows:
        b_id, b_name, _v, _po, b_date, state, total, _cur = row
        if state != "paid":
            continue
        pay_id += 1
        d = dt.date.fromisoformat(b_date) + dt.timedelta(days=rng.randrange(1, 45))
        payments.append((pay_id, f"PAY/2026/{pay_id:06d}", b_id, d.isoformat(), total))
    cur.executemany(
        "INSERT INTO payments(id, name, bill_id, pay_date, amount) VALUES (?, ?, ?, ?, ?)",
        payments,
    )

    # ---- import shipments (landed cost) ------------------------------------
    shipments = []
    ship_lines = []
    n_ship = max(20, bills // 40)
    sl_id = 0
    for s in range(1, n_ship + 1):
        vendor_id = rng.randrange(1, len(vendors) + 1)
        goods = round(rng.uniform(200_000, 4_000_000), 2)
        shipments.append((
            s, f"SHIP/2026/{s:04d}", vendor_id, _iso_day(rng, start, span), goods,
            round(goods * rng.uniform(0.04, 0.09), 2),      # freight
            round(goods * rng.uniform(0.05, 0.15), 2),      # customs duty
            round(goods * rng.uniform(0.14, 0.14), 2),      # VAT 14%
            round(rng.uniform(2_000, 25_000), 2),           # documentation
            round(rng.uniform(5_000, 60_000), 2),           # customs window
        ))
        remaining = goods
        n_lines = rng.randint(3, 8)
        for j in range(n_lines):
            sl_id += 1
            last = j == n_lines - 1
            value = round(remaining, 2) if last else round(goods / n_lines * rng.uniform(0.6, 1.4), 2)
            value = min(value, remaining)
            remaining = round(remaining - value, 2)
            qty = rng.randint(1, 60)
            # unit sell price is a markup on the goods unit cost; import
            # charges later eat into it, so a slice of lines goes negative.
            sell_price = round((value / qty) * rng.uniform(1.10, 1.75), 2)
            ship_lines.append((
                sl_id, s, f"{ITEM_FAMILIES[rng.randrange(len(ITEM_FAMILIES))]}-{rng.randrange(1, 4000):04d}",
                qty, round(rng.uniform(5, 120), 1), value, sell_price,
            ))
    cur.executemany(
        "INSERT INTO shipments(id, name, vendor_id, shipment_date, goods_value, freight, "
        "customs_duty, vat, documentation, window_charges) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
        shipments,
    )
    cur.executemany(
        "INSERT INTO shipment_lines(id, shipment_id, item_code, quantity, weight_kg, value, sell_price) "
        "VALUES (?, ?, ?, ?, ?, ?, ?)", ship_lines,
    )

    # ---- standalone charge pool (invoice / RFQ level) ----------------------
    charges = []
    for c in range(1, 61):
        charges.append((
            c, rng.choice(["INVOICE", "RFQ"]), f"Charge {c:02d}",
            round(rng.uniform(500, 40_000), 2), rng.choice(["value", "quantity", "weight"]),
        ))
    cur.executemany("INSERT INTO charges(id, source, label, amount, basis) VALUES (?, ?, ?, ?, ?)", charges)

    con.commit()
    from .db import table_counts
    return table_counts(con)
