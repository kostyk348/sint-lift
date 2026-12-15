# sint-lift

**x86-64 disassembly → S-expression IR → живое исполнение.**

Не «ещё один дизассемблер», а полный цикл реверс-инжиниринга: берёшь PE-бинарник,
получаешь читаемые S-выражения, **запускаешь их**, правишь и проверяешь наживую —
и то же самое приложение может открыть настоящее окно Windows или нарисоваться
в SVG на машине без Windows вообще.

```
objdump ──► x86.py ──► lift.py ──► IR (S-выражения) ──► vm.py ──► окно / SVG / результат
                                         │
                                         ├──► cemit.py ──► C ──► gcc ──► нативный exe
                                         └──► hotpatch.py ──► правка ──► перезапуск
```

[![Release](https://img.shields.io/github/v/release/kostyk348/sint-lift?sort=semver&color=0ea5e9)](https://github.com/kostyk348/sint-lift/releases)
[![License](https://img.shields.io/badge/license-MIT-blue)](LICENSE)
[![Python](https://img.shields.io/badge/python-3.10%2B-3776ab)](https://www.python.org/)

---

## Быстрый старт

```bash
git clone https://github.com/kostyk348/sint-lift
cd sint-lift

# 1) лифт + карта бинарника одной командой
python -m sintlift pipeline C:/Windows/System32/notepad.exe --skip-run

# 2) настоящее окно: лифтнутый WinMain открывает окно Windows и рисует в нём
python -m sintlift pipeline corpus/gui.exe --backend real --func WinMain --pump 8

# 3) без Windows вообще: тот же код рисует окно в SVG (Linux / CI / контейнер)
python -m sintlift pipeline corpus/gui.exe --backend render --func WinMain --out scene.svg

# 4) правка функции в IR и повторный запуск — без патча бинарника
python -m sintlift hotpatch --ir ir/gui.sx --func sub_1400016D0 --ret 0 --out p.sx
python -m sintlift run-app corpus/gui.exe --load-ir p.sx --backend render
```

## Что уже работает (числа, а не обещания)

| Проверка | Результат |
|---|---|
| notepad.exe (stripped) | **450** функций, **39 091 / 39 091** инструкций, 340 импортов, 78 SEH-кадров |
| charmap.exe | **680** функций (581 `.pdata` + 99 leaf), **32 538 / 32 538** инструкций, **0 отказов** |
| Корпус (14 функций) | VM **896/896**, IR→C **896/896**, `gcc -Wall -Wextra` чисто |
| SSE / x87 / switch-таблицы | **14/14** против нативного кода |
| Живое окно | `RegisterClassW` + `CreateWindowExW` + `WndProc` лифтнутого кода, текст через настоящий GDI |
| Headless-рендер | тот же WndProc → `scene.svg`, без USER32 |

Примеры: `docs/screenshot-headless.svg` (рендер без ОС) · `docs/window.png` (живое окно).

## Архитектура

| Слой | Модуль | Что делает |
|---|---|---|
| Дизасм | `x86.py` | objdump → типизированные инструкции: ALU, SSE, x87, switch, сегменты, префиксы |
| Лифт | `lift.py` | CFG, базовые блоки, x86 → S-выражения; функции вне `.pdata`; адреса блоков `:at` |
| IR | `ir.py`, `sexpr.py` | единственный source of truth; читается человеком и ИИ |
| Исполнение | `vm.py` | интерпретатор: стек, флаги, xmm, x87, `call/jmp-ind`, IAT-тандлы, ленивый лифт |
| C-эмиссия | `cemit.py` | IR → C, независимая проверка паритета |
| Рантайм | `hostimports.py` + `win32*.py` | бэкенды: `portable`, `real` (живые окна), `render` (SVG), `none` |
| Правка | `hotpatch.py` | переписать функцию в IR и перезапустить |
| Карта | `binmap.py`, `pe.py`, `pemap.py` | секции, функции, импорты, строки, граф вызовов, SEH |
| Фреймворк | `framework.py` | `Pipeline` + `Shims` — единая точка входа и плагины API |

Подробнее: [`FRAMEWORK.md`](FRAMEWORK.md).

## Переносимость (Linux)

IR не содержит ничего Windows-специфичного. Приложение общается с ОС через имена
импортов, а их реализует сменный бэкенд:

```
                     ┌─ portable  (офлайн-заглушки)
IR + VM (Python) ────┼─ real      (живой USER32/GDI через ctypes-трамплин)
                     ├─ render    (SVG без ОС — работает на любой машине)
                     ├─ x11       (Linux: libX11, окно рисуется через XDrawString)
                     └─ none      (только вычисления)
```

`--backend render` — это и есть перенос: тот же лифтнутый `WndProc` создаёт «окно»
и рисует текст в SVG, не требуя ни USER32, ни X11, ни Wayland.

## Расширение

Новый Win32-вызов — одна функция в реестре `Shims`:

```python
from sintlift.framework import Pipeline, Shims

s = Shims()

@s.register("MyApiW")
def my_api(hi, vm, args):
    hi.gwrite(vm, args[0], b"hello\x00")
    return 1

p = Pipeline("app.exe", backend="real", shims=s)
p.lift()
p.run(func="WinMain", pump=5)
```

`run()` возвращает `missing_apis` — список того, что приложение звало, а рантайм не знал.
Это готовая очередь работ для следующего шима.

## Ограничения

- Обработчики SEH разбираются и помечаются, но не исполняются (нет разворачивания стека).
- Модели потоков в VM нет: приложения, создающие UI в рабочем потоке, до окна не доходят.
- COM-объекты отдаются заглушкой с гостевой vtable (`S_OK` / `E_NOTIMPL`).
- Скорость ядра VM на Python ≈ 0.5 млн инструкций/с; Rust-ядро — следующий шаг при необходимости.

## Разработка

```bash
python tests/harness.py        # дифференциальный тест VM против нативного кода
python tests/float_parity.py   # SSE / x87 / switch
python tests/smoke.py          # 8 сквозных проверок CLI
```

Лицензия: [MIT](LICENSE) · История: [`CHANGELOG.md`](CHANGELOG.md)
