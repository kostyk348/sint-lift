## v1.0.2 — init-once в настоящем бэкенде, видимые события бэкенда

- `InitOnceBeginInitialize`/`InitOnceComplete` добавлены в **настоящий** бэкенд
  (первый вызов отдаёт `pending = TRUE`, повторный — сохранённый контекст).
  Без этого `charmap.exe` получал `FALSE` и уходил в ветку отказа.
- `run-app --backend real` печатает события бэкенда (регистрация классов,
  создание окон, init-once) — видно, где приложение останавливается.

### charmap.exe через настоящий бэкенд

```
ran: 2502 шага, 195 вызовов (было 2384/180)
RegisterClass(CharGridWClass) atom=0xc2f5 wndproc=0x140013d30
InitOnce begin -> pending=1, затем pending=0
CreateWindowEx пока не вызывается
```
