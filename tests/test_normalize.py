import unittest

from nexus.normalize import (
    money_equal,
    normalize_ref,
    normalize_tax_id,
    strip_arabic_marks,
)


class NormalizeRefTests(unittest.TestCase):
    def test_separators_and_case(self):
        variants = ["BILL/2026/000042", "bill-2026-42", "Bill 2026 0042", "BILL_2026_000042"]
        self.assertEqual({normalize_ref(v) for v in variants}, {"BILL202642"})

    def test_leading_zeros_per_segment(self):
        self.assertEqual(normalize_ref("INV/0026/0007"), normalize_ref("INV/26/7"))

    def test_arabic_marks_are_invisible(self):
        marked = "فاتورة\u064f\u0650/2026/12"
        plain = "فاتورة/2026/12"
        self.assertEqual(strip_arabic_marks(marked), plain)
        self.assertEqual(normalize_ref(marked), normalize_ref(plain))

    def test_empty(self):
        self.assertEqual(normalize_ref(""), "")
        self.assertEqual(normalize_ref(None), "")

    def test_internal_zero_kept(self):
        self.assertNotEqual(normalize_ref("BILL/101"), normalize_ref("BILL/11"))


class NormalizeTaxIdTests(unittest.TestCase):
    def test_digits_only(self):
        self.assertEqual(normalize_tax_id("600-123-456"), "600123456")
        self.assertEqual(normalize_tax_id("600 123 456"), "600123456")
        self.assertEqual(normalize_tax_id(""), "")


class MoneyEqualTests(unittest.TestCase):
    def test_tolerance(self):
        self.assertTrue(money_equal(100.00, 100.01))
        self.assertTrue(money_equal(100.004, 100.0))
        self.assertFalse(money_equal(100.0, 100.02))

    def test_default_tolerance_is_one_cent(self):
        self.assertTrue(money_equal(10.0, 10.009))
        self.assertFalse(money_equal(10.0, 10.02))


if __name__ == "__main__":
    unittest.main()
