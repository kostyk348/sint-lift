"""Universal pipeline: lift -> map -> run -> patch -> verify.

One object drives the whole chain on any x86-64 PE binary:

    p = Pipeline("app.exe", backend="real")
    p.lift()                 # disasm -> S-expression IR
    p.map()                  # sections / functions / imports / call graph
    p.run(func="WinMain")    # execute lifted code against the chosen runtime
    p.patch("sub_1400016D0", 1)   # live edit of a lifted function
    p.emit_c()               # C emission of the whole IR

The runtime is a replaceable backend plus a registry of extra API shims, so new
Win32 semantics are added without touching the lifter or the VM.
"""

import bisect
import json
import os
import re
import time


class Shims:
    """Registry of API handlers: name -> f(hi, vm, args) -> int | None."""

    def __init__(self):
        self.table = {}

    def add(self, name, fn):
        self.table[name.lower()] = fn
        return self

    def register(self, *names):
        def deco(fn):
            for n in names:
                self.table[n.lower()] = fn
            return fn
        return deco

    def get(self, name):
        return self.table.get(name.lower())


class Pipeline:
    def __init__(self, binary, workdir="ir", backend="portable", steps=2_000_000,
                 shims=None, verbose=False):
        self.binary = binary
        self.workdir = workdir
        self.backend = backend
        self.steps = steps
        self.shims = shims
        self.verbose = verbose

        self.pe = None
        self.text = ""
        self.insns = []
        self.addrs = []
        self.lifted = []
        self.failed = []
        self.module = None
        self.ir_path = None
        self.vm = None
        self.host = None
        self.lift_report = None

    # ---- helpers -------------------------------------------------------
    def _sym_index(self):
        """object file symbols, so WinMain/RAW helpers keep their names"""
        return {int(a, 16): n for a, n in
                re.findall(r"^([0-9a-fA-F]+) <([^>]+)>:", self.text, re.M)}

    def _aliases(self, module):
        for addr, sym in self._sym_index().items():
            fn = module.funcs.get("sub_%X" % addr)
            if fn is not None and sym not in module.funcs:
                module.funcs[sym] = fn

    def _lazy(self, target):
        i = bisect.bisect_left(self.addrs, target)
        if i >= len(self.addrs) or self.insns[i].addr != target:
            return None
        from . import lift as liftmod, x86 as x86m
        win = []
        for ins in self.insns[i:i + 600]:
            win.append(ins)
            if x86m.insn_kind(ins) == "ret":
                break
        try:
            fn = liftmod.lift_function("sub_%X" % target, win, {"pe": self.pe})
            from . import ir as irmod
            tmp = irmod.load(liftmod.module_ir([fn], source="lazy",
                                               image_base=self.pe.image_base))
        except Exception:
            return None
        self.module.funcs[fn.name] = tmp.funcs[fn.name]
        return fn.name

    # ---- steps ---------------------------------------------------------
    def lift(self, force=False):
        from . import ir as irmod, lift as liftmod, pe as pemod
        from .cli import objdump_disasm

        self.pe = pemod.PE(self.binary)
        os.makedirs(self.workdir, exist_ok=True)
        base = os.path.splitext(os.path.basename(self.binary))[0]
        self.ir_path = os.path.join(self.workdir, base + ".sx")

        if not force and os.path.exists(self.ir_path):
            self.module = irmod.load(open(self.ir_path, encoding="utf-8").read())
            self.lift_report = {"reused": True, "functions": len(self.module.funcs),
                                "ir": self.ir_path}
            return self

        self.text = objdump_disasm(self.binary)
        from . import x86 as x86m
        self.insns = x86m.parse_objdump_flat(self.text, 0)
        self.addrs = [i.addr for i in self.insns]

        self.lifted, self.failed, _ins, _names = liftmod.lift_binary(self.pe, self.text)
        with open(self.ir_path, "w", encoding="utf-8") as fh:
            fh.write(liftmod.module_ir(self.lifted, source=base,
                                       image_base=self.pe.image_base))
        self.module = irmod.load(open(self.ir_path, encoding="utf-8").read())
        self._aliases(self.module)

        self.lift_report = {
            "functions": len(self.lifted),
            "failed": len(self.failed),
            "instructions": sum(getattr(f, "n_insns", 0) for f in self.lifted),
            "gaps": sum(len(getattr(f, "gaps", []) or []) for f in self.lifted),
            "ir": self.ir_path,
        }
        return self

    def map(self):
        from . import binmap
        data = binmap.build(self.binary)
        return data

    def run(self, func=None, args=None, pump=0.0, trace=0, scene=None):
        from . import hostimports, ir as irmod, vm as vmmod

        if self.module is None:
            self.lift()
        if not self.text:
            from .cli import objdump_disasm
            from . import x86 as x86m
            self.text = objdump_disasm(self.binary)
            self.insns = x86m.parse_objdump_flat(self.text, 0)
            self.addrs = [i.addr for i in self.insns]
            self._aliases(self.module)

        backend = self.backend
        host = hostimports.HostImports(backend=backend) if backend != "none" else None
        if host is None:
            host = hostimports.HostImports(backend="none")
            host.win32 = None
        if backend == "none" and host.win32 is not None:
            host.win32 = None
        self.host = host

        vm = vmmod.VM(self.module, host=host, pe=self.pe)
        vm.max_steps = self.steps if self.steps else 10 ** 12
        vm.mem[0:self.pe.size_of_headers] = self.pe.data[:self.pe.size_of_headers]
        for sec in self.pe.sections:
            n = min(sec["rawsize"], sec["vsize"] or sec["rawsize"]) if sec["rawsize"] else 0
            if n:
                vm.mem[sec["addr"]:sec["addr"] + n] = \
                    self.pe.data[sec["rawptr"]:sec["rawptr"] + n]
        vm.bind_imports(self.pe)
        vm.regs["rsp"] = vmmod.STACK_TOP - 8
        vm.regs["rcx"] = self.pe.image_base
        vm.mem[vmmod.STACK_TOP - 0x40000:vmmod.STACK_TOP] = bytes(0x40000)
        self.vm = vm
        try:
            vm.exe_path = self.binary
        except Exception:
            pass

        if self.insns:
            vm.lazy = self._lazy

        target = func
        if target is None:
            entry_va = self.pe.image_base + self.pe.entry_rva
            cands = [f for f in self.lifted if f.addr == entry_va]
            target = cands[-1].name if cands else next(iter(self.module.funcs))

        call_args = args if args else ([self.pe.image_base, 0, 0, 1]
                                       if func else [0, 0, 0, 0])

        t0 = time.perf_counter()
        stopped = ""
        result = 0
        stack, printed = [], [0]

        if trace:
            orig_call = vm.call

            def traced(name, a, site=None):
                stack.append(name)
                try:
                    res = orig_call(name, a) if site is None else orig_call(name, a, site)
                finally:
                    stack.pop()
                if printed[0] < trace:
                    printed[0] += 1
                    print("  %s%-30s ret=%#x" % ("  " * min(len(stack), 8),
                                                 name.split("!")[-1][:30],
                                                 res & 0xFFFFFFFF))
                return res

            vm.call = traced

        win32r = getattr(host, "win32", None)
        if pump and win32r is not None:
            # the message pump clock starts on the first GetMessage, not now:
            # lifting/init can take seconds before the window even exists
            win32r.pump_seconds = pump
            win32r.deadline = None
            win32r._pump_armed = False
            try:
                win32r.dialog_seconds = pump
            except Exception:
                pass

        try:
            result = vm.call(target, list(call_args)[:4])
        except Exception as exc:                      # guest fault / step limit
            stopped = str(exc)[:200]
        elapsed = (time.perf_counter() - t0) * 1000

        win32 = getattr(host, "win32", None)
        events = list(getattr(win32, "log", []) or []) if win32 is not None else []
        scene_path = None
        if scene and win32 is not None and hasattr(win32, "dump"):
            scene_path = win32.dump(scene)

        if pump and win32 is not None:
            win32.pump_seconds = pump

        return {
            "function": target,
            "steps": vm.steps,
            "calls": len(vm.calls),
            "result": result & 0xFFFFFFFF,
            "stopped": stopped,
            "ms": round(elapsed, 1),
            "windows": len(getattr(win32, "hwnds", {}) or {}) if win32 else 0,
            "paints": getattr(win32, "paints", 0) if win32 else 0,
            "backend_events": events[-12:],
            "missing_apis": sorted(getattr(host, "missing", {}) or {}),
            "scene": scene_path,
            "texts": list(getattr(win32, "texts", []) or []) if win32 else [],
        }

    def _pump(self, seconds):
        import ctypes
        from . import win32real as wr

        win32 = self.host.win32
        hwnd, guest = next(iter(win32.hwnds.items()))
        name = win32._guest_wndproc(self.vm, guest)
        msg = wr.wintypes.MSG()
        deadline = time.time() + seconds
        while time.time() < deadline:
            if wr.user32.GetMessageW(ctypes.byref(msg), None, 0, 0) <= 0:
                break
            if int(getattr(msg, "message", 0)) == 0x0012:
                break
            try:
                self.vm.call(name, [int(getattr(msg, "hwnd", 0) or 0),
                                    int(getattr(msg, "message", 0)),
                                    int(getattr(msg, "wParam", 0)),
                                    int(getattr(msg, "lParam", 0))])
            except Exception:
                pass

    def patch(self, func, ret):
        from . import hotpatch
        out = self.ir_path
        hotpatch.patch_file(out, func, ret, out=out)
        from . import ir as irmod
        self.module = irmod.load(open(out, encoding="utf-8").read())
        return out

    def emit_c(self, out=None):
        from . import cemit
        out = out or os.path.join(self.workdir,
                                  os.path.splitext(os.path.basename(self.binary))[0] + ".c")
        code = cemit.emit_module(self.module, self.pe)
        with open(out, "w", encoding="utf-8") as fh:
            fh.write(code)
        return out

    def report(self):
        return {
            "binary": self.binary,
            "backend": self.backend,
            "lift": self.lift_report,
            "module_functions": len(self.module.funcs) if self.module else 0,
        }
