import io


def patch(path, pairs):
    s = io.open(path, encoding='utf-8').read()
    for a, b in pairs:
        assert a in s, "%s: missing %r" % (path, a[:80])
        s = s.replace(a, b, 1)
    io.open(path, 'w', encoding='utf-8').write(s)
    print("patched", path)


# ---------------- lift: resolve `jmp reg` jump tables ----------------
patch('sintlift/lift.py', [
    ('''    term: str = "fall"          # "fall" | "jmp" | "jcc" | "ret"''',
     '''    term: str = "fall"          # "fall" | "jmp" | "jcc" | "ret" | "switch"
    cases: list = field(default_factory=list)   # [(target_addr, bid), ...]'''),
    ('''@dataclass
class Func:''',
     '''def _table_targets(block, ctx, addr_to_bid):
    """Resolve the classic `jmp reg` dispatch:

        lea  rX, [rip+TABLE]
        movsxd rY, DWORD PTR [rX + rY*4]
        add  rY, rX
        jmp  rY

    Returns [(target_addr, bid), ...] or None.  The table is read straight from
    the image, so the result is a static fact, not a guess.
    """
    pe = ctx.get("pe") if ctx else None
    if pe is None:
        return None
    base = None
    for op in block.ops:
        if isinstance(op, list) and op and op[0] == ":lea":
            mem = op[2]
            if isinstance(mem, list) and mem[0] == "m" and isinstance(mem[1], list):
                base = mem[1][1]
    if base is None:
        return None
    out = []
    for i in range(256):
        try:
            off = pe.rva2off((base + i * 4) - pe.image_base)
        except ValueError:
            break
        import struct as _s
        delta = _s.unpack_from("<i", pe.data, off)[0]
        target = (base + delta) & ((1 << 64) - 1)
        if target not in addr_to_bid:
            break
        out.append((target, addr_to_bid[target]))
    return out or None


@dataclass
class Func:'''),
    ('''    for b in kept:
        if b.term == "fall":''',
     '''    # resolve indirect dispatch (`jmp reg`) into an explicit switch
    for b in kept:
        if b.term == "jmp-ind":
            cases = _table_targets(b, ctx, addr_to_bid)
            if cases:
                b.term = "switch"
                b.cases = cases
    for b in kept:
        if b.term == "fall":'''),
    ('''            last = ops[-1] if ops else None
            if last and last[0].lstrip(":") in ("ret", "jmp", "jcc", "jmp-ind"):''',
     '''            last = ops[-1] if ops else None
            if last and last[0].lstrip(":") in ("ret", "jmp", "jcc", "jmp-ind"):'''),
    ('''                if b.term == "jmp-ind":
                    b.term = "ret"
                    b.ops.append([":ret"])
                    break''',
     '''                if b.term == "jmp-ind":
                    b.term = "jmp-ind"
                    b.cases = []
                    break'''),
    ('''        if b.term == "ret":
            out.append("    (:ret))")''',
     '''        if b.term == "ret":
            out.append("    (:ret))")
        elif b.term == "switch":
            cases = " ".join("0x%x b%d" % (a, bid) for a, bid in b.cases)
            out.append("    (:switch :%s %s))" % (str(b.ops[-1][1]).lstrip(":"), cases))'''),
])

# the jmp-ind block no longer auto-returns: keep it only when unresolved
s = io.open('sintlift/lift.py', encoding='utf-8').read()
s = s.replace('''            if b.term == "jmp-ind":
                b.term = "jmp-ind"
                b.cases = []
                break''', '''            if b.term == "jmp-ind":
                break''')
io.open('sintlift/lift.py', 'w', encoding='utf-8').write(s)
