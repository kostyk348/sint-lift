"""Hot reload on a real lifted function.

Builds the lifted notepad module into a DLL, seeds the original image into the
module's memory, calls sub_140001B28 (PE header probe), then edits one constant
in the IR text, rebuilds, reloads and calls again - the answer must change.
The edit is reverted at the end.
"""
import ctypes
import os
import shutil
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, ROOT)

from sintlift import build as buildmod, hot  # noqa: E402

PATH = r"C:\Windows\System32\notepad.exe"
IR = os.path.join(ROOT, "ir", "notepad.sx")
FN = "sub_140001B28"
WORK = os.path.join(ROOT, "ir", "hotwork")


def seed_image(h, blob):
    base = h.dll.sl_mem_base
    base.restype = ctypes.POINTER(ctypes.c_ubyte)
    ptr = base()
    ctypes.memmove(ptr, blob, len(blob))


def main():
    os.makedirs(WORK, exist_ok=True)
    blob = buildmod.image_blob(PATH)
    original = open(IR, encoding="utf-8").read()

    h = hot.HotModule(IR, WORK)
    t0 = time.perf_counter()
    ms = h.reload()
    print("gen %d: built+loaded in %.0f ms" % (h.gen, ms))
    seed_image(h, blob)
    print("%s(0) = %#x" % (FN, h.call(FN, [0])))

    # edit: break the MZ check constant inside the IR of this function only
    start = original.index("(:func sub_140001B28")
    end = original.index("(:func ", start + 10)
    fn_text = original[start:end]
    edited_fn = fn_text.replace("(:mov :eax 23117)", "(:mov :eax 1234)", 1)
    if edited_fn == fn_text:
        raise SystemExit("edit anchor not found")
    open(IR, "w", encoding="utf-8").write(original[:start] + edited_fn + original[end:])
    t0 = time.perf_counter()
    h.reload()
    reload_ms = (time.perf_counter() - t0) * 1000
    seed_image(h, blob)
    print("after edit: rebuilt+reloaded in %.0f ms -> %s(0) = %#x"
          % (reload_ms, FN, h.call(FN, [0])))

    open(IR, "w", encoding="utf-8").write(original)
    h.reload()
    seed_image(h, blob)
    print("restored: %s(0) = %#x (generation %d)" % (FN, h.call(FN, [0]), h.gen))
    return 0


if __name__ == "__main__":
    sys.exit(main())
