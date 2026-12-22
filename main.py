"""Import one JSONL batch and report sales for a Moscow calendar day."""

import argparse
import json
import sqlite3
from contextlib import closing
from datetime import date, datetime, timedelta, timezone
from pathlib import Path

HERE = Path(__file__).resolve().parent
MSK = timezone(timedelta(hours=3))
SCHEMA = (HERE / "schema.sql").read_text(encoding="utf-8")
DAILY = (HERE / "daily.sql").read_text(encoding="utf-8")

# Never interpolate user-supplied identifiers into SQL.
TABLES = {
    "lead": ("leads", ("source", "account", "id", "visit_id")),
    "visit": ("visits", ("id",)),
    "booking": ("bookings", ("id", "source", "account", "lead_id", "nights")),
    "payment": ("payments", ("id", "booking_id")),
    "cancellation": ("cancellations", ("booking_id",)),
}


def read_events(path):
    with path.open(encoding="utf-8-sig") as file:
        for number, line in enumerate(file, 1):
            if line.strip():
                try:
                    yield json.loads(line)
                except json.JSONDecodeError as error:
                    raise ValueError(f"{path.name}, строка {number}: {error.msg}") from error


def insert_event(db, event):
    table, fields = TABLES[event["type"]]
    at = datetime.fromisoformat(event["at"].replace("Z", "+00:00"))
    if at.tzinfo is None:
        raise ValueError("нужен часовой пояс в поле at")
    local = at.astimezone(MSK).replace(tzinfo=None).isoformat(timespec="microseconds")

    row = {}
    for key in fields:
        value = event.get(key)
        if key == "nights":
            if type(value) is not int or value < 1:
                raise ValueError("nights должно быть целым положительным числом")
        elif key == "visit_id" and value is None:
            pass
        elif not isinstance(value, str) or not value.strip():
            raise ValueError(f"нужен непустой строковый {key}")
        row[key] = value
    row["at_msk"] = local

    columns = ", ".join(row)
    params = ", ".join(f":{k}" for k in row)
    result = db.execute(
        f"INSERT INTO {table} ({columns}) VALUES ({params}) ON CONFLICT DO NOTHING", row
    )
    if result.rowcount == 0:
        # Only an exact replay is safe. IS gives NULL-safe comparisons.
        same = " AND ".join(f"{k} IS :{k}" for k in row)
        if not db.execute(f"SELECT 1 FROM {table} WHERE {same}", row).fetchone():
            raise ValueError(f"{table}: тот же ключ с другими данными")
    return result.rowcount == 1


def import_events(db, events):
    inserted = []
    with db:
        for number, event in enumerate(events, 1):
            try:
                inserted.append(insert_event(db, event))
            except (KeyError, ValueError, TypeError, AttributeError) as error:
                raise ValueError(f"Событие {number}: {error}") from error
    return inserted


def daily(db, day):
    return db.execute(DAILY, {"day": day}).fetchone()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--db", type=Path, default=Path("bookings.sqlite3"))
    parser.add_argument("--input", type=Path, default=HERE / "events.jsonl")
    parser.add_argument("--day", type=date.fromisoformat, default=date(2026, 12, 20))
    args = parser.parse_args()
    try:
        with closing(sqlite3.connect(args.db)) as db:
            db.executescript(SCHEMA)
            import_events(db, read_events(args.input))
            day, leads, payments, nights = daily(db, args.day.isoformat())
    except (OSError, sqlite3.Error, ValueError) as error:
        parser.error(str(error))
    print("day_msk     unique_leads  first_prepayments  sold_house_nights")
    print(f"{day}  {leads:12}  {payments:17}  {nights:17}")


if __name__ == "__main__":
    main()
