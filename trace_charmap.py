"""Trace charmap's WinMain call tree with return values (tail only)."""
import sys

sys.path.insert(0, ".")

from sintlift import hostimports, ir, pe as pemod, vm as vmmod

P = r"C:\Windows\System32\charmap.exe"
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

log = []
stack = []
orig = vm.call


def call(name, args, site=None):
    caller = stack[-1] if stack else "<entry>"
    stack.append(name)
    try:
        r = orig(name, args) if site is None else orig(name, args, site)
    finally:
        stack.pop()
    log.append((len(stack), caller, name.split("!")[-1], r & 0xFFFFFFFF))
    return r


vm.call = call
try:
    vm.call("sub_14001EC70", [pe.image_base, 0, 0, 1])
except Exception as exc:
    print("stop:", str(exc)[:120])

print("total calls:", len(log))
for depth, caller, name, ret in log[-30:]:
    print("%s%-26s -> %-28s ret=%s" % ("  " * min(depth, 8), caller[:26], name[:28], hex(ret)))
