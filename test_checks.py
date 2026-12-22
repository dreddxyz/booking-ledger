import unittest

from checks import verify


class ReportTests(unittest.TestCase):
    def test_scenarios_use_real_inserts(self):
        report = verify()
        self.assertEqual(report["metrics"], {"leads": 3, "prepayments": 1, "nights": 2})
        counts = {c["name"]: (c["received"], c["inserted"]) for c in report["checks"]}
        self.assertEqual(counts, {"first": (11, 9), "replay": (11, 0), "duplicates": (22, 9),
                                  "reverse": (11, 9), "shuffle": (11, 9)})
        self.assertTrue(all(c["ok"] for c in report["checks"]))
        self.assertEqual([e["id"] for e in report["events"] if not e["inserted"]], ["42", "P1"])

    def test_explanation_matches_the_sql(self):
        a, b, form = verify()["rows"]
        self.assertEqual([a["account"], b["account"]], ["1", "2"])
        sale = a["bookings"][0]
        self.assertEqual([p["id"] for p in sale["payments"]], ["P1", "P2"])
        self.assertEqual(sale["first_at"], sale["payments"][0]["at"])
        self.assertEqual(b["bookings"][0]["status"], "cancelled")
        self.assertIsNone(b["bookings"][0]["first_at"])
        self.assertTrue(form["visited"])
        self.assertEqual(form["bookings"], [])

    def test_empty_day_is_not_a_sample(self):
        report = verify("2026-12-21")
        self.assertFalse(report["sample"])
        self.assertEqual(report["rows"], [])
        self.assertEqual(report["metrics"], {"leads": 0, "prepayments": 0, "nights": 0})
