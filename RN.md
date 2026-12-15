## v2.3.0 — реальное системное приложение на трёх платформах

`winver.exe` (29 функций, 0 отказов лифта) проходит весь цикл:

```
# Windows: настоящий диалог «Windows: сведения»
python -m sintlift pipeline C:/Windows/System32/winver.exe --backend real --func sub_1400019FC --pump 8
  LoadStringW(101) -> 'Windows'
  ShellAboutW('Windows', None)        -> диалог #32770, visible=True

# Linux/X11: тот же лифтнутый код открывает X-окно и рисует текст
tests/x11_winver.py
  X11 calls: ['open', 'window', 'map', 'text']
  texts: ['Windows']
  winver on X11: OK
```

Реализовано по ходу:
- `LoadStringW` + `RT_DIALOG` из MUI-спутника (`en-US/*.mui`);
- `ShellAboutW` в `real` (настоящий диалог) и `x11` (X-окно);
- msvcrt-вход (`__wgetmainargs`, `__set_app_type`), `GetTickCount`;
- `pe.mui_paths()`, `pe.resource_dir()` (исправлен разбор: ключ = имя, не язык).

Скриншот: `docs/winver.png`.
