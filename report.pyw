"""Double-click on Windows or run python report.pyw."""

import sqlite3
import tkinter as tk
from datetime import date
from tkinter import messagebox, ttk

from checks import SAMPLE_DAY, verify


def main():
    window = tk.Tk()
    window.title("Проверка импорта заявок")
    window.resizable(False, False)
    unit = window.winfo_fpixels("1i") / 96
    frame = ttk.Frame(window, padding=round(18 * unit))
    frame.pack(fill="both", expand=True)
    date_text = date.fromisoformat(SAMPLE_DAY).strftime("%d.%m.%Y")
    ttk.Label(frame, text=f"Итоги за {date_text}  ·  Москва", font=("Segoe UI", 13, "bold")).pack(anchor="w")

    totals = ttk.Label(frame, font=("Segoe UI", 11))
    totals.pack(anchor="w", pady=(6, 16))
    columns = ("Сценарий", "Заявки", "Первые предоплаты", "Домо-ночи", "Результат")
    table = ttk.Treeview(frame, columns=columns, show="headings", height=5, selectmode="none")
    for i, (name, width) in enumerate(zip(columns, (205, 82, 155, 106, 125))):
        table.heading(name, text=name)
        table.column(name, anchor="w" if not i else "center", width=round(width * unit))
    ttk.Style().configure("Treeview", rowheight=round(28 * unit))
    table.tag_configure("first", background="#e9eef4")
    table.tag_configure("ok", foreground="#116140")
    table.tag_configure("error", foreground="#a72c1b")
    table.pack(fill="x")

    status = ttk.Label(frame)
    status.pack(anchor="w", pady=(12, 4))
    detail = ttk.Label(frame)
    detail.pack(anchor="w")
    names = {
        "first": "Первый запуск", "replay": "Повторный запуск",
        "duplicates": "Все события дважды", "reverse": "В обратном порядке",
        "shuffle": "Вперемешку",
    }
    runs = 0

    def refresh():
        nonlocal runs
        table.delete(*table.get_children())
        try:
            result = verify()
        except (ValueError, sqlite3.Error, OSError) as exc:
            totals.config(text="Не удалось загрузить события")
            status.config(text="")
            detail.config(text="")
            messagebox.showerror("Ошибка импорта", str(exc), parent=window)
            return
        runs += 1
        m = result["metrics"]
        totals.config(text=f"Уникальные заявки: {m['leads']}      Первые предоплаты: {m['prepayments']}"
                           f"      Проданные домо-ночи: {m['nights']}")
        for test in result["checks"]:
            key, counts = test["name"], test["metrics"]
            tag = ("first" if key == "first" else "ok") if test["ok"] else "error"
            verdict = {"first": "Исходный итог", "ok": "Совпало", "error": "Расхождение"}[tag]
            table.insert("", "end", tags=(tag,), values=(
                names[key], counts["leads"], counts["prepayments"], counts["nights"], verdict))
        first, replay = result["checks"][:2]
        status.config(text=f"Первый запуск: {first['received']} событий, "
                           f"{first['received'] - first['inserted']} повтора. "
                           f"Повторный запуск: новых записей — {replay['inserted']}.")
        detail.config(text="Все итоги совпали." if all(c["ok"] for c in result["checks"])
                      else "Есть расхождения. Ожидалось: 3 заявки, 1 предоплата, 2 домо-ночи.")
        count.config(text=f"Проверка № {runs}")

    controls = ttk.Frame(frame)
    controls.pack(fill="x", pady=(16, 0))
    count = ttk.Label(controls, foreground="#5c636b")
    count.pack(side="left")
    ttk.Button(controls, text="Проверить ещё раз", command=refresh, padding=(12, 5)).pack(side="right")
    refresh()
    window.mainloop()


if __name__ == "__main__":
    main()
