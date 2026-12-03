"""Float parity: lifted SSE/x87 code in the VM vs the original machine code."""
import ctypes
import os
import struct
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, ROOT)

from sintlift import build as buildmod, ir as irmod, lift, pe as pemod, pemap, vm as vmmod, x86  # noqa: E402

BIN = os.path.join(ROOT, "corpus", "sse.exe")
IR = os.path.join(ROOT, "ir", "sse.sx")
GCC = r"C:\Users\Lab\Documents\toolchains\winlibs\mingw64\bin\gcc.exe"
OBJDUMP = r"C:\Users\Lab\Documents\toolchains\winlibs\mingw64\bin\objdump.exe"

F32 = struct.Struct("<f")
F64 = struct.Struct("<d")


def build():
    subprocess.run([GCC, "-O2", "-g", "-fno-asynchronous-unwind-tables",
                    "-fno-stack-protector", "-o", BIN,
                    os.path.join(ROOT, "corpus", "sse_main.c"),
                    os.path.join(ROOT, "corpus", "sse.c")], check=True)
    text = subprocess.run([OBJDUMP, "-d", "-M", "intel", "--no-show-raw-insn", BIN],
                          capture_output=True, text=True).stdout
    lifted, failed, funcs, order = lift.lift_module(text, base=0, ctx={"pe": pemod.PE(BIN)})
    os.makedirs(os.path.dirname(IR), exist_ok=True)
    with open(IR, "w", encoding="utf-8") as f:
        f.write(lift.module_ir(lifted, image_base=pemod.PE(BIN).image_base))
    print("lifted %d/%d functions" % (len(lifted), len(order)))
    for fail in failed:
        print("  FAILED %-18s %s" % (fail.name, fail.error))
    return IR, failed, {f.name: f.addr for f in lifted}


def vm_call(mod, pe, name, fargs, iargs=()):
    vm = vmmod.VM(mod)
    vm.max_steps = 2_000_000
    vm.mem[0:pe.size_of_headers] = pe.data[:pe.size_of_headers]
    for s in pe.sections:
        n = min(s["rawsize"], s["vsize"] or s["rawsize"]) if s["rawsize"] else 0
        if n:
            vm.mem[s["addr"]:s["addr"] + n] = pe.data[s["rawptr"]:s["rawptr"] + n]
    vm.regs["rsp"] = vmmod.STACK_TOP - 8
    vm.mem[vmmod.STACK_TOP - 0x8000:vmmod.STACK_TOP] = b"\0" * 0x8000
    for i, v in enumerate(fargs):
        bits = F32.pack(v) if isinstance(v, float) and struct.unpack("<I", F32.pack(v))[0] is not None else None
        # floats and doubles differ: choose by function table below
    return vm


