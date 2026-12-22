![Окно с результатами пяти проверок](screenshots/report.jpg)

[Скачай ZIP](https://github.com/dreddxyz/booking-ledger/archive/refs/heads/main.zip), распакуй и дважды кликни по `report.pyw`. Нужен Python 3.10+ с Tkinter. На Windows он обычно уже идёт вместе с Python.

Если двойной клик не сработал, открой терминал в папке проекта и набери `python report.pyw`.

Нажми «Проверить ещё раз» — цифры должны остаться 3, 1 и 2. Во вкладке [«Откуда цифры»](screenshots/events.jpg) можно ткнуть в любую строку и посмотреть, что пришло из файла.

Все тесты запускаются командой `python -m unittest -v`.
