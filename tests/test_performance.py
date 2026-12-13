"""Performance smoke test: catches accidental O(n^2) regressions.

Bounds are deliberately generous so the test is stable on slow CI runners.
"""

import time
import unittest

from nexus import db, eta_match, landed_cost, outflow, synth


class PerformanceTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.con = db.connect(":memory:")
        cls.counts = synth.generate(cls.con, seed=11, bills=2_000)

    @classmethod
    def tearDownClass(cls):
        cls.con.close()

    def test_reconcile_under_bound(self):
        t0 = time.perf_counter()
        out = eta_match.reconcile(self.con)
        elapsed = time.perf_counter() - t0
        self.assertGreater(out["bills"], 1_000)
        self.assertLess(elapsed, 5.0, f"reconcile took {elapsed:.2f}s")

    def test_outflow_under_bound(self):
        t0 = time.perf_counter()
        outflow.weekly_outflow(self.con)
        for dim in ("project", "cost_center", "client", "po"):
            outflow.outflow_by_dimension(self.con, dim)
        elapsed = time.perf_counter() - t0
        self.assertLess(elapsed, 5.0, f"outflow took {elapsed:.2f}s")

    def test_landed_cost_under_bound(self):
        t0 = time.perf_counter()
        landed_cost.landed_cost(self.con)
        elapsed = time.perf_counter() - t0
        self.assertLess(elapsed, 5.0, f"landed cost took {elapsed:.2f}s")

    def test_generated_workspace_is_non_empty(self):
        for table in ("bills", "bill_lines", "eta_invoices", "payments", "shipment_lines"):
            self.assertGreater(self.counts[table], 0, table)


if __name__ == "__main__":
    unittest.main()
