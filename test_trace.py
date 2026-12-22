import unittest
from unittest.mock import patch

from checks import SAMPLE, verify
from main import read_events
from trace_events import explain_events


class EventTraceTests(unittest.TestCase):
    def test_delivery_numbers_and_duplicate_sources(self):
        rows = explain_events(verify())
        self.assertEqual([r["number"] for r in rows], list(range(1, 12)))
        self.assertTrue(all(r["title"].strip() and r["decision"].strip() for r in rows))
        repeats = {r["number"]: r["duplicate_of"] for r in rows if r["duplicate_of"] is not None}
        self.assertEqual(repeats, {2: 1, 8: 7})
        self.assertEqual(rows[1]["delta"], (0, 0, 0))
        self.assertEqual(rows[2]["delta"], (1, 0, 0))  # Same ID, different account.

    def test_only_first_payment_counts(self):
        rows = explain_events(verify())
        self.assertEqual([r["delta"] for r in rows[6:9]], [(0, 1, 2), (0, 0, 0), (0, 0, 0)])

    def test_totals_match_sql_in_both_delivery_orders_and_on_empty_day(self):
        events = list(read_events(SAMPLE))
        for reverse in (False, True):
            batch = events[::-1] if reverse else events
            for day in ("2026-12-20", "2026-12-21"):
                with self.subTest(reverse=reverse, day=day):
                    with patch("checks.read_events", return_value=batch):
                        report = verify(day)
                    rows = explain_events(report)
                    self.assertEqual(len(rows), len(batch))
                    totals = tuple(map(sum, zip(*(r["delta"] for r in rows))))
                    metrics = report["metrics"]
                    self.assertEqual(totals, (metrics["leads"], metrics["prepayments"], metrics["nights"]))
