"""Minimal in-process PE image mapper (x64, PE32+).

Why: to compare lifted IR against the original machine code, the original code
must run where its RIP-relative displacements expect it - at the image base.
Copying a function into an RWX page breaks every reference to .rdata/.data, so
we map the whole image instead.

Supports: preferred-base mapping (no relocation needed in the common case),
DIR64/HIGHLOW relocations, per-section protections, and image data export for
seeding the VM's memory with the same bytes.
"""

import ctypes
import struct

from sintlift import pe as pemod

KERNEL32 = ctypes.WinDLL("kernel32", use_last_error=True)
KERNEL32.VirtualAlloc.restype = ctypes.c_void_p
KERNEL32.VirtualAlloc.argtypes = [ctypes.c_void_p, ctypes.c_size_t,
                                  ctypes.c_ulong, ctypes.c_ulong]
KERNEL32.VirtualProtect.restype = ctypes.c_int
KERNEL32.VirtualProtect.argtypes = [ctypes.c_void_p, ctypes.c_size_t,
                                    ctypes.c_ulong, ctypes.POINTER(ctypes.c_ulong)]
KERNEL32.VirtualFree.restype = ctypes.c_int
KERNEL32.VirtualFree.argtypes = [ctypes.c_void_p, ctypes.c_size_t, ctypes.c_ulong]

PAGE_READONLY = 0x02
PAGE_READWRITE = 0x04
PAGE_EXECUTE_READ = 0x20
PAGE_EXECUTE_READWRITE = 0x40
MEM_COMMIT = 0x1000
MEM_RESERVE = 0x2000
MEM_RELEASE = 0x8000
IMAGE_SCN_MEM_WRITE = 0x80000000
IMAGE_SCN_MEM_EXECUTE = 0x20000000


class MappedImage:
    def __init__(self, path, bind_imports=True):
        self.pe = pemod.PE(path)
        self.imports_ok = 0
        self.imports_missing = []
        pe = self.pe
        size = pe.size_of_image
        self.base = KERNEL32.VirtualAlloc(ctypes.c_void_p(pe.image_base), size,
                                          MEM_RESERVE | MEM_COMMIT, PAGE_READWRITE)
        if not self.base:
            self.base = KERNEL32.VirtualAlloc(None, size, MEM_RESERVE | MEM_COMMIT,
                                              PAGE_READWRITE)
        if not self.base:
            raise OSError("VirtualAlloc failed for image")
        self.delta = self.base - pe.image_base
        hdr = pe.data[:pe.size_of_headers]
        ctypes.memmove(self.base, hdr, len(hdr))
        for s in pe.sections:
            if s["rawsize"]:
                blob = pe.data[s["rawptr"]:s["rawptr"] + s["rawsize"]]
                ctypes.memmove(self.base + s["addr"], blob, len(blob))
        if self.delta:
            self._relocate()
        if bind_imports:
            self._bind_imports()
        for s in pe.sections:
            if not s["vsize"]:
                continue
            if s["chars"] & IMAGE_SCN_MEM_EXECUTE:
                prot = PAGE_EXECUTE_READ if not (s["chars"] & IMAGE_SCN_MEM_WRITE) else PAGE_EXECUTE_READWRITE
            elif s["chars"] & IMAGE_SCN_MEM_WRITE:
                prot = PAGE_READWRITE
            else:
                prot = PAGE_READONLY
            old = ctypes.c_ulong(0)
            KERNEL32.VirtualProtect(ctypes.c_void_p(self.base + s["addr"]),
                                    max(s["vsize"], 1), prot, ctypes.byref(old))

    def _bind_imports(self):
        """Write real addresses into the IAT so original code can call imports."""
        k32 = KERNEL32
        k32.LoadLibraryA.restype = ctypes.c_void_p
        k32.LoadLibraryA.argtypes = [ctypes.c_char_p]
        k32.GetProcAddress.restype = ctypes.c_void_p
        k32.GetProcAddress.argtypes = [ctypes.c_void_p, ctypes.c_char_p]
        handles = {}
        for slot_rva, full in self.pe.imports:
            dll, name = full.split("!", 1)
            h = handles.get(dll)
            if h is None:
                h = k32.LoadLibraryA(dll.encode("latin-1"))
                if not h and not dll.lower().endswith(".dll"):
                    h = k32.LoadLibraryA((dll + ".dll").encode("latin-1"))
                handles[dll] = h
            fn = k32.GetProcAddress(ctypes.c_void_p(h), name.encode("latin-1")) if h else None
            if not fn and dll.lower().startswith("api-ms-win"):
                alt = k32.LoadLibraryA(b"kernel32.dll")
                fn = k32.GetProcAddress(ctypes.c_void_p(alt), name.encode("latin-1"))
            if fn:
                ctypes.c_uint64.from_address(self.base + slot_rva).value = fn
                self.imports_ok += 1
            else:
                self.imports_missing.append(full)

    def _relocate(self):
        pe = self.pe
        if len(pe.dirs) < 6 or not pe.dirs[5][0]:
            return
        rva, size = pe.dirs[5]
        off = pe.rva2off(rva)
        end = off + size
        while off < end:
            page_rva, block_size = struct.unpack_from("<II", pe.data, off)
            if block_size < 8:
                break
            for i in range((block_size - 8) // 2):
                entry = struct.unpack_from("<H", pe.data, off + 8 + i * 2)[0]
                typ, ofs = entry >> 12, entry & 0xFFF
                if typ == 0:
                    continue
                target = self.base + page_rva + ofs
                if typ == 10:      # DIR64
                    val = struct.unpack_from("<Q", pe.data, pe.rva2off(page_rva + ofs))[0]
                    struct.pack_into("<Q", ctypes.cast(target, ctypes.POINTER(ctypes.c_char * 8)).contents, 0,
                                     (val + self.delta) & ((1 << 64) - 1))
                elif typ == 3:     # HIGHLOW
                    val = struct.unpack_from("<I", pe.data, pe.rva2off(page_rva + ofs))[0]
                    struct.pack_into("<I", ctypes.cast(target, ctypes.POINTER(ctypes.c_char * 4)).contents, 0,
                                     (val + self.delta) & 0xFFFFFFFF)
            off += block_size

    def addr(self, va):
        return self.base + (va - self.pe.image_base)

    def read(self, va, n):
        return ctypes.string_at(self.addr(va), n)

    def image_bytes(self, va, n):
        """Bytes as they exist in the file image (for seeding the VM)."""
        rel = va - self.pe.image_base
        return bytes(ctypes.string_at(self.addr(self.pe.image_base + rel), n))

    def close(self):
        if self.base:
            KERNEL32.VirtualFree(ctypes.c_void_p(self.base), 0, MEM_RELEASE)
            self.base = None
