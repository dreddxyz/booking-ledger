"""Explain the contribution of each delivery using the actual SQL result."""

from datetime import datetime

from main import MSK


def source(event):
    return {"vk": "ВК, кабинет " + event["account"], "web": "Сайт"}.get(
        event["source"], event["source"] + " / " + event["account"]
    )


def explain_events(report):
    """Match original deliveries to the finalized day, not the arrival order."""
    bookings = {b["id"]: b for row in report["rows"] for b in row["bookings"]}
    forms = {r["visit_id"]: r["id"] for r in report["rows"] if r["visited"]}
    first_seen = {}
    rows = []
    for number, item in enumerate(report["events"], 1):
        event = {k: v for k, v in item.items() if k != "inserted"}
        kind = event["type"]
        key = event.get("id") if kind != "cancellation" else event["booking_id"]
        stamp = datetime.fromisoformat(event["at"].replace("Z", "+00:00")).astimezone(MSK)
        today = stamp.date().isoformat() == report["day"]
        identity = (kind, key)
        delta = (0, 0, 0)
        if kind == "lead":
            identity += (event["source"], event["account"])
            title = f"{source(event)} · заявка {key}"
            reason = "+1 заявка" if today else "Заявка за другой день"
            if event.get("visit_id"):
                reason += " · форма с визитом " + event["visit_id"]
            delta = (int(today), 0, 0)
        elif kind == "visit":
            title = f"Визит {key}"
            reason = f"Связан с формой {forms[key]}" if key in forms else "Визит без формы за день"
        elif kind == "booking":
            title = f"Бронь {key} · заявка " + event["lead_id"]
            reason = f"{source(event)} · продажа только после оплаты"
        elif kind == "cancellation":
            title = f"Отмена брони {key}"
            booking = bookings.get(key)
            reason = "Отмена после продажи" if booking and booking["first_at"] else "До оплаты · продажи нет"
        else:
            title = f"Платёж {key} · бронь " + event["booking_id"]
            booking = bookings.get(event["booking_id"])
            if not today:
                reason = "Платёж за другой день"
            elif not booking:
                reason = "В сводке дня нет соответствующей продажи"
            elif not booking["first_at"]:
                reason = "Бронь отменена до оплаты"
            elif booking["payments"][0]["id"] != key:
                reason = "Доплата · второй продажи нет"
            else:
                delta = (0, 1, booking["nights"])
                reason = f"+1 предоплата · домо-ночи: +{booking['nights']}"

        original = first_seen.setdefault(identity, number)
        duplicate_of = None if item["inserted"] else original
        if duplicate_of is not None:
            reason = f"Повтор строки {duplicate_of} · пропущен"
            delta = (0, 0, 0)
        rows.append(dict(number=number, time=stamp.strftime("%H:%M"), title=title,
                         decision=reason, delta=delta, duplicate_of=duplicate_of, event=event))
    return rows
