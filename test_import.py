import random
import sqlite3
import unittest
from contextlib import closing

from main import HERE, SCHEMA, daily, import_events, read_events

DAY = "2026-12-20"
NEXT_DAY = "2026-12-21"
EVENTS = list(read_events(HERE / "events.jsonl"))


def event(kind, key):
    return next(e for e in EVENTS if e["type"] == kind and e.get("id") == key)


class ImportTests(unittest.TestCase):
    def setUp(self):
        self.db = sqlite3.connect(":memory:")
        self.addCleanup(self.db.close)
        self.db.executescript(SCHEMA)

    def test_duplicates_and_replay(self):
        for _ in range(2):
            import_events(self.db, EVENTS)
            self.assertEqual(daily(self.db, DAY), (DAY, 3, 1, 2))
            payments = self.db.execute("SELECT id FROM payments ORDER BY id")
            self.assertEqual(payments.fetchall(), [("P1",), ("P2",)])
            self.assertEqual(daily(self.db, NEXT_DAY), (NEXT_DAY, 0, 0, 0))

    def test_vk_accounts_stay_distinct(self):
        import_events(self.db, EVENTS)
        pairs = self.db.execute("""
            SELECT l.account, b.id FROM leads l JOIN bookings b
              ON (l.source, l.account, l.id) = (b.source, b.account, b.lead_id)
            WHERE l.source = 'vk' AND l.id = '42' ORDER BY l.account
        """)
        self.assertEqual(pairs.fetchall(), [("1", "B1"), ("2", "B2")])

    def test_late_visit_does_not_duplicate_form(self):
        sql = "SELECT visit_id, visited_at_msk IS NOT NULL FROM lead_visits WHERE id = 'F1'"
        import_events(self.db, [event("lead", "F1")])
        self.assertEqual(self.db.execute(sql).fetchall(), [("V1", 0)])
        self.assertEqual(daily(self.db, DAY), (DAY, 1, 0, 0))
        import_events(self.db, [event("visit", "V1")])
        self.assertEqual(self.db.execute(sql).fetchall(), [("V1", 1)])
        self.assertEqual(daily(self.db, DAY), (DAY, 1, 0, 0))

    def test_reverse_and_shuffled_delivery_one_event_per_batch(self):
        rng = random.Random(42)
        orders = [list(reversed(EVENTS))] + [rng.sample(EVENTS, len(EVENTS)) for _ in range(20)]
        for index, order in enumerate(orders):
            with self.subTest(order=index):
                with closing(sqlite3.connect(":memory:")) as db:
                    db.executescript(SCHEMA)
                    for item in order:
                        import_events(db, [item])
                    self.assertEqual(daily(db, DAY), (DAY, 3, 1, 2))

    def test_delayed_first_payment_moves_sale_back_across_moscow_midnight(self):
        p1 = dict(event("payment", "P1"), at="2026-12-20T20:59:59Z")
        p2 = dict(event("payment", "P2"), at="2026-12-20T21:00:00Z")
        import_events(self.db, [e for e in EVENTS if e["type"] != "payment"] + [p2])
        self.assertEqual(daily(self.db, NEXT_DAY), (NEXT_DAY, 0, 1, 2))
        import_events(self.db, [p1, p1])
        self.assertEqual(daily(self.db, DAY), (DAY, 3, 1, 2))
        self.assertEqual(daily(self.db, NEXT_DAY), (NEXT_DAY, 0, 0, 0))

    def test_cancellation_before_payment_excludes_sale(self):
        late = dict(event("payment", "P2"), id="P3", booking_id="B2")
        import_events(self.db, [late] + EVENTS)
        self.assertEqual(daily(self.db, DAY), (DAY, 3, 1, 2))

    def test_two_paid_bookings_with_equal_nights(self):
        second = dict(event("booking", "B1"), id="B3")
        payment = dict(event("payment", "P2"), id="P3", booking_id="B3")
        import_events(self.db, EVENTS + [second, payment])
        self.assertEqual(daily(self.db, DAY), (DAY, 3, 2, 4))

    def test_conflicting_duplicate_rolls_back_whole_batch(self):
        wrong = dict(event("payment", "P1"), booking_id="B2")
        with self.assertRaisesRegex(ValueError, "payments"):
            import_events(self.db, EVENTS + [wrong])
        self.assertEqual(daily(self.db, DAY), (DAY, 0, 0, 0))
        self.assertEqual(self.db.execute("SELECT COUNT(*) FROM payments").fetchone()[0], 0)
