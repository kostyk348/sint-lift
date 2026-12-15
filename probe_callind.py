import sys
sys.path.insert(0, ".")
from sintlift.framework import Pipeline
import sintlift.vm as vmmod

p = Pipeline("C:/Windows/System32/charmap.exe", backend="real", steps=400000)
p.lift()
orig = vmmod.VM.exec_op
ring = []


def exec_op(self, op, fn):
    if op and op[0] in ("call-ind", "jmp-ind"):
        try:
            tgt = self.rd(op[1])
        except Exception:
            tgt = -1
        ring.append((fn.name, op[0], tgt))
        if len(ring) > 40:
            ring.pop(0)
    return orig(self, op, fn)


vmmod.VM.exec_op = exec_op
r = p.run(func="sub_14001EC70")
print("stopped:", r["stopped"][:80])
for name, kind, tgt in ring[-14:]:
    print("  %-14s %-8s %#x" % (name, kind, tgt & 0xFFFFFFFFFFFFFFFF))
