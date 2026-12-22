"""Double-click on Windows or run python report.pyw."""

import json
import sqlite3
import tkinter as tk
from datetime import date
from tkinter import messagebox, ttk

from checks import SAMPLE, SAMPLE_DAY, verify
from trace_events import explain_events


def build_trace(parent, unit):
    """Keep the original event visible alongside the reason it did or didn't count."""
    ttk.Label(parent, text=f"Источник: {SAMPLE.name}   →   SQLite   →   сводка из daily.sql").pack(
        anchor="w", pady=(1, 8))
    columns = ("№", "МСК", "Событие", "Как учтено в сводке")
    grid = ttk.Treeview(parent, columns=columns, show="headings", height=11,
                        style="Source.Treeview", selectmode="browse")
    ttk.Style().configure("Source.Treeview", rowheight=round(23 * unit))
    for i, (name, width) in enumerate(zip(columns, (40, 62, 215, 356))):
        grid.heading(name, text=name)
        grid.column(name, anchor="center" if i < 2 else "w", width=round(width * unit))
    grid.tag_configure("repeat", foreground="#93530d", background="#fff6e6")
    grid.tag_configure("adds", foreground="#116140")
    grid.pack(fill="x")
    caption = ttk.Label(parent)
    caption.pack(anchor="w", pady=(9, 3))
    raw = tk.Text(parent, width=1, height=3, relief="solid", borderwidth=1,
                  font=("Consolas", 10), wrap="char", padx=6, pady=4, state="disabled")
    raw.pack(fill="x")
    events = {}

    def show_event(_=None):
        choice = grid.selection()
        key = choice[0] if choice else None
        caption.config(text=f"Исходные данные · строка {key}" if key else "Выберите строку")
        raw.config(state="normal")
        raw.delete("1.0", "end")
        if key in events:
            raw.insert("1.0", json.dumps(events[key], ensure_ascii=False))
        raw.config(state="disabled")

    def update(rows):
        selection = grid.selection()
        grid.delete(*grid.get_children())
        events.clear()
        for row in rows:
            key = str(row["number"])
            events[key] = row["event"]
            tag = "repeat" if row["duplicate_of"] else "adds" if any(row["delta"]) else "other"
            grid.insert("", "end", iid=key, tags=(tag,),
                        values=(key, row["time"], row["title"], row["decision"]))
        if rows:
            key = selection[0] if selection and selection[0] in events else "1"
            grid.selection_set(key)
            grid.focus(key)
            grid.see(key)
        show_event()

    grid.bind("<<TreeviewSelect>>", show_event)
    return update


def main():
    window = tk.Tk()
    window.title("Проверка импорта заявок")
    window.resizable(False, False)
    unit = window.winfo_fpixels("1i") / 96
    root = ttk.Frame(window, padding=round(15 * unit))
    root.pack(fill="both", expand=True)
    date_text = date.fromisoformat(SAMPLE_DAY).strftime("%d.%m.%Y")
    ttk.Label(root, text=f"Итоги за {date_text}  ·  Москва", font=("Segoe UI", 13, "bold")).pack(anchor="w")

    totals = ttk.Label(root, font=("Segoe UI", 11))
    totals.pack(anchor="w", pady=(6, 12))
    tabs = ttk.Notebook(root)
    tabs.pack(fill="both", expand=True)
    frame = ttk.Frame(tabs, padding=10)
    trace = ttk.Frame(tabs, padding=10)
    tabs.add(frame, text="  Сводка и проверки  ")
    tabs.add(trace, text="  Откуда цифры  ")
    update_trace = build_trace(trace, unit)

    def fit_tab(_=None):
        active = tabs.nametowidget(tabs.select())
        tabs.configure(height=active.winfo_reqheight())

    tabs.bind("<<NotebookTabChanged>>", fit_tab)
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
            rows = explain_events(result)
        except (ValueError, sqlite3.Error, OSError) as exc:
            update_trace([])
            totals.config(text="Не удалось загрузить события")
            status.config(text="")
            detail.config(text="")
            messagebox.showerror("Ошибка импорта", str(exc), parent=window)
            return
        runs += 1
        update_trace(rows)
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
        status.config(text=f"Получено событий: {first['received']}. Пропущено повторов: "
                           f"{first['received'] - first['inserted']}. "
                           f"Новых записей при повторном запуске: {replay['inserted']}.")
        traced = tuple(sum(r["delta"][i] for r in rows) for i in range(3))
        if traced != (m["leads"], m["prepayments"], m["nights"]):
            detail.config(text="Сумма по строкам расходится со сводкой SQL.")
        elif all(c["ok"] for c in result["checks"]):
            detail.config(text="Все пять проверок прошли. Сумма по строкам совпадает с итогом SQL.")
        else:
            detail.config(text="Есть расхождения. Ожидалось: 3 заявки, 1 предоплата, 2 домо-ночи.")
        count.config(text=f"Проверка № {runs}")
        window.update_idletasks()
        fit_tab()

    controls = ttk.Frame(root)
    controls.pack(fill="x", pady=(16, 0))
    count = ttk.Label(controls, foreground="#5c636b")
    count.pack(side="left")
    ttk.Button(controls, text="Проверить ещё раз", command=refresh, padding=(12, 5)).pack(side="right")
    refresh()
    window.mainloop()


if __name__ == "__main__":
    main()
