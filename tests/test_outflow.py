import unittest

from nexus import db, outflow


class OutflowTests(unittest.TestCase):
    def setUp(self):
        self.con = db.connect(":memory:")
        c = self.con
        c.execute("INSERT INTO clients(id, name) VALUES (1, 'Client One')")
        c.execute("INSERT INTO projects(id, code, name, client_id) VALUES (1, 'PRJ-001', 'Project One', 1)")
        c.execute("INSERT INTO cost_centers(id, code, name) VALUES (1, 'CC-01', 'Operations')")
        c.execute("INSERT INTO vendors(id, name, tax_id) VALUES (1, 'Vendor', '600111222')")
        c.execute(
            "INSERT INTO purchase_orders(id, name, vendor_id, project_id, cost_center_id, order_date, amount) "
            "VALUES (1, 'PO/1', 1, 1, 1, '2026-01-01', 1000)"
        )

    def _bill(self, bid, name, date, amount, state="paid"):
        self.con.execute(
            "INSERT INTO bills(id, name, vendor_id, po_id, bill_date, state, amount_total) "
            "VALUES (?, ?, 1, 1, ?, ?, ?)",
            (bid, name, date, state, amount),
        )

    def _pay(self, pid, bill, date, amount):
        self.con.execute(
            "INSERT INTO payments(id, name, bill_id, pay_date, amount) VALUES (?, ?, ?, ?, ?)",
            (pid, f"PAY/{pid}", bill, date, amount),
        )

    def test_iso_week(self):
        self.assertEqual(outflow.iso_week("2026-01-01"), "2026-W01")
        self.assertEqual(outflow.iso_week("2026-12-31"), "2026-W53")

    def test_week_bucketing_sums(self):
        self._bill(1, "B1", "2026-01-05", 100)
        self._bill(2, "B2", "2026-01-06", 50)
        self._bill(3, "B3", "2026-01-13", 70)
        self._pay(1, 1, "2026-01-07", 100)
        self._pay(2, 2, "2026-01-08", 50)
        self._pay(3, 3, "2026-01-14", 70)
        weeks = outflow.weekly_outflow(self.con)
        self.assertEqual([w["week"] for w in weeks], ["2026-W02", "2026-W03"])
        self.assertAlmostEqual(weeks[0]["amount"], 150.0)
        self.assertAlmostEqual(weeks[1]["amount"], 70.0)

    def test_date_filter(self):
        self._bill(1, "B1", "2026-01-05", 100)
        self._bill(2, "B2", "2026-02-05", 200)
        self._pay(1, 1, "2026-01-07", 100)
        self._pay(2, 2, "2026-02-07", 200)
        rows = outflow.weekly_outflow(self.con, start="2026-02-01")
        self.assertEqual(len(rows), 1)
        self.assertAlmostEqual(rows[0]["amount"], 200.0)

    def test_dimensions(self):
        self._bill(1, "B1", "2026-01-05", 100)
        self._pay(1, 1, "2026-01-07", 100)
        self.assertEqual(outflow.outflow_by_dimension(self.con, "project")[0]["key"], "PRJ-001")
        self.assertEqual(outflow.outflow_by_dimension(self.con, "cost_center")[0]["key"], "CC-01")
        self.assertEqual(outflow.outflow_by_dimension(self.con, "client")[0]["key"], "Client One")
        self.assertEqual(outflow.outflow_by_dimension(self.con, "po")[0]["key"], "PO/1")

    def test_bad_dimension(self):
        with self.assertRaises(ValueError):
            outflow.outflow_by_dimension(self.con, "vendor")

    def test_kpis(self):
        self._bill(1, "B1", "2026-01-05", 100)
        self._pay(1, 1, "2026-01-07", 100)
        kpis = outflow.outflow_kpis(self.con)
        self.assertAlmostEqual(kpis["total_paid"], 100.0)
        self.assertEqual(kpis["payments"], 1)
        self.assertEqual(kpis["weeks"], 1)


if __name__ == "__main__":
    unittest.main()
