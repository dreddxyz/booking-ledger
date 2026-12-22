"""Read-only drill-down for the daily sales report. All dates are Moscow time."""

import sqlite3

from main import daily


DAYS = """
SELECT substr(at_msk, 1, 10) AS day FROM leads
UNION SELECT substr(at_msk, 1, 10) FROM visits
UNION SELECT substr(at_msk, 1, 10) FROM bookings
UNION SELECT substr(at_msk, 1, 10) FROM payments
UNION SELECT substr(at_msk, 1, 10) FROM cancellations
ORDER BY day
"""

DETAILS = """
WITH relevant AS (
    SELECT source, account, id FROM leads WHERE substr(at_msk, 1, 10) = :day
    UNION
    SELECT source, account, lead_id FROM booking_history WHERE substr(first_at, 1, 10) = :day
)
SELECT r.source, r.account, r.id, l.at_msk, l.visit_id, l.visited_at_msk,
       b.id, b.nights, b.first_at, b.cancelled_at, p.id, p.at_msk
FROM relevant r
LEFT JOIN lead_visits l USING (source, account, id)
LEFT JOIN booking_history b ON (b.source, b.account, b.lead_id) = (r.source, r.account, r.id)
    AND (substr(l.at_msk, 1, 10) = :day OR substr(b.first_at, 1, 10) = :day)
LEFT JOIN payments p ON p.booking_id = b.id
ORDER BY l.at_msk IS NULL, l.at_msk, r.source, r.account, r.id,
         b.at_msk, b.id, p.at_msk, p.id
"""


def snapshot(db: sqlite3.Connection, day: str) -> dict:
    """Include new leads and the bookings sold today, even if a lead arrives late."""
    _, leads, prepayments, nights = daily(db, day)
    rows = {}
    bookings = {}
    for record in db.execute(DETAILS, {"day": day}):
        source, account, lead_id, at, visit_id, visited_at = record[:6]
        booking_id, count, first_at, cancelled_at, payment_id, paid_at = record[6:]
        key = (source, account, lead_id)
        if key not in rows:
            rows[key] = {
                "source": source, "account": account, "id": lead_id,
                "at": at[11:16] if at else "",
                "visit_id": visit_id, "visited": visited_at is not None, "bookings": [],
            }
        if booking_id is None:
            continue
        if booking_id not in bookings:
            status = "paid" if first_at else "cancelled" if cancelled_at else "pending"
            bookings[booking_id] = {
                "id": booking_id, "nights": count, "status": status,
                "first_at": first_at, "cancelled_at": cancelled_at, "payments": [],
            }
            rows[key]["bookings"].append(bookings[booking_id])
        if payment_id is not None:
            bookings[booking_id]["payments"].append({"id": payment_id, "at": paid_at})

    return {
        "day": day,
        "days": [row[0] for row in db.execute(DAYS)],
        "metrics": {"leads": leads, "prepayments": prepayments, "nights": nights},
        "rows": list(rows.values()),
    }
