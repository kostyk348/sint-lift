## v2.7.0 — клики доходят до лифтнутого кода

`charmap.exe`: полный путь событий мыши/команд теперь работает.

```
post BM_CLICK to Select button (id 0x67)
  -> guest WndProc / dialog proc: WM_COMMAND wp=0x67 -> 0
  -> subsequent WM_COMMANDs (0xA0069, 0x40069 ...), steps 433k -> 472k
  -> ComboBox 'All' populated, controls repaint (WM_PAINT -> 1)
```

Ключевые фиксы:
- `wintypes.MSG.hWnd` (было `hwnd`) — гостевое `MSG` больше не с нулевым hwnd,
  `DispatchMessageW` доставляет сообщения окнам;
- pump: блокирующий `GetMessageW` + watchdog `PostThreadMessageW(WM_QUIT)`
  по абсолютному дедлайну (таймеры приложения больше не вешают headless-прогон);
- `_slice_function`: общие хвосты после `ret` — +11 функций charmap (691, 0 missing API);
- шимы FileFind/Locale/Resource/User32 + `_o__wtol`;
- `EnableWindow` в WM_INITDIALOG обходится (AV USER32).
