"""Which window-creating helper does charmap actually call, and what does it return?"""

import bisect
import sys

sys.path.insert(0, ".")

from sintlift import hostimports, ir, pe as pemod, vm as vmmod, x86 as x86m
from sintlift.cli import objdump_disasm

P = r"C:\Windows\System32\charmap.exe"
WINDOW_FNS = {"sub_14000CF34", "sub_14000D344", "sub_140015E38", "sub_14001BCB0",
              "sub_14000DDEC", "sub_14000E750", "sub_140011BCC", "sub_14001A318"}

pe = pemod.PE(P)
mod = ir.load(open("charmap.sx", encoding="utf-8").read())
hi = hostimports.HostImports(backend="real")
vm = vmmod.VM(mod, host=hi, pe=pe)
vm.max_steps = 400000
vm.mem[0:pe.size_of_headers] = pe.data[:pe.size_of_headers]
for s in pe.sections:
    n = min(s["rawsize"], s["vsize"] or s["rawsize"]) if s["rawsize"] else 0
    if n:
        vm.mem[s["addr"]:s["addr"] + n] = pe.data[s["rawptr"]:s["rawptr"] + n]
vm.bind_imports(pe)
vm.regs["rsp"] = vmmod.STACK_TOP - 8
vm.mem[vmmod.STACK_TOP - 0x40000:vmmod.STACK_TOP] = bytes(0x40000)

text = objdump_disasm(P)
insns = x86m.parse_objdump_flat(text, 0)
addrs = [i.addr for i in insns]


def lazy(target):
    i = bisect.bisect_left(addrs, target)
    if i >= len(addrs) or insns[i].addr != target:
        return None
    win = []
    for ins in insns[i:i + 600]:
        win.append(ins)
        if x86m.insn_kind(ins) == "ret":
            break
    try:
        from sintlift import lift as liftmod
        fn = liftmod.lift_function("sub_%X" % target, win, {"pe": pe})
        tmp = ir.load(liftmod.module_ir([fn], source="lazy", image_base=pe.image_base))
    except Exception:
        return None
    mod.funcs[fn.name] = tmp.funcs[fn.name]
    return fn.name


vm.lazy = lazy
orig = vm.call
seen = []


def call(name, args, site=None):
    r = orig(name, args) if site is None else orig(name, args, site)
    if name in WINDOW_FNS:
        seen.append((name, r & 0xFFFFFFFF))
    if "CreateWindowEx" in name:
        print(">>> ", name, "->", hex(r & 0xFFFFFFFF))
    return r


vm.call = call
try:
    vm.call("sub_14001EC70", [pe.image_base, 0, 0, 1])
except Exception as exc:
    print("stop:", str(exc)[:120])

print("steps:", vm.steps, "calls:", len(vm.calls))
print("window helpers called:", seen)
print("last calls:", [c[1].split("!")[-1] for c in vm.calls[-10:]])
