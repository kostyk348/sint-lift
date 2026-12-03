import io


def patch(path, pairs):
    s = io.open(path, encoding='utf-8').read()
    for a, b in pairs:
        assert a in s, "%s: missing %r" % (path, a[:80])
        s = s.replace(a, b, 1)
    io.open(path, 'w', encoding='utf-8').write(s)
    print("patched", path)


patch('sintlift/lift.py', [
    # 1. jmp-ind -> switch when the table is readable
    ('''                if b.term == "jmp-ind":
                    b.term = "ret"
                    b.ops.append([":ret"])
                    break''',
     '''                if b.term == "jmp-ind":
                    addrs = _table_addr(b, ctx)
                    if addrs:
                        b.term = "switch"
                        b.cases = addrs
                    else:
                        b.term = "ret"
                        b.ops.append([":ret"])
                    break'''),
    # 2. prune: switch edges
    ('''        elif b.term not in ("ret",):
            nxt = by_addr.get(b.insns[-1].addr + b.insns[-1].length)
            if nxt is not None:
                stack.append(nxt)''',
     '''        elif b.term == "switch":
            for a in b.cases:
                t = by_addr.get(a)
                if t is not None:
                    stack.append(t)
        elif b.term not in ("ret",):
            nxt = by_addr.get(b.insns[-1].addr + b.insns[-1].length)
            if nxt is not None:
                stack.append(nxt)'''),
    # 3. finalize: map switch targets to block ids
    ('''    for b in kept:
        if b.term == "fall":''',
     '''    for b in kept:
        if b.term == "switch":
            mapped = [(a, addr_to_bid[a]) for a in b.cases if a in addr_to_bid]
            if mapped:
                b.cases = mapped
            else:
                b.term = "ret"
                b.cases = []
                b.ops.append([":ret"])
                fn.gaps.append("unresolved jump table at 0x%x" % b.addr)
    for b in kept:
        if b.term == "fall":'''),
    # 4. IR emission
    ('''        elif b.term == "jmp":
            out.append("    (:jmp b%d))" % b.target)''',
     '''        elif b.term == "switch":
            reg = "rax"
            for op in reversed(b.ops):
                if isinstance(op, list) and op and op[0] == ":jmp-ind":
                    reg = str(op[1]).lstrip(":")
                    break
            cases = " ".join("0x%x b%d" % (a, bid) for a, bid in b.cases)
            out.append("    (:switch :%s %s))" % (reg, cases))
        elif b.term == "jmp":
            out.append("    (:jmp b%d))" % b.target)'''),
])

s = io.open('sintlift/lift.py', encoding='utf-8').read()
if 'def _table_addr(' not in s:
    s = s.replace('''def _table_targets(''', '''def _table_addr(block, ctx):
    """Static resolution of `jmp reg` through the classic relative table.

        lea  rX,[rip+TABLE] ; movsxd rY,[rX+rY*4] ; add rY,rX ; jmp rY

    Returns a list of absolute target addresses (possibly empty).  Reading the
    table from the image makes this a fact, not a guess.
    """
    import struct as _s
    pe = (ctx or {}).get("pe")
    if pe is None:
        return []
    base = None
    for op in block.ops:
        if isinstance(op, list) and op and op[0] == ":lea":
            mem = op[2]
            if isinstance(mem, list) and mem and mem[0] == "m" and isinstance(mem[1], list):
                base = mem[1][1]
    if base is None:
        return []
    out = []
    for i in range(512):
        try:
            off = pe.rva2off((base + i * 4) - pe.image_base)
            delta = _s.unpack_from("<i", pe.data, off)[0]
        except Exception:
            break
        out.append((base + delta) & ((1 << 64) - 1))
    return out


def _table_targets(''', 1)
    io.open('sintlift/lift.py', 'w', encoding='utf-8').write(s)
    print("table resolver added")
