## v2.2.2 — LoadLibraryW в настоящем бэкенде

charmap в `WinMain` проверяет `LoadLibraryW(...) == NULL` и при нуле уходит в выход.
В `win32real.py` этого импорта не было — добавил (`LoadLibrary*` → handle, `FreeLibrary` → 1).

```
charmap.exe: было 2502 шага / 195 вызовов -> стало 2867 шагов / 221 вызов
```
