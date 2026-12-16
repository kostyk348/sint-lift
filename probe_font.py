import sys
sys.path.insert(0, ".")
from sintlift.framework import Pipeline
p = Pipeline("C:/Windows/System32/charmap.exe", backend="real", steps=900000)
p.lift()
r = p.run(func="sub_14001EC70", pump=2)
w = p.host.win32
print("enum:", getattr(w, "enum_info", None))
print("sample:", getattr(w, "font_sample", None))
