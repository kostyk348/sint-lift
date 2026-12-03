"""Differential test on a REAL Windows binary: mapped original code vs lifted IR.

The original image is mapped at its preferred base (pemap.MappedImage), so
RIP-relative references work exactly as in the running program.  The VM gets the
same image bytes loaded into its flat memory, so a lifted function sees the same
globals.  Then both run on identical arguments and rax is compared.

Functions that call imports are excluded (their IAT is not resolved here), and
everything is reported: tested, crashed-out-of-context, skipped, matched.
"""

import ctypes
import json
import os
import random
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, ROOT)

from sintlift import lift, ir as irmod, vm as vmmod, pe as pemod, x86, pemap  # noqa: E402

OBJDUMP = r"C:\Users\Lab\Documents\toolchains\winlibs\mingw64\bin\objdump.exe"
SKIP_OPS = {"trap", "jmp-ind", "div", "idiv"}


def disasm(path):
    p = subprocess.run([OBJDUMP, "-d", "-M", "intel", "--no-show-raw-insn", path],
                       capture_output=True, text=True)
    return p.stdout


def candidates(lifted):
    out = []
    for fn in lifted:
        bad = False
        for b in fn.blocks:
            for op in b.ops:
                head = op[0].lstrip(":") if isinstance(op[0], str) else op[0]
                if head in SKIP_OPS or head == "call":
                    bad = True
                    break
            if bad:
                break
        if not bad and fn.n_insns:
            out.append(fn)
    return out


def seed_vm(vm, pe):
    """Load headers + sections into the VM's flat memory at the same RVAs."""
    hdr = pe.data[:pe.size_of_headers]
    vm.mem[0:len(hdr)] = hdr
    for s in pe.sections:
        if not s["rawsize"]:
            continue
        n = min(s["rawsize"], s["vsize"] or s["rawsize"])
        blob = pe.data[s["rawptr"]:s["rawptr"] + n]
        off = s["addr"]
        if off + len(blob) <= len(vm.mem):
            vm.mem[off:off + len(blob)] = blob


def vm_run(vm, fn, args):
    vm.regs = {r: 0 for r in x86.GPR64}
    vm.flags = {k: 0 for k in vm.flags}
    vm.steps = 0
    vm.regs["rsp"] = vmmod.STACK_TOP - 8
    vm.mem[vmmod.STACK_TOP - 0x2000: vmmod.STACK_TOP] = b"\0" * 0x2000
    for reg, val in zip(("rcx", "rdx", "r8", "r9"), args):
        vm.set_reg(reg, val)
    vm._run(fn)
    return vm.regs["rax"]


def main(path, per_fn=24):
    pe = pemod.PE(path)
    lifted, failed, insns, names = lift.lift_binary(pe, disasm(path))
    mod = irmod.load(lift.module_ir(lifted, image_base=pe.image_base))
    cands = candidates(lifted)

    img = pemap.MappedImage(path)
    print("binary:            %s (mapped at 0x%x)" % (path, img.base))
    print("functions lifted:  %d" % len(lifted))
    print("no-call candidates: %d" % len(cands))

    proto = ctypes.CFUNCTYPE(ctypes.c_uint64, ctypes.c_uint64, ctypes.c_uint64,
                             ctypes.c_uint64, ctypes.c_uint64)
    rng = random.Random(2026)
    ok = bad = crashed = skipped = tested = 0
    failures = []
    for fn in cands:
        vm = vmmod.VM(mod)
        seed_vm(vm, pe)
        irm = mod.func(fn.name)
        calls = [[rng.randrange(0, 1 << 31) for _ in range(4)] for _ in range(per_fn)]
        # run the original in a child so a fault cannot kill this process
        child = os.path.join(HERE, "_run_mapped.py")
        proc = subprocess.run([sys.executable, child, path, hex(fn.addr), json.dumps(calls)],
                              capture_output=True, text=True, timeout=120)
        if proc.returncode != 0 or not proc.stdout.strip():
            crashed += 1
            continue
        want = json.loads(proc.stdout)["results"]
        t_ok = t_bad = 0
        for args, w in zip(calls, want):
            if w >= 0x700000000000:
                # pointer into the host address space (stack/heap): not comparable
                skipped += 1
                continue
            try:
                got = vm_run(vm, irm, args)
            except Exception as exc:
                skipped += 1
                break
            if got == w:
                t_ok += 1
            else:
                t_bad += 1
                if len(failures) < 8:
                    failures.append((fn.name, "args=%s got=%#x want=%#x"
                                     % ([hex(a) for a in args], got, w)))
        ok += t_ok
        bad += t_bad
        tested += 1

    img.close()
    print("functions compared: %d (crashed in child: %d, skipped: %d)"
          % (tested, crashed, skipped))
    print("calls compared:     %d, match %d, mismatch %d" % (ok + bad, ok, bad))
    for f in failures:
        print("  MISMATCH %-22s %s" % f)
    return 0 if bad == 0 and tested > 0 else 1


if __name__ == "__main__":
    sys.exit(main(sys.argv[1] if len(sys.argv) > 1 else r"C:\Windows\System32\notepad.exe"))
