## v2.5.0 — GDI-слой и контролы диалога charmap

`charmap.exe` создаёт диалог «Character Map» вместе с контролами из MUI-шаблона 13011:

```
CHILD ... Static      'Ch&aracters to copy :'
CHILD ... RICHEDIT50W ''
CHILD ... Button      '&Select'
CHILD ... Button      '&Copy'
CHILD ... ComboBox    (font list)
CHILD ... Static      '&Font :'
...
```

Добавлено:
- безопасный `SendMessageW` (строки/списки);
- GDI: шрифты, перья, кисти, DC/bitmap, цвета, метрики, `FillRect`, `DrawTextW`, `GetGlyphIndicesW`;
- `EnumFontFamiliesExW` с трамплином в гостевой callback.

Остаётся: кастомный контрол `CharGridWClass` рисует пусто (не хватает `GetObjectW`, `MoveToEx/LineTo`,
`PatBlt`, `TranslateCharsetInfo`).
