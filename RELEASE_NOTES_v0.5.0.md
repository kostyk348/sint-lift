## v0.5.0 — SSE-арифметика, x87 и switch-таблицы

### Реализовано и проверено против оригинального кода

| Что | Проверка |
|---|---|
| SSE: `addss/subss/mulss/divss/sqrtss`, `addsd/subsd/mulsd/divsd`, `cvtsi2ss/sd`, `cvttss2si/sd`, `cvtss2sd/cvtsd2ss`, `ucomiss/ucomisd`, `andps/orps/xorpd` | `f_mix`, `d_mix`, `f_to_i`, `i_to_d`, `d_to_f` — совпали |
| x87: стек 8 значений, `fld/fild/fstp/fistp`, `faddp/fmulp/fsubp/fsubrp/fdivp/fdivrp`, `fadd/fmul st,st(i)`, `fxch`, `fldz/fld1/fchs/fabs/fsqrt`, `fcomip`, TBYTE (80 бит) | `w_ld_mix` (long double) — совпал: 4.35 |
| `jmp reg` (switch-диспетчер): `lea → movsxd → add → jmp` с чтением таблицы из образа; цели становятся базовыми блоками, в IR — `(:switch :rax 0x.. bN ...)` | `dispatch_call` — 4/4 значения совпали с оригиналом, включая default |
| SEH: `UNWIND_INFO` разбирается и считается | notepad.exe: **78 кадров**; обработчики не исполняются (задокументировано) |

### Числа

```
float parity (SSE + x87 + switch): 14 / 14
notepad.exe:  386/386 функций, 37 193/37 193 инструкций, 340 импортов, 78 SEH-кадров
корпус:       VM 896/896, IR→C 896/896
```

C-эмиссия новых операций тоже проверена: `build ir/sse.sx dispatch_call --image sse.exe --args 4 7`
печатает `dispatch_call(4, 7) = 7` — как оригинал.

### Ограничения, которые остались

- `call reg` (косвенный вызов через регистр) не разрешается — такие CRT-функции помечаются gap.
- Обработчики SEH не исполняются: исключение в VM не разворачивает стек.
- Точность long double в VM ограничена double (C-путь использует настоящий 80-битный `long double`).
