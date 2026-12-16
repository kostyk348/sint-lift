import sys
sys.path.insert(0, ".")
from sintlift.framework import Pipeline
p = Pipeline("C:/Windows/System32/charmap.exe", backend="real", steps=500000)
p.lift()
r = p.run(func="sub_14001EC70", pump=4)
w = p.host.win32
lg = getattr(w, "dlg_log", [])
print("msgs:", len(lg)); print(getattr(w, "dlg_tb", "no tb"))
for k, rec in enumerate(lg):
    nm, msg, wp, res = rec
    mi = msg if isinstance(msg, int) else -1
    if mi in (0x110, 0x111, 0x112, 0x113, 0x211) or (isinstance(res, int) and res != 0) or not str(nm).startswith("sub_"):
        print(k, str(nm)[:20], rec[1:])
