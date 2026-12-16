## v2.6.0 — charmap.exe рисует свой диалог целиком

Скриншот: `docs/charmap.png` — «Character Map» с заголовком, комбо шрифтов, сеткой 20×9
(первая ячейка выделена), кнопками Select/Copy/Help и полем «Characters to copy».

Ключевые фиксы:
- `import struct` в VM (NameError внутри WM_INITDIALOG);
- `DispatchMessageW` → настоящий USER32 (DefDlgProc, отрисовка);
- реальный HINSTANCE хоста в RegisterClass/CreateWindowEx/CreateDialogIndirectParamW
  (гостевой VA ронял USER32 AV-зондированием «модуля»);
- защита от гостевых указателей в lParam SendMessageW;
- обход ре-энтрантного EnableWindow в WM_INITDIALOG.
