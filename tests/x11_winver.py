"""winver.exe through the X11 backend with a stand-in libX11."""
import sys
sys.path.insert(0, ".")
from sintlift import hostimports, ir, pe as pemod, vm as vmmod
from sintlift.win32x11 import Win32X11


class FakeX11:
    def __init__(self): self.calls = []
    def XOpenDisplay(self, n): self.calls.append(("open",)); return 1
    def XDefaultRootWindow(self, d): return 1
    def XCreateSimpleWindow(self, *a): self.calls.append(("window", a[4], a[5])); return 0x42
    def XCreateGC(self, *a): return 0x7
    def XMapWindow(self, d, w): self.calls.append(("map", w)); return 1
    def XDrawString(self, d, gc, x, y, text, ln):
        self.calls.append(("text", x, y, bytes(text).decode("latin-1"))); return 1
    def XFlush(self, d): return 1
    def XDestroyWindow(self, d, w): return 1


pe = pemod.PE("C:/Windows/System32/winver.exe")
mod = ir.load(open("ir/winver.sx", encoding="utf-8").read())
fake = FakeX11()
hi = hostimports.HostImports(backend="none")
hi.win32 = Win32X11(vm=None, x11=fake)
vm = vmmod.VM(mod, host=hi, pe=pe)
vm.exe_path = "C:/Windows/System32/winver.exe"
vm.max_steps = 500000
vm.mem[0:pe.size_of_headers] = pe.data[:pe.size_of_headers]
for s in pe.sections:
    n = min(s["rawsize"], s["vsize"] or s["rawsize"]) if s["rawsize"] else 0
    if n:
        vm.mem[s["addr"]:s["addr"] + n] = pe.data[s["rawptr"]:s["rawptr"] + n]
vm.bind_imports(pe)
vm.regs["rsp"] = vmmod.STACK_TOP - 8
vm.mem[vmmod.STACK_TOP - 0x40000:vmmod.STACK_TOP] = bytes(0x40000)
vm.call("sub_1400019FC", [pe.image_base, 0, 0, 1])
kinds = [c[0] for c in fake.calls]
print("X11 calls:", kinds)
print("texts:", [c[3] for c in fake.calls if c[0] == "text"])
assert "window" in kinds and "map" in kinds
print("winver on X11: OK")
