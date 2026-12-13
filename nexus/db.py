"""SQLite storage layer for the Nexus demo workspace.

The demo keeps everything in one SQLite file (or in memory) so the whole
pipeline can run in a single process with no external services.
"""

from __future__ import annotations

import sqlite3

SCHEMA = """
CREATE TABLE IF NOT EXISTS clients (
    id      INTEGER PRIMARY KEY,
    name    TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS projects (
    id        INTEGER PRIMARY KEY,
    code      TEXT NOT NULL UNIQUE,
    name      TEXT NOT NULL,
    client_id INTEGER NOT NULL REFERENCES clients(id)
);

CREATE TABLE IF NOT EXISTS cost_centers (
    id   INTEGER PRIMARY KEY,
    code TEXT NOT NULL UNIQUE,
    name TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS vendors (
    id     INTEGER PRIMARY KEY,
    name   TEXT NOT NULL,
    tax_id TEXT NOT NULL UNIQUE
);

CREATE TABLE IF NOT EXISTS purchase_orders (
    id            INTEGER PRIMARY KEY,
    name          TEXT NOT NULL UNIQUE,
    vendor_id     INTEGER NOT NULL REFERENCES vendors(id),
    project_id    INTEGER NOT NULL REFERENCES projects(id),
    cost_center_id INTEGER NOT NULL REFERENCES cost_centers(id),
    order_date    TEXT NOT NULL,
    amount        REAL NOT NULL
);

CREATE TABLE IF NOT EXISTS bills (
    id          INTEGER PRIMARY KEY,
    name        TEXT NOT NULL UNIQUE,
    vendor_id   INTEGER NOT NULL REFERENCES vendors(id),
    po_id       INTEGER REFERENCES purchase_orders(id),
    bill_date   TEXT NOT NULL,
    state       TEXT NOT NULL CHECK (state IN ('draft', 'posted', 'paid')),
    amount_total REAL NOT NULL,
    currency    TEXT NOT NULL DEFAULT 'EGP'
);

CREATE TABLE IF NOT EXISTS bill_lines (
    id          INTEGER PRIMARY KEY,
    bill_id     INTEGER NOT NULL REFERENCES bills(id),
    item_code   TEXT NOT NULL,
    description TEXT NOT NULL,
    quantity    REAL NOT NULL,
    price_unit  REAL NOT NULL,
    amount      REAL NOT NULL,
    project_id  INTEGER REFERENCES projects(id),
    cost_center_id INTEGER REFERENCES cost_centers(id)
);

CREATE TABLE IF NOT EXISTS eta_invoices (
    id             INTEGER PRIMARY KEY,
    uuid           TEXT NOT NULL UNIQUE,
    issuer_tax_id  TEXT NOT NULL,
    internal_id    TEXT NOT NULL,
    issue_date     TEXT NOT NULL,
    total          REAL NOT NULL,
    status         TEXT NOT NULL CHECK (status IN ('VALID', 'REJECTED', 'CANCELLED'))
);

CREATE TABLE IF NOT EXISTS payments (
    id       INTEGER PRIMARY KEY,
    name     TEXT NOT NULL UNIQUE,
    bill_id  INTEGER NOT NULL REFERENCES bills(id),
    pay_date TEXT NOT NULL,
    amount   REAL NOT NULL
);

CREATE TABLE IF NOT EXISTS shipments (
    id             INTEGER PRIMARY KEY,
    name           TEXT NOT NULL UNIQUE,
    vendor_id      INTEGER NOT NULL REFERENCES vendors(id),
    shipment_date  TEXT NOT NULL,
    goods_value    REAL NOT NULL,
    freight        REAL NOT NULL,
    customs_duty   REAL NOT NULL,
    vat            REAL NOT NULL,
    documentation  REAL NOT NULL,
    window_charges REAL NOT NULL
);

CREATE TABLE IF NOT EXISTS shipment_lines (
    id          INTEGER PRIMARY KEY,
    shipment_id INTEGER NOT NULL REFERENCES shipments(id),
    item_code   TEXT NOT NULL,
    quantity    REAL NOT NULL,
    weight_kg   REAL NOT NULL,
    value       REAL NOT NULL,
    sell_price  REAL NOT NULL
);

CREATE TABLE IF NOT EXISTS charges (
    id       INTEGER PRIMARY KEY,
    source   TEXT NOT NULL,
    label    TEXT NOT NULL,
    amount   REAL NOT NULL,
    basis    TEXT NOT NULL CHECK (basis IN ('value', 'quantity', 'weight'))
);

CREATE INDEX IF NOT EXISTS ix_po_project   ON purchase_orders(project_id);
CREATE INDEX IF NOT EXISTS ix_po_cc        ON purchase_orders(cost_center_id);
CREATE INDEX IF NOT EXISTS ix_po_vendor    ON purchase_orders(vendor_id);
CREATE INDEX IF NOT EXISTS ix_bill_po      ON bills(po_id);
CREATE INDEX IF NOT EXISTS ix_bill_vendor  ON bills(vendor_id);
CREATE INDEX IF NOT EXISTS ix_bill_date    ON bills(bill_date);
CREATE INDEX IF NOT EXISTS ix_line_bill    ON bill_lines(bill_id);
CREATE INDEX IF NOT EXISTS ix_line_project ON bill_lines(project_id);
CREATE INDEX IF NOT EXISTS ix_line_cc      ON bill_lines(cost_center_id);
CREATE INDEX IF NOT EXISTS ix_pay_bill     ON payments(bill_id);
CREATE INDEX IF NOT EXISTS ix_pay_date     ON payments(pay_date);
CREATE INDEX IF NOT EXISTS ix_eta_tax      ON eta_invoices(issuer_tax_id);
CREATE INDEX IF NOT EXISTS ix_eta_ref      ON eta_invoices(internal_id);
CREATE INDEX IF NOT EXISTS ix_ship_line    ON shipment_lines(shipment_id);
"""


def connect(path: str = ":memory:") -> sqlite3.Connection:
    """Open a connection, apply pragmas and make sure the schema exists."""
    con = sqlite3.connect(path)
    con.row_factory = sqlite3.Row
    con.execute("PRAGMA journal_mode = WAL")
    con.execute("PRAGMA synchronous = NORMAL")
    con.execute("PRAGMA foreign_keys = ON")
    con.executescript(SCHEMA)
    return con


def table_counts(con: sqlite3.Connection) -> dict[str, int]:
    """Row count per demo table (used by the CLI summary)."""
    names = [
        "clients", "projects", "cost_centers", "vendors", "purchase_orders",
        "bills", "bill_lines", "eta_invoices", "payments", "shipments",
        "shipment_lines", "charges",
    ]
    return {n: con.execute(f"SELECT COUNT(*) FROM {n}").fetchone()[0] for n in names}
