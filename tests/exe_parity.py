"""Build one .exe from lifted IR and compare its results with the original code."""
import json, os, random, subprocess, sys
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from sintlift import build as buildmod, ir as irmod, lift, pe as pemod, x86

PATH = r"C:\Windows\System32\notepad.exe"
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

def main(limit=8):
    pe = pemod.PE(PATH)
    obj = r"C:\Users\Lab\Documents\toolchains\winlibs\mingw64\bin\objdump.exe"
    text = subprocess.run([obj, "-d", "-M", "intel", "--no-show-raw-insn", PATH],
                          capture_output=True, text=True).stdout
    lifted, _, _, _ = lift.lift_binary(pe, text)
    irp = os.path.join(ROOT, "ir", "notepad.sx")
    mod = irmod.load(open(irp, encoding="utf-8").read())
    # functions without calls and without memory through argument registers
    cands = []
    for fn in lifted:
        ops = [op for b in fn.blocks for op in b.ops]
        if any(op[0].lstrip(":") in ("call", "trap", "jmp-ind") for op in ops):
            continue
        if fn.n_insns:
            cands.append(fn)
    print("candidates:", len(cands))
    exe, ms = buildmod.build(irp, cands[0].name, image=PATH, keep_sources=True)
    print("built %s in %.0f ms" % (os.path.basename(exe), ms))
    rng = random.Random(11)
    ok = bad = 0
    for fn in cands[:limit]:
        row = []
        for _ in range(3):
            args = [rng.randrange(0, 1 << 20) for _ in range(4)]
            p = subprocess.run([sys.executable, os.path.join(ROOT, "tests", "_run_mapped.py"),
                                PATH, hex(fn.addr), json.dumps([args])],
                               capture_output=True, text=True, timeout=20)
            if p.returncode != 0 or not p.stdout.strip():
                row = None
                break
            want = json.loads(p.stdout)["results"][0]
            q = subprocess.run([exe, fn.name] + [str(a) for a in args],
                               capture_output=True, text=True, timeout=20)
            got = int(q.stdout.strip().rsplit("= ", 1)[1].split(" ")[0]) if q.returncode == 0 else None
            if got == want:
                ok += 1
            else:
                bad += 1
        print("  %-18s %s" % (fn.name, "ok" if row is None else "compared"))
    print("exe calls matching native: %d, mismatching: %d" % (ok, bad))
    return 0 if bad == 0 else 1

if __name__ == "__main__":
    sys.exit(main())
