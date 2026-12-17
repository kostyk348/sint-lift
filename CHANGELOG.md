# Changelog

## v2.1.0 — headless-рендер (переносимость) и оформление
- Новый бэкенд `render`: лифтнутый `WndProc` рисует окно в SVG без USER32 — доказательство переноса на любую ОС.
- `--steps 0` снимает предел шагов.
- README переписан, добавлены `LICENSE`, `CHANGELOG`, CI, скриншот headless-рендера.

## v2.0.0 — универсальный фреймворк
- `sintlift/framework.py`: `Pipeline` (lift → map → run → patch → emit_c) и `Shims` (реестр плагинов API).
- `missing_apis` в отчёте прогона, ограниченный pump сообщений, `FRAMEWORK.md`.

## v1.0.3 — COM-заглушка, v1.0.2 — InitOnce в real-бэкенде, v1.0.0 — живое окно из лифтнутого кода
- Настоящий Win32-бэкенд: класс окна в живой USER32, ctypes-трамплин в лифтнутую функцию, GDI-рисование.
- IAT-тандлы, аргументы Win64 со стека, переиспользуемые вызовы VM, `WM_NCCREATE → 1`.

## v0.11.0 — bswap и упакованные конверсии (charmap 680/680)
## v0.10.x — трассировка вызовов, LoadLibrary, hotpatch, реестр/COM/init-once
## v0.9.0 — исправлена конвенция вызова (callee = caller_rsp − 8)
## v0.7.0–0.8.0 — функции вне `.pdata`, `_initterm`, TEB, `charmap` 0 отказов
## v0.5.0–0.6.0 — SSE, x87, switch-таблицы, `call-ind`, SEH-диагностика, `run-app`

## v2.3.0 — реальное системное приложение: winver.exe на трёх платформах
- `LoadStringW` и `RT_DIALOG` читаются из MUI-спутника (`charmap.exe.mui` / `winver.exe.mui`).
- `ShellAboutW` в `real` (настоящий диалог Windows) и в `x11` (X-окно + `XDrawString`).
- msvcrt-вход (`__wgetmainargs`, `__set_app_type`), `GetTickCount`.
- Проверено: `winver.exe` → подлинный диалог «Windows: сведения» на Windows;
  тот же лифтнутый код через X11 открывает X-окно с текстом «Windows».

## v2.4.0 — COM/WinRT-слой, charmap.exe открывает диалог
- `VM._fake_method`: stub-объекты COM отвечают `S_OK`, `QueryInterface` пишет `*ppv`,
  методы заполняют указательные аргументы свежим stub-объектом; `call-ind`/`jmp-ind`
  понимают синтетические адреса (хвостовой вызов метода).
- `RoGetActivationFactory`, HSTRING-шимы (`WindowsCreateString` и др.).
- `LoadLibraryW/A` реально загружает DLL в хост-процесс (регистрация классов
  вроде `RichEdit50W`), гостю возвращается фиктивный хендл.
- Лифтер: косвенные вызовы через память (`call [rax+8]`).
- Тест `corpus/com.c` → `test_com` возвращает 0 (успех).
- `charmap.exe`: 76105 шагов, 5475 вызовов, окно «Character Map» создано.

## v2.5.0 — GDI-слой: контролы диалога charmap созданы
- `SendMessageW` безопасно маршалит строки и списки (WM_SETTEXT/GETTEXT, CB_ADDSTRING/GETLBTEXT, LB_*).
- Реальные GDI-объекты: `CreateFontW`, `CreateFontIndirectW`, `CreatePen`, `CreateSolidBrush`,
  `SelectObject`, `CreateCompatibleDC/Bitmap`, `DeleteObject/DC`, `SetTextColor/BkColor/BkMode`,
  `GetTextMetricsW`, `GetTextExtentPoint32W`, `FillRect`, `DrawTextW`, `GetGlyphIndicesW`.
