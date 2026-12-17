## v2.8.1 — найдена причина пустой сетки charmap

Цепочка: `WM_PAINT` → `sub_14001890C` → (`[5369021592] != 0`?) → `b20` → `ExtTextOutW`.
`[5369021592]` = `sub_14000B85C(...)` ← диалог `b208` ← `sub_14000B664(dlg)` ←
`GetDlgItem(dlg, 0x82)` (ComboBox «Character set») `CB_GETCURSEL`.

ComboBox 0x82 пуст (0 элементов, `cur=-1`) → `sub_14000B664` возвращает 0 → `sub_14000B85C`
не вызывается → глобал 0 → глифы не рисуются.

Следующий шаг: почему после выбора шрифта (`CBN_SELCHANGE 0x10069`) не заполняется
ComboBox «Character set» (повторного `EnumFontFamiliesExW` нет).
