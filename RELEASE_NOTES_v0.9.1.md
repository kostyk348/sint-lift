## v0.9.1 — трассировка вызовов, LoadLibrary, чистка

### Новое

- `run-app --trace N` — печатает дерево вызовов с возвращаемыми значениями:

```
    GetSystemTimeAsFileTime            ret=0x0
    GetCurrentThreadId                 ret=0x1dec
  sub_140002848                        ret=0xb8b48c37
      sub_140002CD4                    ret=0x0
```

Это ровно тот инструмент, которым ищется место отказа инициализации в чужом бинарнике.

- `LoadLibraryW/ExW/ExA`, `GetProcAddress`, `FreeLibrary` в переносимом слое:
  `charmap.exe` грузит `MSFTEDIT.DLL`, без handle он уходил в отказ.
- `InitCommonControlsEx`, `GetUserDefaultUILanguage`, `GetSystemDefaultLangID` и др. — не 0.

### Состояние запуска

```
notepad.exe: WinMain доходит до конца, fastfail устранён
charmap.exe: 3196 шагов, 298 вызовов, 93 импорта (44 различных), завершается штатно
```

Оба пока не доходят до `RegisterClassExW`/`CreateWindowExW`: их `InitInstance`
возвращает FALSE на внутренней проверке. Инструмент для поиска этой проверки теперь
встроен (`--trace`).

### Регрессии

```
корпус: VM 896/896, IR→C 896/896
float:  14/14
smoke:  8/8 PASS
```
