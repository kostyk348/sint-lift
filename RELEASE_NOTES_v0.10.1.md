## v0.10.1 — семантика реестра, COM и init-once в переносимом слое

Заглушки «вернуть 0» недостаточно: многие Win32-функции сообщают об успехе **нулём**,
но обязаны ещё и записать результат в out-параметр. Без этого приложение видит
«успех с NULL» и падает в свою ветку отказа.

Добавлено:

- `InitOnceBeginInitialize` — пишет `pending = FALSE` и `context = NULL`, возвращает TRUE
  (раньше FALSE = «инициализация не удалась»);
- `CoCreateInstance`/`CoGetClassObject` — пишут ненулевой указатель интерфейса, возвращают `S_OK`;
- реестр: `RegCreateKeyExW`/`RegOpenKeyExW` пишут валидный HKEY, `RegQueryValueExW` отдаёт
  `ERROR_FILE_NOT_FOUND` (приложение берёт умолчания), `RegSetValueExW`/`RegCloseKey` — успех;
- `LoadLibraryW/ExW` → валидный handle модуля, `GetProcAddress`, `FreeLibrary`.

### Что видно на charmap.exe

```
66 host-вызовов, RegisterClassW -> 1 (класс окна зарегистрирован)
InitCommonControlsEx -> 1, CoInitializeEx -> S_OK, LoadLibraryW(MSFTEDIT.DLL) -> handle
дальше — своя ветка отказа, CreateWindowExW не вызывается
```

### Регрессии

```
корпус: VM 896/896, IR→C 896/896   |   float: 14/14   |   smoke: 8/8 PASS
```
