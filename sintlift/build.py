"""Build a runnable .exe from lifted IR (M1: the disassembled app runs natively).

Pipeline: IR text -> C (cemit) -> + generated host stub -> gcc -> .exe

The host stub embeds the original image bytes (headers + sections) into the
executable and copies them into the generated module's flat memory before the
call, so globals/RIP-relative data are readable exactly as in the original
process.  Arguments are passed through the generated dispatch API.

Usage:
    python -m sintlift build ir/notepad.sx sub_140001B28 --image notepad.exe --args 0
"""

import ctypes
import os
import struct
import subprocess
import sys

from . import cemit, ir as irmod, pe as pemod

GCC = r"C:\Users\Lab\Documents\toolchains\winlibs\mingw64\bin\gcc.exe"

STUB_T = r'''/* generated host stub for a lifted module */
#include <stdint.h>
#include <stdio.h>
#include <string.h>
#include <stdlib.h>

extern uint64_t sl_call(int i, uint64_t a, uint64_t b, uint64_t c, uint64_t d);
extern unsigned char *sl_mem_base(void);
extern unsigned sl_mem_size(void);
extern int sl_count(void);
extern const char *sl_name(int i);

static const unsigned char IMAGE[%IMAGE_SIZE%] = {
%IMAGE_BYTES%
};

static int index_of(const char *name) {
  for (int i = 0; i < sl_count(); i++)
    if (strcmp(sl_name(i), name) == 0) return i;
  return -1;
}

int main(int argc, char **argv) {
  const char *entry = argc > 1 ? argv[1] : "%ENTRY%";
  memcpy(sl_mem_base(), IMAGE, sizeof IMAGE);
  int idx = index_of(entry);
  if (idx < 0) { fprintf(stderr, "no such function: %%s\n", entry); return 2; }
  uint64_t a[4] = {%ARG0%ull, %ARG1%ull, %ARG2%ull, %ARG3%ull};
  for (int i = 0; i < 4; i++)
    if (i + 2 < argc) a[i] = strtoull(argv[i + 2], 0, 0);
  uint64_t r = sl_call(idx, a[0], a[1], a[2], a[3]);
  printf("%%s(%%llu, %%llu, %%llu, %%llu) = %%llu (0x%%llx)\n",
         entry, (unsigned long long)a[0], (unsigned long long)a[1],
         (unsigned long long)a[2], (unsigned long long)a[3],
         (unsigned long long)r, (unsigned long long)r);
  return 0;
}
'''
STUB = STUB_T.replace('%%', '%')


def image_blob(path):
    """Headers + sections laid out at their RVAs (size_of_image bytes)."""
    pe = pemod.PE(path)
    blob = bytearray(pe.size_of_image)
    blob[0:pe.size_of_headers] = pe.data[:pe.size_of_headers]
    for s in pe.sections:
        if not s["rawsize"]:
            continue
        n = min(s["rawsize"], s["vsize"] or s["rawsize"])
        blob[s["addr"]:s["addr"] + n] = pe.data[s["rawptr"]:s["rawptr"] + n]
    return bytes(blob)


def _c_array(data, per_line=24):
    lines = []
    for i in range(0, len(data), per_line):
        chunk = data[i:i + per_line]
        lines.append("  " + ",".join("0x%02x" % b for b in chunk) + ",")
    return "\n".join(lines)


def build(ir_path, entry, out_exe=None, image=None, args=(0, 0, 0, 0),
          cc=GCC, keep_sources=False):
    mod = irmod.load(open(ir_path, encoding="utf-8").read())
    if entry not in mod.funcs:
        raise SystemExit("function %r not in IR (%d available)" % (entry, len(mod.order)))
    workdir = os.path.dirname(os.path.abspath(ir_path))
    base = os.path.splitext(os.path.basename(ir_path))[0]
    cpath = os.path.join(workdir, base + ".c")
    mpath = os.path.join(workdir, base + "_main.c")
    out_exe = out_exe or os.path.join(workdir, base + "_" + entry + ".exe")

    with open(cpath, "w", encoding="utf-8") as f:
        f.write(cemit.emit_module(mod, export=True))

    blob = image_blob(image) if image else b"\0"
    stub = (STUB.replace("%IMAGE_SIZE%", str(len(blob)))
                .replace("%IMAGE_BYTES%", _c_array(blob))
                .replace("%ENTRY%", entry)
                .replace("%ARG0%", hex(args[0]))
                .replace("%ARG1%", hex(args[1]))
                .replace("%ARG2%", hex(args[2]))
                .replace("%ARG3%", hex(args[3])))
    with open(mpath, "w", encoding="utf-8") as f:
        f.write(stub)

    t0 = __import__("time").perf_counter()
    p = subprocess.run([cc, "-O1", "-w", "-o", out_exe, mpath, cpath],
                       capture_output=True, text=True)
    build_ms = (__import__("time").perf_counter() - t0) * 1000
    if p.returncode != 0:
        raise SystemExit("link failed:\n" + (p.stderr or "")[:4000])
    if not keep_sources:
        pass  # keep them: they are the readable artifact
    return out_exe, build_ms


def run_exe(path, entry=None, args=()):
    cmd = [path]
    if entry:
        cmd.append(entry)
    cmd += [str(a) for a in args]
    p = subprocess.run(cmd, capture_output=True, text=True)
    return p.returncode, p.stdout.strip(), p.stderr.strip()
