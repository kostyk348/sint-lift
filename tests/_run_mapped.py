"""Child: map the image, call one function by VA with given args, print results.

usage: _run_mapped.py <binary> <va> <args-json>
"""
import json
import sys
import ctypes
import os

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from sintlift import pemap  # noqa: E402


def main():
    path, va, args_json = sys.argv[1], int(sys.argv[2], 0), sys.argv[3]
    calls = json.loads(args_json)
    img = pemap.MappedImage(path)
    proto = ctypes.CFUNCTYPE(ctypes.c_uint64, ctypes.c_uint64, ctypes.c_uint64,
                             ctypes.c_uint64, ctypes.c_uint64)
    fn = proto(img.addr(va))
    out = [fn(*[a & ((1 << 64) - 1) for a in args]) for args in calls]
    print(json.dumps({"results": out}))


if __name__ == "__main__":
    sys.exit(main())
