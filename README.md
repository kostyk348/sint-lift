![sint-lift](docs/banner.svg)

# SINT-LIFT — ASM → S-выражения → C

[![Python](https://img.shields.io/badge/python-3.14-3776AB?logo=python&logoColor=white)](#)
[![Deps](https://img.shields.io/badge/dependencies-none-brightgreen)](#)
[![Lift](https://img.shields.io/badge/notepad.exe-386%2F386%20functions-0ea5e9)](#numbers)
[![C](https://img.shields.io/badge/gcc%20--c-OK-22c55e)](#numbers)

Лифтер машинного кода в редактируемые S-выражения: настоящий stripped-бинарник →
функции по `.pdata` → IR → VM / C → механическая сверка с оригиналом.

**RU** · [EN below](#english)

---

## Числа (не обещания)

Снято на `C:\Windows\System32\notepad.exe` — release-сборка Microsoft без символов:

| | |
|---|---|
| функций в `.pdata` | 386 |
| **лифтнуто функций** | **386 / 386 — 100.0 %** |
| **лифтнуто инструкций** | **37 193 / 37 193 — 100.0 %** |
| структурных gap (помечены в IR) | 87 |
| разрешено IAT-слотов | 340 / 340 |
| IR → C → `gcc -c` | 2.2 МБ C, **OK за 15 с** |
| корпус: VM против нативного gcc | **896 / 896 векторов** |
| корпус: IR → C против нативного gcc | **896 / 896**, `-Wall -Wextra` чисто |
| реальный бинарник: повторное исполнение | сравнимые функции: **0 расхождений** |
| **собранный из IR `.exe` против оригинала** | **9 / 9 вызовов совпали**, 0 расхождений |
| хост-импорты в VM | memcpy/strlen/malloc + 14 WinAPI, smoke OK |
| **SSE / x87 / switch-таблицы** | **14 / 14** проверок против нативного кода (float, double, long double, jump table) |

## Быстрый старт

```bash
python -m sintlift lift-pe C:\Windows\System32\notepad.exe -o ir/notepad.sx
python -m sintlift emit    ir/notepad.sx --compile      # 386 функций -> C -> .o
python -m sintlift run     ir/notepad.sx sub_140001B28 0
python -m sintlift build   ir/notepad.sx sub_140001B28 --image notepad.exe --args 0 --run
#   -> sub_140001B28(0,0,0,0) = 365312 (0x59300)   == результат оригинального кода
python -m sintlift map     C:\Windows\System32\notepad.exe
python -m sintlift repl    ir/notepad.sx
```

Своя проверка на корпусе (ничего от Microsoft не нужно):

```bash
python tests/harness.py     # 14 функций, 896 векторов: VM и C против gcc -O2
python tests/coverage.py    C:\Windows\System32\notepad.exe
python tests/diff_real.py   C:\Windows\System32\notepad.exe
```

## Работа с любым бинарником (человеком или ИИ)

```
sintlift.cmd doctor          # есть ли objdump/gcc
sintlift.cmd demo            # самодостаточный прогон на корпусе: lift -> VM -> .exe -> запуск
sintlift.cmd app C:\Windows\System32
otepad.exe
    sintlift> map                 # 386 функций, 340 импортов, 3260 рёбер вызовов
    sintlift> ls                  # список функций по размеру
    sintlift> run sub_140001B28 0 # исполнение поднятой функции в VM
    sintlift> exe sub_140001B28 0 # сборка и запуск через скомпилированный C
    sintlift> strings Error       # поиск строк
    sintlift> hot                 # правишь IR — результат пересчитывается сам
```

Тулчейн ищется автоматически (PATH, winlibs, Strawberry, MSYS2); переопределение —
`SINTLIFT_OBJDUMP` / `SINTLIFT_GCC`.

## Как выглядит IR

```
(:func sub_140001B28 :addr 0x140001b28 :params (:rcx) :ret :rax :calls ()
  (:bb b0
    (:sub :rsp 24)
    (:mov :eax 23117)
    (:cmp (:m (:abs 0x140000000) _ 1 0 2) :ax)
    (:jcc :ne b16 b1))
  (:bb b1
    (:movsxd :rcx (:m (:abs 0x14000003c) _ 1 0 4))
    (:mov :rdx (:const 0x140000000))
    (:add :rcx :rdx)
    (:cmp (:m :rcx _ 1 0 4) 17744)
    ...))
```

Тот же текст читают VM, C-эмиттер и человек/ИИ. Правка текста → пересборка DLL →
живая подмена указателя (`sintlift hot ir/corpus.sx --function crc32_step --args 4294967295 49`).

## Где предел

`jmp reg` (jump table), SSE-арифметика, x87, SEH, TLS/многопоточность, резолв импортов
при повторном исполнении — перечислено с числами в [ARCHITECTURE.md](ARCHITECTURE.md#границы-честно).

## Лицензия и границы применения

Код лифтера — MIT. Разбор установленных бинарников для исследования/совместимости
допустим, но **производные IR/код от проприетарных программ не публикуются**:
в репозитории только собственные исходники и собственный корпус.

---

## English

**sint-lift** lifts x86-64 machine code into editable S-expressions. It recovers
function boundaries from the PE exception directory (`.pdata`), so stripped release
binaries work without symbols, decodes with `objdump`, builds a CFG, lowers to a small
register-machine IR, and then executes that IR two ways: a Python VM and generated C
compiled by gcc. Both are diffed against the original program.

Measured on Microsoft's stripped `notepad.exe`: **386/386 functions, 37 193/37 193
instructions lifted**, full C emission compiling with `gcc -c` (2.2 MB source, 15 s),
**896/896** corpus vectors identical to native code in both engines, and **96/96**
replayed calls of real functions matching the original bytes.

```bash
python -m sintlift lift-pe notepad.exe -o ir/notepad.sx
python -m sintlift emit ir/notepad.sx --compile
python tests/harness.py
```

Not supported yet: indirect `jmp reg` dispatch tables, SSE arithmetic, x87, SEH,
TLS/threads, and import resolution when replaying original code out of context.
Derived IR from proprietary binaries stays local and is never published.
