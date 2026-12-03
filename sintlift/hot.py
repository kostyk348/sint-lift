"""Hot reload: rebuild the IR->C->DLL artifact while a process keeps calling it.

Two reload paths are supported, and both are honest about their latency:

  * VM path  - re-parse the IR text; no build step; used for instant re-check.
  * DLL path - emit C, `gcc -shared`, LoadLibrary a new generation, swap the
               function pointer.  Old generations stay loaded (Windows cannot
               unload a DLL that code may still be executing).

The golden results (native binary output for the same vectors) are re-checked
after every reload, so "I edited the IR" is immediately followed by
"and here is whether it still matches the original program".
"""

import ctypes
import json
import os
import subprocess
import sys
import threading
import time

from . import ir as irmod, cemit, vm as vmmod

GCC = r"C:\Users\Lab\Documents\toolchains\winlibs\mingw64\bin\gcc.exe"


class HotError(Exception):
    pass


class HotModule:
    """One IR file -> generations of DLLs, callable through ctypes."""

    def __init__(self, ir_path, workdir, gcc=GCC, keep_all=True):
        self.ir_path = os.path.abspath(ir_path)
        self.workdir = os.path.abspath(workdir)
        self.gcc = gcc
        self.keep_all = keep_all
        self.gen = 0
        self.dll = None
        self.path = None
        self.mod = None
        self.build_ms = 0.0
        self.lock = threading.Lock()
        self.calls = 0

    def rebuild(self):
        t0 = time.perf_counter()
        src = open(self.ir_path, encoding="utf-8").read()
        mod = irmod.load(src)
        csrc = cemit.emit_module(mod, export=True)
        self.gen += 1
        cpath = os.path.join(self.workdir, "gen_%03d.c" % self.gen)
        dpath = os.path.join(self.workdir, "gen_%03d.dll" % self.gen)
        with open(cpath, "w", encoding="utf-8") as f:
            f.write(csrc)
        p = subprocess.run([self.gcc, "-O2", "-shared", "-static", "-static-libgcc", "-Wall", "-Wextra",
                            "-Wno-unused-parameter", "-Wno-unused-variable",
                            "-Wno-unused-but-set-variable",
                            "-o", dpath, cpath],
                           capture_output=True, text=True)
        if p.returncode != 0:
            raise HotError("gcc failed:\n" + (p.stderr or "")[:4000])
        self.mod = mod
        self.build_ms = (time.perf_counter() - t0) * 1000
        return dpath, self.build_ms

    def load(self, dpath=None):
        dpath = dpath or self.path
        dll = ctypes.CDLL(dpath)
        dll.sl_count.restype = ctypes.c_int
        dll.sl_name.restype = ctypes.c_char_p
        dll.sl_name.argtypes = [ctypes.c_int]
        dll.sl_call.restype = ctypes.c_uint64
        dll.sl_call.argtypes = [ctypes.c_int] + [ctypes.c_uint64] * 4
        dll.sl_mem_base.restype = ctypes.POINTER(ctypes.c_ubyte)
        dll.sl_mem_reset.restype = None
        with self.lock:
            self.dll = dll
            self.path = dpath
        return dll

    def reload(self):
        dpath, ms = self.rebuild()
        self.load(dpath)
        return ms

    def index_of(self, name):
        n = self.dll.sl_count()
        for i in range(n):
            if self.dll.sl_name(i).decode() == name:
                return i
        raise HotError("no function %r in %s" % (name, self.path))

    def call(self, name, args):
        idx = self.index_of(name)
        a = list(args) + [0] * (4 - len(args))
        self.dll.sl_mem_reset()
        self.calls += 1
        return self.dll.sl_call(idx, *a) & ((1 << 64) - 1)

    def call_raw(self, idx, args):
        a = list(args) + [0] * (4 - len(args))
        self.calls += 1
        return self.dll.sl_call(idx, *a) & ((1 << 64) - 1)


class Hammer(threading.Thread):
    """Keeps calling the current generation so swaps happen under load."""

    def __init__(self, hot: HotModule, name, args, period=0.0005):
        super().__init__(daemon=True)
        self.hot = hot
        self.name_ = name
        self.args = args
        self.period = period
        self.stop_flag = threading.Event()
        self.count = 0
        self.errors = 0
        self.last = None
        self.samples = []

    def run(self):
        while not self.stop_flag.is_set():
            try:
                with self.hot.lock:
                    idx = self.hot.index_of(self.name_)
                    v = self.hot.call_raw(idx, self.args)
                self.last = v
                self.count += 1
                self.samples.append((time.perf_counter(), v))
                if len(self.samples) > 20000:
                    del self.samples[:10000]
            except Exception:
                self.errors += 1
            time.sleep(self.period)


# --- re-verification ---------------------------------------------------------

def verify_vm(mod, golden, spec, vecs, fill_array, ptr_base, ret_mask, stack_top):
    """Run every function in the freshly edited IR against golden native results."""
    ok = total = 0
    fails = []
    for fidx, (name, meta) in enumerate(spec["functions"].items()):
        if name not in mod.funcs:
            fails.append((name, "missing", None))
            total += len(vecs[name])
            continue
        fn = mod.funcs[name]
        m = vmmod.VM(mod)
        for v, args in enumerate(vecs[name]):
            m.regs = {r: 0 for r in __import__("sintlift.x86", fromlist=["x86"]).GPR64}
            m.flags = {k: 0 for k in m.flags}
            m.steps = 0
            a = list(args) + [0] * (4 - len(args))
            p = meta.get("ptr")
            if p:
                n = a[p["len_arg"]]
                fill_array(m.mem, ptr_base, a[p["arg"]], n)
                a[p["arg"]] = ptr_base
            m.regs["rsp"] = stack_top - 8
            for reg, val in zip(("rcx", "rdx", "r8", "r9"), a):
                m.set_reg(reg, val)
            try:
                m._run(fn)
                got = m.regs["rax"] & ret_mask[meta["ret"]]
            except Exception as exc:
                got = "EXC:%s" % exc
            want = golden.get("%d/%d" % (fidx, v))
            total += 1
            if got == want:
                ok += 1
            else:
                fails.append((name, got, want))
    return ok, total, fails[:5]
