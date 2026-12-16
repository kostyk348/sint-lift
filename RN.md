## v2.7.1 — Character Map: список шрифтов заполнен

- `realloc` в hostimports теперь копирует данные (раньше malloc): Font ComboBox
  в charmap показывает 36 шрифтов вместо одного «System».
- Выбор шрифта (CBN_SELCHANGE 0x10069) обрабатывается лифтнутым кодом.
- Следующий шаг: отрисовка глифов в сетке (TextOutW/CreateDIBitmap/BitBlt пока не вызываются).
