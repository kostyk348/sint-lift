"""Verify the X11 backend with a stand-in libX11 (works on any host OS)."""

import sys

sys.path.insert(0, ".")

from sintlift import hostimports, ir, pe as pemod, vm as vmmod
from sintlift.win32x11 import Win32X11


class FakeX11:
    def __init__(self):
        self.calls = []

    def XOpenDisplay(self, name):
        self.calls.append(("open",))
        return 0xABCD

    def XDefaultRootWindow(self, dpy):
        return 1

    def XCreateSimpleWindow(self, dpy, root, x, y, w, h, bw, border, bg):
        self.calls.append(("window", w, h))
        return 0x42

    def XCreateGC(self, dpy, win, mask, vals):
        return 0x7

    def XMapWindow(self, dpy, win):
        self.calls.append(("map", win))
        return 1

    def XDrawString(self, dpy, gc, x, y, text, length):
        self.calls.append(("text", x, y, bytes(text).decode("latin-1")))
        return 1

    def XFlush(self, dpy):
        return 1

    def XDestroyWindow(self, dpy, win):
        return 1


def main():
    pe = pemod.PE("corpus/gui.exe")
    mod = ir.load(open("ir/gui.sx", encoding="utf-8").read())

    fake = FakeX11()
    hi = hostimports.HostImports(backend="none")
    hi.win32 = Win32X11(vm=None, x11=fake)

    vm = vmmod.VM(mod, host=hi, pe=pe)
    vm.max_steps = 2_000_000
    vm.mem[0:pe.size_of_headers] = pe.data[:pe.size_of_headers]
    for s in pe.sections:
        n = min(s["rawsize"], s["vsize"] or s["rawsize"]) if s["rawsize"] else 0
        if n:
            vm.mem[s["addr"]:s["addr"] + n] = pe.data[s["rawptr"]:s["rawptr"] + n]
    vm.bind_imports(pe)
    vm.regs["rsp"] = vmmod.STACK_TOP - 8
    vm.mem[vmmod.STACK_TOP - 0x40000:vmmod.STACK_TOP] = bytes(0x40000)

    aliases = {}
    for line in open("ir/gui.sx", encoding="utf-8").read().splitlines():
        pass
    # the IR is symbol-less here; WinMain's lifted name is resolved by address
    target = None
    for name, fn in mod.funcs.items():
        if fn.addr == 0x1400017E0:
            target = name
    if target is None:
        cands = [n for n, f in mod.funcs.items() if f.addr == 0x1400017E0]
        target = cands[0]

    vm.call(target, [pe.image_base, 0, 0, 1])

    kinds = [c[0] for c in fake.calls]
    texts = [c[3] for c in fake.calls if c[0] == "text"]
    print("X11 calls:", kinds)
    print("texts   :", texts[:4])
    assert "window" in kinds, "no X window created"
    assert "map" in kinds, "window not mapped"
    assert any("lifted Win32 window" in t for t in texts), "lifted WndProc did not draw"
    print("X11 backend: OK (%d draw calls)" % len(texts))


if __name__ == "__main__":
    main()