- `EnumFontFamiliesExW` с трамплином в гостевой callback (перечисление шрифтов).
- `charmap.exe`: диалог «Character Map» с 20+ контролами из MUI-шаблона.

## v2.5.1 (в работе) — диалог charmap: инициализация пошла
- `vm.py`: восстановлен `import struct` (NameError внутри `WM_INITDIALOG`).
- `DispatchMessageW` отдаётся настоящему USER32 (диалоговый менеджер, `DefDlgProc`, отрисовка).
- `RegisterClassW`/`CreateWindowEx`/`CreateDialogIndirectParamW` получают реальный HINSTANCE
  хоста: гостевой VA (`0x140000000`) заставлял USER32 зондировать «модуль» и ронять AV.
- `SendMessageW`: lParam-указатели на гостевую память не уходят в USER32 (раньше — AV).
- Pump-дедлайн стартует с первого `GetMessage`, а не до долгого лифта/инициализации.
- Диалог `charmap` теперь проходит `WM_INITDIALOG`; остаётся AV внутри USER32 при `EnableWindow`
  в этом пути — окно создаётся, контролы видны, но взаимодействие ещё не работает.

## v2.6.0 — charmap.exe: полноценный отрисованный диалог
- Ре-энтрантный `EnableWindow` внутри `WM_INITDIALOG` ронял USER32 (AV) — вызов обходится.
- Диалог рисовается целиком: заголовок, `Font` combo, сетка 20×9 (первая ячейка выделена),
  `Select`/`Copy`/`Help`, поле «Characters to copy». `WM_INITDIALOG` проходит, `WM_COMMAND` → 1.
- `docs/charmap.png` — снимок.
- Осталось: наполнить combo списком шрифтов и сетку глифами
  (`FindFirstFileW/FindNextFileW`, `GetLocaleInfoW`, `IsValidCodePage`, `lstrlenW`, `lstrcmpW`).

## v2.7.0 — клики работают: message pump и диспетчеризация
- Лифтер: `_slice_function` учитывает общие хвосты после `ret` (jcc за `ret`) —
  до-лифчены `sub_14000A87C` и `sub_140010E9C` (charmap: 691 функция, missing API = 0).
- `wintypes.MSG` поле `hWnd` (а не `hwnd`): раньше в гостевой `MSG` писался hwnd=0 —
  `DispatchMessageW` не доставлял сообщения в окна. Исправлено в GetMessage/Dispatch.
- Pump: настоящее блокирующее `GetMessageW` (сообщения ввода/других потоков приходят по
  очереди) + сторожевой поток, который по абсолютному дедлайну `pump` секунд шлёт
  `WM_QUIT` через `PostThreadMessageW` (приложение с таймерами больше не висит).
- `EnableWindow` (ре-энтрантный вызов внутри `WM_INITDIALOG`) обходится.
- Новые шимы: FindFirstFileW/FindNextFileW/FindClose, GetLocaleInfoW, GetThreadLocale,
  IsValidCodePage, lstrlenW/lstrcmpW, FindResourceW/LoadResource/SizeofResource/LockResource,
  DrawFocusRect, GetDpiForSystem, GetKeyboardLayout, GetParent, IsDialogMessageW,
  MapWindowPoints, ReleaseCapture, SystemParametersInfoW, `_o__wtol`.
- Проверено: `BM_CLICK` по кнопке Select → WM_COMMAND 0x67 в гостевой диалоговой процедуре,
  рост шагов 433k→472k, комбо заполняется, контролы перерисовываются (WM_PAINT→1).

## v2.7.1 — список шрифтов в charmap
- `hostimports`: `_o_realloc`/`realloc` теперь действительно копируют старые данные
  (раньше это был `malloc` — растущий вектор терял всё, кроме первого элемента).
