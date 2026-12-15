## v2.2.0 — Linux/X11 бэкенд: то же приложение открывает окно на Linux

`win32x11.py` отвечает на те же имена (`RegisterClass*`, `CreateWindowEx*`,
`TextOutA`, `BeginPaint/EndPaint`), но вызывает `libX11` (`XOpenDisplay`,
`XCreateSimpleWindow`, `XMapWindow`, `XDrawString`, `XFlush`). IR и VM не меняются —
меняется только рантайм-бэкенд.

```
python -m sintlift pipeline corpus/gui.exe --backend x11 --func WinMain
```

Проверка логики на любой ОС (подставная libX11, `tests/x11_backend.py`):

```
X11 calls: ['open', 'window', 'map', 'text', 'text', ...]
texts   : ['sint-lift: lifted Win32 window', 'this text is drawn by lifted code', ...]
X11 backend: OK (6 draw calls)
```

Итого четыре бэкенда: `portable` (офлайн), `real` (живой USER32 на Windows),
`x11` (Linux), `render` (SVG без ОС). CI прогоняет X11-тест на ubuntu-раннере.
