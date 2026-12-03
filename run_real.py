"""Run the lifted WinMain against the real Win32 backend: a real window appears."""

import sys
import time

sys.path.insert(0, ".")

from sintlift import hostimports, ir, pe as pemod, vm as vmmod


def main(binary, ir_path, func):
    pe = pemod.PE(binary)
    mod = ir.load(open(ir_path, encoding="utf-8").read())
    hi = hostimports.HostImports(backend="real")
    vm = vmmod.VM(mod, host=hi, pe=pe)
    vm.max_steps = 5_000_000
    vm.mem[0:pe.size_of_headers] = pe.data[:pe.size_of_headers]
    for s in pe.sections:
        n = min(s["rawsize"], s["vsize"] or s["rawsize"]) if s["rawsize"] else 0
        if n:
            vm.mem[s["addr"]:s["addr"] + n] = pe.data[s["rawptr"]:s["rawptr"] + n]
    try:
        n = vm.bind_imports(pe)
        print("IAT bound: %d imports" % n)
    except Exception as exc:
        print("IAT bind failed: %s" % str(exc)[:100])
    vm.regs["rsp"] = vmmod.STACK_TOP - 8
    vm.mem[vmmod.STACK_TOP - 0x40000:vmmod.STACK_TOP] = bytes(0x40000)

    # lazy lifting for code reached only indirectly
    import bisect
    from sintlift import lift as liftmod, x86 as x86m
    from sintlift.cli import objdump_disasm
    text = objdump_disasm(binary)
    insns = x86m.parse_objdump_flat(text, 0)
    addrs = [i.addr for i in insns]

    def lazy(target):
        i = bisect.bisect_left(addrs, target)
        if i >= len(insns) or insns[i].addr != target:
            return None
        win = []
        for ins in insns[i:i + 600]:
            win.append(ins)
            if x86m.insn_kind(ins) == "ret":
                break
        try:
            fn = liftmod.lift_function("sub_%X" % target, win, {"pe": pe})
            tmp = ir.load(liftmod.module_ir([fn], source="lazy", image_base=pe.image_base))
        except Exception:
            return None
        mod.funcs[fn.name] = tmp.funcs[fn.name]
        return fn.name

    vm.lazy = lazy

    # symbol aliases so the runner can name functions like WinMain
    import re
    for line in text.splitlines():
        m = re.match(r"^([0-9a-fA-F]+) <([^>]+)>:", line)
        if m:
            key = "sub_%X" % int(m.group(1), 16)
            fn = mod.funcs.get(key)
            if fn is not None and m.group(2) not in mod.funcs:
                mod.funcs[m.group(2)] = fn

    t0 = time.time()
    try:
        res = vm.call(func, [pe.image_base, 0, 0, 1])
        print("result: %#x" % (res & 0xFFFFFFFF))
    except Exception as exc:
        print("stopped: %s" % str(exc)[:160])
    print("steps: %d, calls: %d, %.1f ms" % (vm.steps, len(vm.calls), (time.time() - t0) * 1000))
    for line in hi.win32.log:
        print("  " + line)
    print("paints observed by the backend: %d" % hi.win32.paints)

    # keep the real window alive and let the lifted WndProc paint it
    if hi.win32.hwnds:
        import ctypes
        from sintlift import win32real as wr
        hwnd, guest = next(iter(hi.win32.hwnds.items()))
        name = hi.win32._guest_wndproc(vm, guest)
        print("pumping messages for hwnd %#x -> %s" % (hwnd, name))
        msg = wr.wintypes.MSG()
        deadline = time.time() + 12
        while time.time() < deadline:
            if wr.user32.GetMessageW(ctypes.byref(msg), None, 0, 0) <= 0:
                break
            if getattr(msg, "message", 0) == 0x0012:
                break
            try:
                vm.call(name, [int(getattr(msg, "hwnd", 0) or 0),
                               int(getattr(msg, "message", 0)),
                               int(getattr(msg, "wParam", 0)),
                               int(getattr(msg, "lParam", 0))])
            except Exception as exc:
                print("  dispatch fault: %s" % str(exc)[:110])
        print("paints after pump: %d" % hi.win32.paints)


if __name__ == "__main__":
    main(sys.argv[1], sys.argv[2], sys.argv[3])
