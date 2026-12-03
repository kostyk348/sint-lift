"""Debug: C vs VM divergence on one notepad function (isolated build + trace)."""
import os
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, ROOT)

from sintlift import build as buildmod, cemit, ir as irmod, pe as pemod  # noqa: E402

PATH = r"C:\Windows\System32\notepad.exe"
IR = os.path.join(ROOT, "ir", "notepad.sx")
FN = "sub_140001B28"
GCC = buildmod.GCC


def main():
    mod = irmod.load(open(IR, encoding="utf-8").read())
    fn = mod.funcs[FN]
    body = cemit.emit_func(fn).replace("static uint64_t f_", "uint64_t f_")
    body = body.replace("b4: ;", 'b4: ; printf("[b4] rdx=%#llx r9=%#llx r8=%#llx\\n",'
                                 ' (unsigned long long)rdx, (unsigned long long)r9, (unsigned long long)r8);')
    body = body.replace("b5: ;", 'b5: ; printf("[b5] va=%#llx size=%#llx\\n",'
                                 ' (unsigned long long)ldm(rdx+12,4), (unsigned long long)ldm(rdx+8,4));')
    c = ("#include <stdio.h>\n" + cemit.PRELUDE + "\n" + body +
         "\nunsigned char *sl_mem_base(void) { return MEM; }\n")
    blob = buildmod.image_blob(PATH)
    main_c = '''
#include <stdio.h>
#include <string.h>
#include <stdint.h>
extern unsigned char *sl_mem_base(void);
uint64_t f_%s(uint64_t, uint64_t, uint64_t, uint64_t);
static const unsigned char IMG[%d] = {%s};
int main(void) {
  memcpy(sl_mem_base(), IMG, sizeof IMG);
  uint64_t r = f_%s(0, 0, 0, 0);
  printf("C rax = %%#llx\\n", (unsigned long long)r);
  return 0;
}
''' % (FN, len(blob), buildmod._c_array(blob), FN)
    base = os.path.join(ROOT, "ir", "dbg1")
    open(base + ".c", "w", encoding="utf-8").write(c)
    open(base + "_main.c", "w", encoding="utf-8").write(main_c)
    p = subprocess.run([GCC, "-O1", "-w", "-o", base + ".exe", base + "_main.c", base + ".c"],
                       capture_output=True, text=True)
    if p.returncode != 0:
        print(p.stderr[:2500])
        return 1
    out = subprocess.run([base + ".exe"], capture_output=True, text=True)
    print("--- C ---")
    print(out.stdout.strip())
    return 0


if __name__ == "__main__":
    sys.exit(main())
