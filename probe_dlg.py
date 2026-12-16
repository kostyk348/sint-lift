import sys
sys.path.insert(0, ".")
from sintlift.framework import Pipeline
p = Pipeline("C:/Windows/System32/charmap.exe", backend="real", steps=500000)
p.lift()
r = p.run(func="sub_14001EC70", pump=4)
w = p.host.win32
print("created:", getattr(w, "dlg_created", None), "initdlg:", getattr(w, "dlg_init", 0), "creations:", getattr(w, "creations", None))
lg = getattr(w, "dlg_log", [])
print("dlg msgs:", len(lg))
for rec in lg[:25]:
    print("   %s msg=%#x wp=%#x -> %#x" % rec)
