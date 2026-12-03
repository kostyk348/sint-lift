## v0.4.1 — проверено «как у пользователя»

- `sintlift lift` сам определяет stripped PE и берёт границы функций из `.pdata`
  (раньше нужно было знать про отдельную команду `lift-pe`): `386/386 функций` на notepad.exe.
- `tests/smoke.py` — проверка всего пользовательского пути одной командой:
  `doctor`, `demo`, `lift`, `map`, `app`, `build` → **8/8 PASS**.
- Исправлено: `build --cc` отсутствовал в парсере; `build --run` передавал первый аргумент
  как имя функции (заглушка теперь получает имя явно).

```
python tests/smoke.py
[PASS] doctor / demo: vm values / demo: built exe runs / lift: 100% functions
[PASS] map: functions/imports / app: run lifted function / lift: object file
[PASS] build: runnable .exe
SMOKE: all checks passed
```
