"""Small tests for cleaning rules (no PostgreSQL server required)."""
import unittest
from etl import cents, key, parse_date, customers, products, orders


class CleanTest(unittest.TestCase):
    def test_messy_formats(self):
        self.assertEqual(cents("22 AZN"), 2200)
        self.assertEqual(cents("35,00"), 3500)
        self.assertEqual(key("BƏDİİ"), "bədii")
        self.assertEqual(str(parse_date("14/03/2025")), "2025-03-14")

    def test_base_data(self):
        people, p = customers()
        books, b = products()
        base, o = orders("orders_2026_08_10.csv", people, books, 0)
        self.assertEqual((len(people), len(books), len(base)), (320, 60, 2313))
        self.assertEqual(p["duplicate customer ID"], 6)
        self.assertEqual(b["empty catalog price (kept as NULL)"], 2)
        self.assertEqual(o["duplicate order ID"], 25)
        self.assertEqual(o["rejected orders"], 87)

    def test_november_updates(self):
        people, _ = customers()
        books, _ = products()
        initial, _ = orders("orders_2026_08_10.csv", people, books, 0)
        updated, issues = orders("orders_2026_11_01.csv", people, books, 1)
        self.assertEqual(len(updated), 67)
        self.assertEqual(issues["rejected orders"], 1)
        self.assertEqual(len({row[0] for row in initial + updated}), 2372)
        self.assertEqual(sum(row[0] in {r[0] for r in initial} for row in updated), 8)


if __name__ == "__main__":
    unittest.main()