def main():
    irp, failed, addrs = build()
    pe = pemod.PE(BIN)
    mod = irmod.load(open(irp, encoding="utf-8").read())
    img = pemap.MappedImage(BIN)

    def vm_run(name, f32args=(), f64args=(), iargs=()):
        vm = vmmod.VM(mod)
        vm.max_steps = 2_000_000
        vm.mem[0:pe.size_of_headers] = pe.data[:pe.size_of_headers]
        for s in pe.sections:
            n = min(s["rawsize"], s["vsize"] or s["rawsize"]) if s["rawsize"] else 0
            if n:
                vm.mem[s["addr"]:s["addr"] + n] = pe.data[s["rawptr"]:s["rawptr"] + n]
        vm.regs["rsp"] = vmmod.STACK_TOP - 8
        vm.mem[vmmod.STACK_TOP - 0x8000:vmmod.STACK_TOP] = b"\0" * 0x8000
        bits = []
        for v in f32args:
            bits.append(struct.unpack("<I", F32.pack(v))[0])
        for v in f64args:
            bits.append(struct.unpack("<Q", F64.pack(v))[0])
        for i, b in enumerate(bits[:4]):
            vm.regs["xmm%d" % i] = b
        for r, v in zip(("rcx", "rdx", "r8", "r9"), list(iargs) + [0] * 4):
            vm.set_reg(r, v)
        vm._run(mod.func(name))
        return vm

    ok = bad = 0

    def cmp(name, want, got, tol=1e-6):
        nonlocal ok, bad
        good = abs(want - got) <= tol * max(1.0, abs(want))
        ok += good
        bad += (not good)
        print("  %-14s native=%-16.8g lifted=%-16.8g %s" % (name, want, got, "ok" if good else "MISMATCH"))

    proto3f = ctypes.CFUNCTYPE(ctypes.c_float, ctypes.c_float, ctypes.c_float, ctypes.c_float)
    proto2d = ctypes.CFUNCTYPE(ctypes.c_double, ctypes.c_double, ctypes.c_double)
    proto1f = ctypes.CFUNCTYPE(ctypes.c_float, ctypes.c_float)
    proto1i = ctypes.CFUNCTYPE(ctypes.c_double, ctypes.c_int64)
    proto1d = ctypes.CFUNCTYPE(ctypes.c_float, ctypes.c_double)
    proto1i32 = ctypes.CFUNCTYPE(ctypes.c_int, ctypes.c_int)
    proto_ld = ctypes.CFUNCTYPE(ctypes.c_longdouble, ctypes.c_longdouble, ctypes.c_longdouble)

    def addr(n):
        return img.addr([s for s in pe.sections if True][0]["addr"] * 0 + 0) if False else img.base

    def fn_addr(name):
        # resolve symbol address from the symbol table we lifted
        return None

    syms = addrs
    if "f_mix" in syms:
        f = proto3f(img.addr(syms["f_mix"]))
        want = f(1.5, 2.5, 0.25)
        got = struct.unpack("<f", struct.pack("<I", vm_run("f_mix", f32args=[1.5, 2.5, 0.25]).regs["xmm0"] & 0xFFFFFFFF))[0]
        cmp("f_mix", want, got)
    if "d_mix" in syms:
        f = proto2d(img.addr(syms["d_mix"]))
        want = f(1.5, 2.0)
        got = struct.unpack("<d", struct.pack("<Q", vm_run("d_mix", f64args=[1.5, 2.0]).regs["xmm0"] & ((1 << 64) - 1)))[0]
        cmp("d_mix", want, got, 1e-12)
    if "f_to_i" in syms:
        f = proto1f(img.addr(syms["f_to_i"]))
        want = f(3.75)
        got = struct.unpack("<f", struct.pack("<I", vm_run("f_to_i", f32args=[3.75]).regs["xmm0"] & 0xFFFFFFFF))[0]
        cmp("f_to_i", want, got)
    if "i_to_d" in syms:
        f = proto1i(img.addr(syms["i_to_d"]))
        want = f(42)
        got = struct.unpack("<d", struct.pack("<Q", vm_run("i_to_d", iargs=[42]).regs["xmm0"] & ((1 << 64) - 1)))[0]
        cmp("i_to_d", want, got, 1e-12)
    if "d_to_f" in syms:
        f = proto1d(img.addr(syms["d_to_f"]))
        want = f(0.5)
        got = struct.unpack("<f", struct.pack("<I", vm_run("d_to_f", f64args=[0.5]).regs["xmm0"] & 0xFFFFFFFF))[0]
        cmp("d_to_f", want, got)
    if "dispatch" in syms:
        f = proto1i32(img.addr(syms["dispatch"]))
        for x in (0, 3, 9, 42):
            want = f(x) & 0xFFFFFFFF
            got = vm_run("dispatch", iargs=[x & 0xFFFFFFFF]).regs["rax"] & 0xFFFFFFFF
            cmp("dispatch(%d)" % x, want, got, 0)
    if "dispatch_call" in syms:
        f2 = ctypes.CFUNCTYPE(ctypes.c_int, ctypes.c_int, ctypes.c_int)(
            img.addr(syms["dispatch_call"]))
        for x, y in ((0, 7), (4, 7), (9, 7), (42, 7)):
            want = f2(x, y) & 0xFFFFFFFF
            got = vm_run("dispatch_call", iargs=[x, y]).regs["rax"] & 0xFFFFFFFF
            cmp("switch(%d,%d)" % (x, y), want, got, 0)

    if "w_ld_mix" in syms:
        f = proto2d(img.addr(syms["w_ld_mix"]))
        want = f(1.5, 2.5)
        got = struct.unpack("<d", struct.pack("<Q", vm_run("w_ld_mix", f64args=[1.5, 2.5]).regs["xmm0"] & ((1 << 64) - 1)))[0]
        cmp("w_ld_mix(x87)", want, got, 1e-9)

    img.close()
    print("\nfloat parity: %d ok, %d mismatch" % (ok, bad))
    return 0 if bad == 0 else 1


if __name__ == "__main__":
    sys.exit(main())
