import unittest

from nexus.allocate import allocate_amounts, allocate_charges


class AllocateAmountsTests(unittest.TestCase):
    def test_exact_sum(self):
        parts = allocate_amounts(100.0, [1, 1, 1])
        self.assertAlmostEqual(sum(parts), 100.0, places=6)
        self.assertEqual(parts, [33.34, 33.33, 33.33])

    def test_proportional(self):
        parts = allocate_amounts(1_000.0, [1, 2, 7])
        self.assertAlmostEqual(parts[0], 100.0)
        self.assertAlmostEqual(parts[1], 200.0)
        self.assertAlmostEqual(parts[2], 700.0)

    def test_sum_is_exact_for_awkward_totals(self):
        for total in (0.01, 0.05, 7.77, 123.456, 99_999.99):
            parts = allocate_amounts(total, [3, 5, 11, 2])
            self.assertAlmostEqual(sum(parts), round(total, 2), places=6)

    def test_zero_weights_split_equally(self):
        parts = allocate_amounts(10.0, [0, 0, 0, 0])
        self.assertAlmostEqual(sum(parts), 10.0)
        self.assertEqual(parts.count(2.5), 4)

    def test_negative_weight_rejected(self):
        with self.assertRaises(ValueError):
            allocate_amounts(10.0, [1, -1])

    def test_empty(self):
        self.assertEqual(allocate_amounts(10.0, []), [])

    def test_single_line_gets_everything(self):
        self.assertEqual(allocate_amounts(42.42, [7]), [42.42])


class AllocateChargesTests(unittest.TestCase):
    def test_each_charge_sums(self):
        charges = {"freight": 100.0, "duty": 50.0, "docs": 0.03}
        parts = allocate_charges(charges, [1, 1, 1])
        for label, amount in charges.items():
            self.assertAlmostEqual(sum(p[label] for p in parts), amount, places=6)

    def test_all_labels_present(self):
        parts = allocate_charges({"a": 1.0, "b": 2.0}, [2, 3])
        self.assertEqual([set(p) for p in parts], [{"a", "b"}, {"a", "b"}])


if __name__ == "__main__":
    unittest.main()
