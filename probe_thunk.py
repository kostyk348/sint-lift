import sys
sys.path.insert(0, ".")
from sintlift.framework import Pipeline
import sintlift.vm as vmmod

p = Pipeline("C:/Windows/System32/charmap.exe", backend="real", steps=400000)
p.lift()

orig_exec = vmmod.VM.exec_op


def exec_op(self, op, fn):
    if op and op[0] == "jmp-ind":
        tgt = self.rd(op[1])
        if tgt == 0:
            print("jmp-ind 0 in", fn.name, "op", op)
            print("   calls:", [c[1] for c in self.calls[-6:]])
            for r in ("rax", "rcx", "rdi", "rsi", "rbx", "rdx"):
                print("   %s=%#x" % (r, self.regs.get(r, 0)))
    return orig_exec(self, op, fn)


vmmod.VM.exec_op = exec_op
r = p.run(func="sub_14001EC70")
print("stopped:", r["stopped"][:120])
