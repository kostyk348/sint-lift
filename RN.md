## v2.7.2 — диагностика: где теряется отрисовка глифов

- `CharGridWndProc` (`sub_140013D30`, WM_PAINT b38) не вызывает `sub_14001890C`, пока `state[0x4C] == 0`.
- Подмена флага + `InvalidateRect` → `sub_14001890C` вызывается (сетка перерисовывается),
  но `ExtTextOutW`/`TextOutW` всё ещё не вызываются — второй guard внутри b12/b13.
- Приборы: `wp_hist` (какой WndProc, какие msg), счётчик `VM.call`, `probe_force.py`.
