"""Minimal PE (PE32/PE32+) reader: sections, imports, exports, .pdata functions.

Release binaries ship without symbols, so function boundaries must come from
the exception directory (.pdata RUNTIME_FUNCTION entries) - that is what the OS
unwinder uses, i.e. what the compiler actually emitted.  The import directory
gives us the IAT slots, which is how `call QWORD PTR [rip+0x...]` becomes
`call <import name>` in the IR.

No dependencies: struct.unpack over the mapped file.
"""

import struct


class PE:
    def __init__(self, path):
        self.path = path
        with open(path, "rb") as f:
            self.data = f.read()
        d = self.data
        if d[:2] != b"MZ":
            raise ValueError("not a PE file: %s" % path)
        e_lfanew = struct.unpack_from("<I", d, 0x3C)[0]
        if d[e_lfanew:e_lfanew + 4] != b"PE\0\0":
            raise ValueError("bad PE signature")
        coff = e_lfanew + 4
        self.machine, nsec = struct.unpack_from("<HH", d, coff)
        opt_size = struct.unpack_from("<H", d, coff + 16)[0]
        opt = coff + 20
        self.magic = struct.unpack_from("<H", d, opt)[0]
        if self.magic not in (0x10B, 0x20B):
            raise ValueError("unknown optional header magic %#x" % self.magic)
        self.is64 = self.magic == 0x20B
        self.image_base = struct.unpack_from("<Q" if self.is64 else "<I", d, opt + 24)[0]
        self.entry_rva = struct.unpack_from("<I", d, opt + 16)[0]
        self.size_of_image = struct.unpack_from("<I", d, opt + 56)[0]
        self.size_of_headers = struct.unpack_from("<I", d, opt + 60)[0]
        n_rva = struct.unpack_from("<I", d, opt + (108 if self.is64 else 92))[0]
        dd_off = opt + (112 if self.is64 else 96)
        self.dirs = []
        for i in range(n_rva):
            rva, size = struct.unpack_from("<II", d, dd_off + i * 8)
            self.dirs.append((rva, size))

        self.sections = []
        sec = opt + opt_size
        for i in range(nsec):
            o = sec + i * 40
            name = d[o:o + 8].rstrip(b"\0").decode("latin-1")
            vsize, vaddr, rawsize, rawptr = struct.unpack_from("<IIII", d, o + 8)
            chars = struct.unpack_from("<I", d, o + 36)[0]
            self.sections.append({"name": name, "vsize": vsize, "addr": vaddr,
                                  "rawsize": rawsize, "rawptr": rawptr,
                                  "chars": chars})

        self.imports = self._imports()
        self.delay_imports = self._delay_imports()
        self.exports = self._exports()
        self.iat = {self.image_base + slot: name for slot, name in self.imports}
        self.iat.update({self.image_base + slot: name for slot, name in self.delay_imports})
        self.imports = self.imports + self.delay_imports
        self.functions = self._pdata()
        self.unwind = self._unwind_flags()

    # --- helpers ---
    def rva2off(self, rva):
        if rva < self.size_of_headers:
            return rva
        for s in self.sections:
            span = max(s["vsize"], s["rawsize"])
            if s["addr"] <= rva < s["addr"] + span:
                return s["rawptr"] + (rva - s["addr"])
        raise ValueError("RVA %#x outside every section" % rva)

    def cstr(self, rva):
        off = self.rva2off(rva)
        end = self.data.find(b"\0", off)
        return self.data[off:end].decode("latin-1", "replace")

    def va(self, rva):
        return self.image_base + rva

    # --- directories ---
    def _imports(self):
        out = []
        if not self.dirs or not self.dirs[1][0]:
            return out
        off = self.rva2off(self.dirs[1][0])
        idx = 0
        while True:
            o = off + idx * 20
            oft, _ts, _fc, name_rva, ft = struct.unpack_from("<IIIII", self.data, o)
            if name_rva == 0 and ft == 0:
                break
            dll = self.cstr(name_rva)
            thunk_rva = oft or ft
            toff = self.rva2off(thunk_rva)
            i = 0
            while True:
                val = struct.unpack_from("<Q" if self.is64 else "<I", self.data,
                                         toff + i * (8 if self.is64 else 4))[0]
                if val == 0:
                    break
                if val & (1 << 63 if self.is64 else 31):
                    name = "ordinal_%d" % (val & 0xFFFF)
                else:
                    name = self.cstr((val & 0x7FFFFFFF) + 2)
                out.append((ft + i * (8 if self.is64 else 4), "%s!%s" % (dll, name)))
                i += 1
            idx += 1
        return out

    def _delay_imports(self):
        """Delay-load descriptors: names + the IAT slots filled at first call."""
        out = []
        if len(self.dirs) < 14 or not self.dirs[13][0]:
            return out
        off = self.rva2off(self.dirs[13][0])
        k = 0
        while True:
            (attrs, name_rva, _hmod, iat_rva, int_rva,
             _bound, _unload, _ts) = struct.unpack_from("<IIIIIIII", self.data, off + k * 32)
            if not name_rva:
                break
            dll = self.cstr(name_rva)
            thunk_rva = int_rva or iat_rva
            toff = self.rva2off(thunk_rva)
            i = 0
            while True:
                val = struct.unpack_from("<Q" if self.is64 else "<I", self.data,
                                         toff + i * (8 if self.is64 else 4))[0]
                if val == 0:
                    break
                if val & (1 << 63 if self.is64 else 31):
                    name = "ordinal_%d" % (val & 0xFFFF)
                else:
                    try:
                        name = self.cstr((val & 0x7FFFFFFF) + 2)
                    except ValueError:
                        name = "delay_unknown"
                out.append((iat_rva + i * (8 if self.is64 else 4), "%s!%s" % (dll, name)))
                i += 1
            k += 1
        return out

    def _exports(self):
        out = {}
        if not self.dirs or not self.dirs[0][0]:
            return out
        off = self.rva2off(self.dirs[0][0])
        (_flags, _ts, _maj, _min, _name, base, nfuncs, nnames,
         afuncs, anames, aords) = struct.unpack_from("<IIHHIIIIIII", self.data, off)
        foff, noff, ooff = self.rva2off(afuncs), self.rva2off(anames), self.rva2off(aords)
        for i in range(nnames):
            nrva = struct.unpack_from("<I", self.data, noff + i * 4)[0]
            ordi = struct.unpack_from("<H", self.data, ooff + i * 2)[0]
            frva = struct.unpack_from("<I", self.data, foff + ordi * 4)[0]
            out[frva] = self.cstr(nrva)
        return out

    def _pdata(self):
        """RUNTIME_FUNCTION array -> [(begin_va, end_va)] sorted."""
        out = []
        if len(self.dirs) < 4 or not self.dirs[3][0]:
            return out
        rva, size = self.dirs[3]
        off = self.rva2off(rva)
        for i in range(size // 12):
            begin, end, _unwind = struct.unpack_from("<III", self.data, off + i * 12)
            if begin and end and end > begin:
                out.append((self.image_base + begin, self.image_base + end))
        out.sort()
        return out

    def _unwind_flags(self):
        """begin_va -> UNWIND_INFO flags (1=EHANDLER, 2=UHANDLER, 4=CHAININFO)."""
        out = {}
        if len(self.dirs) < 4 or not self.dirs[3][0]:
            return out
        rva, size = self.dirs[3]
        off = self.rva2off(rva)
        for i in range(size // 12):
            begin, end, unwind = struct.unpack_from("<III", self.data, off + i * 12)
            if not begin or not unwind:
                continue
            try:
                uoff = self.rva2off(unwind)
            except ValueError:
                continue
            flags = (self.data[uoff] >> 3) & 0x1F
            if flags:
                out[self.image_base + begin] = flags
        return out

    def seh_functions(self):
        return sorted(self.unwind)

    def resource_dir(self):
        """[(type_id, name_id, data_rva, size)] for every leaf resource."""
        out = []
        if len(self.dirs) < 3 or not self.dirs[2][0]:
            return out
        base = self.rva2off(self.dirs[2][0])

        def walk(off, depth, path):
            n_named = int.from_bytes(self.data[off + 12:off + 14], "little")
            n_id = int.from_bytes(self.data[off + 14:off + 16], "little")
            for i in range(n_named + n_id):
                ent = off + 16 + i * 8
                name = int.from_bytes(self.data[ent:ent + 4], "little")
                target = int.from_bytes(self.data[ent + 4:ent + 8], "little")
                key = name & 0xFFFF if not (name & 0x80000000) else name
                if target & 0x80000000:
                    walk(base + (target & 0x7FFFFFFF), depth + 1, path + (key,))
                else:
                    de = base + target
                    rva = int.from_bytes(self.data[de:de + 4], "little")
                    size = int.from_bytes(self.data[de + 4:de + 8], "little")
                    t_id = path[0] if len(path) > 0 else 0
                    n_id = path[1] if len(path) > 1 else key
                    out.append((t_id, n_id, rva, size))

        walk(base, 0, ())
        return out

    def resource(self, rtype, rid):
        """Bytes of one resource (e.g. rtype=5 RT_DIALOG)."""
        for t, n, rva, size in self.resource_dir():
            if t == rtype and n == rid:
                off = self.rva2off(rva)
                return self.data[off:off + size]
        return None

    def mui_paths(self):
        """MUI satellite files next to this binary."""
        import os
        d = os.path.dirname(self.path) if getattr(self, "path", None) else None
        if not d:
            return []
        name = os.path.basename(self.path)
        out = []
        for lang in ("en-US", "ru-RU"):
            c = os.path.join(d, lang, name + ".mui")
            if os.path.exists(c):
                out.append(c)
        return out

    def strings(self, minlen=5, sections=(".rdata", ".data", ".text", ".rsrc")):
        out = []
        for s in self.sections:
            if s["name"] not in sections:
                continue
            blob = self.data[s["rawptr"]:s["rawptr"] + s["rawsize"]]
            cur, start = [], 0
            for i, b in enumerate(blob):
                if 32 <= b < 127:
                    if not cur:
                        start = i
                    cur.append(chr(b))
                else:
                    if len(cur) >= minlen:
                        out.append(("".join(cur), self.image_base + s["addr"] + start))
                    cur = []
            if len(cur) >= minlen:
                out.append(("".join(cur), self.image_base + s["addr"] + start))
        return out
