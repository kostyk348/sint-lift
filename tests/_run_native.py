"""Child process: call one function's original bytes in an RWX page.

Isolated on purpose - a self-contained-looking leaf can still fault when called
outside its module, and a crash here must not kill the whole differential run.

usage: _run_native.py <binary> <rva> <size> <args-json>
prints JSON: {"results": [..]} or {"error": "..."}
"""
import ctypes
import json
import sys

KERNEL32 = ctypes.WinDLL("kernel32", use_last_error=True)
KERNEL32.VirtualAlloc.restype = ctypes.c_void_p
KERNEL32.VirtualAlloc.argtypes = [ctypes.c_void_p, ctypes.c_size_t,
                                  ctypes.c_ulong, ctypes.c_ulong]
PAGE_EXECUTE_READWRITE = 0x40
MEM_COMMIT_RESERVE = 0x3000


def main():
    path, rva, size, args_json = sys.argv[1], int(sys.argv[2], 0), int(sys.argv[3], 0), sys.argv[4]
    calls = json.loads(args_json)
    data = open(path, "rb").read()[rva:rva + size]
    page = KERNEL32.VirtualAlloc(None, max(size, 4096), MEM_COMMIT_RESERVE,
                                 PAGE_EXECUTE_READWRITE)
    if not page:
        print(json.dumps({"error": "VirtualAlloc failed"}))
        return 1
    ctypes.memmove(page, data, size)
    proto = ctypes.CFUNCTYPE(ctypes.c_uint64, ctypes.c_uint64, ctypes.c_uint64,
                             ctypes.c_uint64, ctypes.c_uint64)
    fn = proto(page)
    out = []
    for args in calls:
        out.append(fn(*[a & ((1 << 64) - 1) for a in args]))
    print(json.dumps({"results": out}))


if __name__ == "__main__":
    sys.exit(main())
