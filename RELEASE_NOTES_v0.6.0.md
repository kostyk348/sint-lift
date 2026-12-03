## v0.6.0 — косвенные вызовы, SEH-диагностика и запуск точки входа

### Косвенные вызовы (`call reg`)

- В IR появился `(:call-ind :reg)`; функция больше **не отваливается** целиком, а получает
  помеченный gap. На notepad.exe: 386/386 функций, 82 gap (раньше такие функции падали).
- VM разрешает вызов **по значению регистра**: если адрес совпадает с началом поднятой
  функции, вызов исполняется (`func_at`), иначе — внятная ошибка с адресом.
- C-эмиссия генерирует диспетчер `sl_call_addr(va, a, b, c, d)` со `switch` по адресам
  всех функций, поэтому косвенные вызовы работают и в собранном `.exe`.

### SEH

- `UNWIND_INFO` разбирается: notepad.exe — **78 кадров**.
- Ошибка в VM теперь печатает функцию, блок и **адрес SEH-обработчика**:
  `int/trap executed in sub_140002100 [block b1] ; SEH frame handler 0x140001008 (not executed)`.
- Хост-заглушки для `__C_specific_handler`, `RaiseException`, `RtlUnwindEx`.
- Обработчики по-прежнему **не исполняются** (разворачивания стека нет) — это указано в отчёте.

### `sintlift run-app` — насколько далеко заходит приложение

```
python -m sintlift run-app C:\Windows\System32\notepad.exe --steps 400000
entry:  sub_1400019C0 (0x1400019c0)
ran:    104 steps, 11 calls, 0.6 ms -> stopped
first calls: sub_140001F98 -> api-ms-win-core-sysinfo!GetSystemTimeAsFileTime -> ... -> sub_140001840
host imports hit: 6 (getcurrentprocessid, getcurrentthreadid, getsystemtimeasfiletime, ...)
stopped at: int/trap executed in sub_140002100 [block b1] ; SEH frame handler 0x140001008
```

То есть точка входа запускается, CRT-инициализация идёт, импорты вызываются, и видно
**точное место остановки** — fastfail на проверке stack cookie.

### Регрессии

```
notepad.exe: 386/386 функций, 37 193/37 193 инструкций, 82 gap, 78 SEH-кадров
корпус:      VM 896/896, IR→C 896/896
float parity (SSE/x87/switch): 14/14
smoke (doctor/demo/lift/map/app/build): 8/8 PASS
```
