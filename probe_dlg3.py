import sys
sys.path.insert(0, ".")
from sintlift.framework import Pipeline
p = Pipeline("C:/Windows/System32/charmap.exe", backend="real", steps=800000)
p.lift()
r = p.run(func="sub_14001EC70", pump=4)
w = p.host.win32
lg = getattr(w, "dlg_log", [])
print("steps=%s calls=%s res=%s stopped=%r" % (r["steps"], r["calls"], r["result"], r["stopped"]))
print("windows:", len(getattr(w, "hwnds", {})), "dlg msgs:", len(lg))
from collections import Counter
c = Counter(rec[1] for rec in lg if isinstance(rec[1], int))
print("msg histogram:", [(hex(k), v) for k, v in c.most_common(12)])
for rec in lg:
    if rec[1] in (0x110, 0x111, 0x112, 0x113):
        print("  ", str(rec[0])[:16], hex(rec[1]), hex(rec[2]), "->", hex(rec[3]) if isinstance(rec[3], int) else rec[3])
