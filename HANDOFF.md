# Handoff: где именно стоит charmap.exe

## Факты (проверены прогонами)

- Лифт: 680/680 функций, 32 538/32 538 инструкций, 0 отказов.
- C-эмиссия: `charmap.c` (2259 KiB) собирается `gcc -c` → `charmap.o` (588 965 байт).
- Рантайм регистрирует класс окна: `RegisterClassW(CharGridWClass) -> atom 0xc2f5`,
  wndproc `0x140013d30` (лифтнутая функция).
- Прогон (`--backend real --func sub_14001EC70`): 2867 шагов, 221 вызов, затем возврат.

## Что установлено точно

Функции, которые реально создают окна:

```
sub_14000CF34   sub_14000D344   sub_140015E38   sub_14001BCB0
```

Их вызывающие:

```
sub_14000DDEC -> sub_14000D344
sub_14000E750 -> sub_14000D344
sub_140011BCC -> sub_14000CF34, sub_14000D344
sub_14001A318 -> sub_140015E38
```

**Ни одна из этих 8 функций не вызывается** в прогоне — значит UI-путь не достигается,
и `sub_14001EC70` (то, что мы зовём «WinMain») доходит только до инициализации и чистки.

## Следующий шаг

1. Найти настоящий `WinMain`/`InitInstance`: искать функции, которые вызывают
   `sub_140011BCC` или `sub_14001A318` (это и есть создатели главного окна).
2. Проверить, вызывается ли найденный предок в цепочке от `entry (sub_140002200)`.
   Если нет — цепочка обрывается на CRT/инициализации, и разбирать нужно её.

Инструменты: `trace_charmap2.py`, `trace_window.py`, `--trace N`, `hotpatch`.

## Обновление: путь к диалогу найден и почти открыт

```
WinMain sub_14001EC70
  b5  LoadLibraryW            -> теперь 0x50000001 (шим)
  b6  RegCreateKeyExW         -> 0
  b7  InitCommonControlsEx    -> 1, затем CoCreateInstance
  b8  test [global 0x14004c490]
  b9  call sub_1400180E0 -> CreateDialogParamW   ← окно charmap
```

Найдены и исправлены две реальные ошибки бэкенда:

1. `CoCreateInstance(REFCLSID, pUnk, dwClsCtx, REFIID, void**)` — out-параметр это
   **пятый** аргумент; код писал в четвёртый (затирал IID, указатель оставался нулевым).
2. `InitCommonControlsEx` возвращал 0 (ложь) — теперь 1.

Проверено после фикса: глобальный указатель `0x14004c490` = `0x100000` (наш stub-объект),
т.е. `b8` должен уходить в `b9` и звать `CreateDialogParamW`.

Дальше: включить трассировку блоков (`vm.trace_blocks`) и убедиться, что поток идёт
b8 → b9, затем реализовать `CreateDialogParamW` (шаблон диалога — ресурс PE:
`pe` уже умеет читать `.rsrc`, нужно передать его в `user32.CreateDialogParamW`),
и то же самое в X11-бэкенде для переноса.

## Обновление 2: CreateDialogParamW и ресурсы

`sub_1400180E0` вызывает `CreateDialogParamW(rbx=hInst, rdx=id, 0, 0x14000xxxx=DLGPROC, 0)`.

Но в ресурсах charmap **нет RT_DIALOG** (типы: 2 BITMAP, 3 ICON, 14 GROUP_ICON,
16 VERSION, 24 MANIFEST + один именованный). Значит `rdx` — либо указатель на
DLGTEMPLATE в памяти (тогда нужен `CreateDialogIndirectParamW`), либо id из
другого модуля/спутника. Следующий шаг: посмотреть в `sub_1400180E0`, откуда
берётся `rdx` (какая константа/загрузка), и реализовать соответствующий вызов с
трамплином DLGPROC → лифтнутая функция.

## Обновление 3: диалог найден в MUI

Шаблон `RT_DIALOG 101` лежит **не в exe, а в спутнике** `charmap.exe.mui`
(`System32\en-US\charmap.exe.mui`, 8 диалогов: 101, 102, 13000-13003, 13011, 13012).
В exe только иконки + редирект `MUI`.

Реализовано:
- `pe.resource_dir()` / `resource(type, id)` — исправлен разбор (ключ = имя, не язык);
- `win32real`: `CreateDialogParamW` → шаблон из MUI → `CreateDialogIndirectParamW`
  с `DLGPROC`-трамплином в лифтнутую функцию; форвардеры `GetDlgItem`,
  `SetDlgItemTextW`, `Get/SetWindowLongPtrW`, `SetFocus`, `SendMessageW`.

Текущее состояние: поток доходит до `sub_1400202B0`, где делает `jmp` по нулевому
указателю (`dynamic jump to unknown address 0x0`). Следующий шаг — посмотреть,
какой обратный вызов (callback) там ожидается (вероятно, из `SetWindowLongPtrW`
/ `GetWindowLongPtrW` или из `Enum*`), и вернуть корректный указатель.
