import unittest

from nexus import db, eta_match


def _workspace(rows):
    con = db.connect(":memory:")
    con.execute("INSERT INTO vendors(id, name, tax_id) VALUES (1, 'Vendor One', '600-111-222')")
    for i, (name, total) in enumerate(rows, start=1):
        con.execute(
            "INSERT INTO bills(id, name, vendor_id, po_id, bill_date, state, amount_total, currency) "
            "VALUES (?, ?, 1, NULL, '2026-03-01', 'posted', ?, 'EGP')",
            (i, name, total),
        )
    return con


def _eta(con, rows):
    for i, (tax, ref, total, status) in enumerate(rows, start=1):
        con.execute(
            "INSERT INTO eta_invoices(id, uuid, issuer_tax_id, internal_id, issue_date, total, status) "
            "VALUES (?, ?, ?, ?, '2026-03-01', ?, ?)",
            (i, f"ETA-{i:06d}", tax, ref, total, status),
        )


class ReconcileTests(unittest.TestCase):
    def test_matched(self):
        con = _workspace([("BILL/2026/000001", 100.0)])
        _eta(con, [("600111222", "BILL/2026/1", 100.0, "VALID")])
        out = eta_match.reconcile(con)
        self.assertEqual(out["summary"]["MATCHED"], 1)
        self.assertEqual(out["results"][0]["verdict"], "MATCHED")

    def test_amount_mismatch(self):
        con = _workspace([("BILL/2026/000002", 100.0)])
        _eta(con, [("600111222", "BILL/2026/2", 120.0, "VALID")])
        self.assertEqual(eta_match.reconcile(con)["summary"]["AMOUNT_MISMATCH"], 1)

    def test_reference_mismatch_by_amount(self):
        con = _workspace([("BILL/2026/000003", 250.5)])
        _eta(con, [("600111222", "INV/2026/99", 250.5, "VALID")])
        self.assertEqual(eta_match.reconcile(con)["summary"]["REFERENCE_MISMATCH"], 1)

    def test_duplicate_portal_entry(self):
        con = _workspace([("BILL/2026/000004", 70.0)])
        _eta(con, [
            ("600111222", "BILL/2026/4", 70.0, "VALID"),
            ("600111222", "BILL/2026/0004", 70.0, "VALID"),
        ])
        out = eta_match.reconcile(con)
        self.assertEqual(out["summary"]["DUPLICATE"], 1)
        self.assertEqual(out["summary"]["MISSING_IN_ODOO"], 1)

    def test_missing_in_odoo_value(self):
        con = _workspace([])
        _eta(con, [
            ("600111222", "INV/1", 30.0, "VALID"),
            ("600111222", "INV/2", 20.0, "VALID"),
        ])
        out = eta_match.reconcile(con)
        self.assertEqual(out["summary"]["MISSING_IN_ODOO"], 2)
        self.assertAlmostEqual(out["missing_in_odoo_value"], 50.0)

    def test_odoo_only(self):
        con = _workspace([("BILL/2026/000005", 10.0)])
        out = eta_match.reconcile(con)
        self.assertEqual(out["summary"]["ODOO_ONLY"], 1)
        self.assertAlmostEqual(out["odoo_only_value"], 10.0)

    def test_rejected_and_cancelled(self):
        con = _workspace([])
        _eta(con, [
            ("600111222", "INV/1", 5.0, "REJECTED"),
            ("600111222", "INV/2", 6.0, "CANCELLED"),
        ])
        out = eta_match.reconcile(con)
        self.assertEqual(out["summary"]["ETA_REJECTED"], 1)
        self.assertEqual(out["summary"]["ETA_CANCELLED"], 1)

    def test_different_issuer_is_not_a_match(self):
        con = _workspace([("BILL/2026/000006", 100.0)])
        _eta(con, [("999999999", "BILL/2026/6", 100.0, "VALID")])
        out = eta_match.reconcile(con)
        self.assertEqual(out["summary"]["ODOO_ONLY"], 1)
        self.assertEqual(out["summary"]["MISSING_IN_ODOO"], 1)


if __name__ == "__main__":
    unittest.main()
