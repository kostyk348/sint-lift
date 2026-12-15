## v2.4.0 — COM/WinRT слой: charmap.exe открывает окно

```
python -m sintlift pipeline C:/Windows/System32/charmap.exe --backend real --func sub_14001EC70 --pump 12
  run   : steps=76105 calls=5475 -> 0x1
  window: 4 created, 1 paints
  окно:  #32770 "Character Map"  (docs/charmap.png)
```

Что добавлено:
- COM-заглушки: `S_OK`, `QueryInterface -> *ppv`, заполнение out-параметров, хвостовые вызовы в методы;
- WinRT: `RoGetActivationFactory`, HSTRING;
- `LoadLibraryW` грузит DLL по-настоящему (классы `RichEdit50W`);
- лифтер: косвенные вызовы через память;
- `tests/com_test` — `test_com` теперь 0 (успех).
