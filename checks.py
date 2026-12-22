"""Run independent delivery scenarios against the same importer as the CLI."""

import random
import sqlite3
from contextlib import closing
from datetime import datetime

from ledger import snapshot
from main import HERE, MSK, SCHEMA, import_events, read_events

SAMPLE = HERE / "events.jsonl"
SAMPLE_DAY = "2026-12-20"
EXPECTED = {"leads": 3, "prepayments": 1, "nights": 2}


def capture(db, events, day):
    inserted = import_events(db, events)
    state = snapshot(db, day)
    return state, inserted


def verify(day=SAMPLE_DAY, path=SAMPLE):
    events = list(read_events(path))
    with closing(sqlite3.connect(":memory:")) as db:
        db.executescript(SCHEMA)
        original, receipts = capture(db, events, day)
        replay, again = capture(db, events, day)

    baseline = original["metrics"]
    # The canonical fixture has an independent expected answer. For other
    # batches only compare the replay and the permutations to the first run.
    sample = path == SAMPLE and day == SAMPLE_DAY
    expected = EXPECTED if sample else baseline

    def result(name, state, flags):
        return {
            "name": name, "metrics": state["metrics"],
            "received": len(flags), "inserted": sum(flags),
            "ok": state == original and state["metrics"] == expected
                  and (name != "replay" or not any(flags)),
        }

    checks = [result("first", original, receipts), result("replay", replay, again)]
    mixed = list(events)
    random.Random(42).shuffle(mixed)
    for name, sequence in (("duplicates", events + events), ("reverse", events[::-1]),
                           ("shuffle", mixed)):
        with closing(sqlite3.connect(":memory:")) as db:
            db.executescript(SCHEMA)
            state, flags = capture(db, sequence, day)
            checks.append(result(name, state, flags))

    return {
        **original, "checks": checks, "expected": expected, "sample": sample,
        "verified_at": datetime.now(MSK).isoformat(timespec="seconds"),
        "events": [dict(event, inserted=flag) for event, flag in zip(events, receipts)],
    }