- Font ComboBox заполняется: 36 шрифтов (Arial, Arial Black, Ascon …).
- `CBN_SELCHANGE` (WM_COMMAND 0x10069) доходит до гостя, сетка перерисовывается
  (movetoex/lineto/patblt удваиваются), но глифы пока не рисуются: путь отрисовки
  глифов (`TextOutW`/`CreateDIBitmap`/`BitBlt`) не вызывается.

## v2.7.2 (диагностика отрисовки глифов)
- Гридовой WndProc (`sub_140013D30`) на WM_PAINT (b38) вызывает отрисовку `sub_14001890C`
  только при `state[0x4C] != 0` (abs 5369019532); иначе сразу EndPaint.
- Этот флаг в статическом IR никем не пишется (только `sub_14001890C b20` пишет — уже внутри рисования).
- Принудительно выставил `state[76]=1` + `InvalidateRect(grid)` → `sub_14001890C` вызвался,
  но `TextOutW`/`ExtTextOutW`/`sub_14001FBB8` всё ещё не вызваны (внутри есть второй guard,
  ветки b12/b13: `test esi,esi; le ...`).
- Диагностика: `wp_hist` (WndProc × msg), счётчик `VM.call`, `probe_force.py`.

## v2.8.0 — карта функций лифтнутого бинаря (IR → CapsuleCraft)
- `funcmap.py`: из S-expr IR строит карту функций — адрес, ops, блоки, дыры, кто вызывает/кого зовёт, импорты.
- Пишет `docs/funcmap-charmap.md` (691 функция, 25 750 IR-опов, 287 импортов) и 691 капсулу
  `.capsule/functions/fn_<name>.eml` в формате CapsuleCraft (canvas_state.json: заголовок, статы,
  Calls, Called by, Imports).
- `capsule_list` через MCP CapsuleCraft видит эти капсулы; `project_overview` — модули/подсистемы.

## v2.8.1 — найдена причина пустой сетки charmap
- Сетка рисуется в `sub_14001890C`; до `b20` (`sub_14001FBB8`→`ExtTextOutW`, рисует глиф,
  ставит `state[0x4C]=1`) доходит только при `[abs 5369021592] != 0`.
- `[5369021592]` = результат `sub_14000B85C` — вызывается из диалога (b208) если
  `sub_14000B664(dlg) > 0` и `sub_1400114C0(...) != 0`.
- `sub_14000B664`: `GetDlgItem(dlg, 0x82)` → ComboBox «Character set» → `CB_GETCURSEL` → индекс
  из таблицы кодовых страниц. У нас этот ComboBox **пуст** (count=0) → возврат 0 → вся цепочка
  пропускается → глифы не рисуются.
- Корень: после выбора шрифта (CBN_SELCHANGE 0x10069) диалог не заполняет ComboBox 0x82
  (повторного `EnumFontFamiliesExW` не происходит). Дальше — разбор обработчика CBN_SELCHANGE.

## v2.8.2 — полная трасса замка глифов
- После CBN_SELCHANGE (0x10069) обработчик доходит до `sub_14001982C` → `sub_14001DE64` →
  `sub_14000B664` (GetDlgItem 0x82, CB_GETCURSEL) → `sub_140011AF8` → `sub_14000B85C`.
- `sub_14000B85C` возвращает 0, потому что `edx` (2-й аргумент) = 0 — он пришёл из
  `sub_140011AF8`, где `r8d = sub_14000B664(dlg)` = **0**: ComboBox 0x82 пуст даже после выбора шрифта
  (проверено: items=0, cur=-1 в потоке).
- Цикл замыкается: без элементов в 0x82 не строится таблица символов → глобал 0 → нет глифов.
- Кандидаты-заполнители 0x82: `sub_1400192DC` (вызов `SendDlgItemMessageW(dlg,130,339..)`),
  `sub_14001B114`, `sub_14000B520`, `sub_14000C56C`, `sub_140011830` — вызываются из
  диалоговой процедуры (b50/b52/b54/b93/b97/b143).
