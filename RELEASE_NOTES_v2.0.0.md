## v2.0.0 — универсальный фреймворк: весь пайплайн одной командой

`python -m sintlift pipeline <binary> --backend real --func WinMain --pump 8`

- `sintlift/framework.py`: `Pipeline` (lift → map → run → patch → emit_c) и `Shims`
  (реестр плагинов API: новый Win32-вызов — одна функция).
- `run()` возвращает `missing_apis` — очередь шимов для конкретного приложения.
- Ограничение цикла сообщений по `--pump`: приложение крутит настоящий `GetMessageA`,
  CLI не виснет (по дедлайну уходит `WM_QUIT`).
- `FRAMEWORK.md` — карта слоёв и точки расширения.

### Проверено

```
pipeline corpus/gui.exe --backend real --func WinMain --pump 8
  lint  : 99 functions
  run   : WinMain steps=591 calls=52 -> 0x0
  window: 1 created, 2 paints      (текст рисует лифтнутый WndProc через настоящий GDI)
  missing APIs (2): __IAT_start__, __imp_DefWindowProcA

корпус: VM 896/896, IR→C 896/896
float:  14/14
```
