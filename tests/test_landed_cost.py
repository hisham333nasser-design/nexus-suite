import unittest

from nexus import db, landed_cost


class LandedCostTests(unittest.TestCase):
    def setUp(self):
        self.con = db.connect(":memory:")
        c = self.con
        c.execute("INSERT INTO vendors(id, name, tax_id) VALUES (1, 'Vendor', '600111222')")
        c.execute(
            "INSERT INTO shipments(id, name, vendor_id, shipment_date, goods_value, freight, "
            "customs_duty, vat, documentation, window_charges) "
            "VALUES (1, 'SHIP/1', 1, '2026-01-01', 1000.0, 100.0, 50.0, 140.0, 10.0, 5.0)"
        )
        lines = [
            (1, 1, "A-1", 10, 5.0, 200.0, 30.0),
            (2, 1, "A-2", 10, 10.0, 300.0, 25.0),
            (3, 1, "A-3", 20, 20.0, 500.0, 20.0),
        ]
        c.executemany(
            "INSERT INTO shipment_lines(id, shipment_id, item_code, quantity, weight_kg, value, sell_price) "
            "VALUES (?, ?, ?, ?, ?, ?, ?)",
            lines,
        )

    def test_charges_fully_allocated(self):
        rows = landed_cost.landed_cost(self.con, 1)
        self.assertAlmostEqual(sum(r["charges"] for r in rows), 305.0, places=2)
        self.assertAlmostEqual(sum(r["goods"] for r in rows), 1000.0, places=2)

    def test_value_basis_is_proportional(self):
        rows = landed_cost.landed_cost(self.con, 1, basis="value")
        self.assertAlmostEqual(rows[0]["charges"], 305.0 * 0.2, places=1)
        self.assertAlmostEqual(rows[2]["charges"], 305.0 * 0.5, places=1)

    def test_quantity_basis(self):
        rows = landed_cost.landed_cost(self.con, 1, basis="quantity", include_vat=False)
        self.assertAlmostEqual(sum(r["charges"] for r in rows), 165.0, places=2)

    def test_weight_basis(self):
        rows = landed_cost.landed_cost(self.con, 1, basis="weight")
        self.assertAlmostEqual(sum(r["charges"] for r in rows), 305.0, places=2)

    def test_vat_excluded(self):
        rows = landed_cost.landed_cost(self.con, 1, include_vat=False)
        self.assertAlmostEqual(sum(r["charges"] for r in rows), 165.0, places=2)

    def test_unit_and_margin(self):
        row = landed_cost.landed_cost(self.con, 1)[0]
        self.assertAlmostEqual(row["landed_unit"], row["landed_total"] / row["quantity"], places=4)
        self.assertAlmostEqual(row["margin"], row["sell_total"] - row["landed_total"], places=2)

    def test_negative_margin_detected(self):
        # A-1: 10 units at sell 30 => 300; landed is far below, but force a loss:
        self.con.execute("UPDATE shipment_lines SET sell_price = 1.0 WHERE id = 3")
        summary = landed_cost.landed_cost_summary(self.con)
        self.assertGreaterEqual(summary["negative_margin_lines"], 1)

    def test_bad_basis(self):
        with self.assertRaises(ValueError):
            landed_cost.landed_cost(self.con, 1, basis="volume")

    def test_header_drift_is_re_split(self):
        # Line values no longer add up to the header: the header wins exactly.
        self.con.execute("UPDATE shipment_lines SET value = 111.11 WHERE id = 1")
        rows = landed_cost.landed_cost(self.con, 1)
        self.assertAlmostEqual(sum(r["goods"] for r in rows), 1000.0, places=2)

    def test_all_shipments(self):
        rows = landed_cost.landed_cost(self.con)
        self.assertEqual(len(rows), 3)


if __name__ == "__main__":
    unittest.main()
