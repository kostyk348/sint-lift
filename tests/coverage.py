"""Lift coverage report on a REAL release binary (symbols stripped).

Function boundaries come from the PE exception directory (.pdata), imports from
the import directory; nothing is inferred from symbols.  Honest percentages:
what lifts, what does not, and the top reasons.
"""
import collections
import os
import re
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, ROOT)

from sintlift import lift, x86, pe as pemod  # noqa: E402

OBJDUMP = r"C:\Users\Lab\Documents\toolchains\winlibs\mingw64\bin\objdump.exe"


def disasm(path):
    p = subprocess.run([OBJDUMP, "-d", "-M", "intel", "--no-show-raw-insn", path],
                       capture_output=True, text=True)
    if p.returncode != 0:
        raise SystemExit(p.stderr)
    return p.stdout


def main(path):
    pe = pemod.PE(path)
    text = disasm(path)
    insns = x86.parse_objdump_flat(text)
    lifted, failed, _, names = lift.lift_binary(pe, text)

    total_pdata = len(pe.functions)
    lifted_insns = sum(f.n_insns for f in lifted)
    total_insns = lifted_insns + sum(f.n_insns for f in failed)
    reasons = collections.Counter()
    bad_mnems = collections.Counter()
    for f in failed:
        msg = f.error
        key = re.sub(r"0x[0-9a-f]+", "0x..", msg)
        key = re.sub(r"'[^']*'", "'..'", key)
        reasons[key[:80]] += 1
        if "unsupported instruction" in msg:
            bad_mnems[msg.split(": ")[-1].split()[0]] += 1

    print("binary:      %s" % path)
    print("format:      PE32+ image base 0x%x, %d sections" % (pe.image_base, len(pe.sections)))
    print("functions:   %d in .pdata, %d disassembled instructions" % (total_pdata, len(insns)))
    print("imports:     %d (%d IAT slots resolved)" % (len(pe.imports), len(pe.iat)))
    print("SEH frames:  %d (.pdata unwind handlers; not executed, see ARCHITECTURE)" % len(pe.unwind))
    total_fns = len(lifted) + len(failed)
    extra = len(lifted) - total_pdata
    print("lifted:      %d functions (%d in .pdata + %d discovered leaves), "
          "%d/%d instructions (%.1f%%)"
          % (len(lifted), total_pdata, extra, lifted_insns, total_insns,
             100.0 * lifted_insns / max(1, total_insns)))
    print("pdata cover: %d/%d functions (%.1f%%)"
          % (min(len(lifted), total_pdata), total_pdata,
             100.0 * min(len(lifted), total_pdata) / max(1, total_pdata)))
    print("failed:      %d functions" % len(failed))
    if bad_mnems:
        print("\ntop unsupported mnemonics:")
        for k, v in bad_mnems.most_common(12):
            print("  %4d  %s" % (v, k))
    print("\ntop failure reasons:")
    for k, v in reasons.most_common(12):
        print("  %4d  %s" % (v, k))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1] if len(sys.argv) > 1 else r"C:\Windows\System32\notepad.exe"))
