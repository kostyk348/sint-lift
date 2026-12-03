import io


def patch(path, pairs):
    s = io.open(path, encoding='utf-8').read()
    for a, b in pairs:
        assert a in s, "%s: missing %r" % (path, a[:80])
        s = s.replace(a, b, 1)
    io.open(path, 'w', encoding='utf-8').write(s)
    print("patched", path)


patch('sintlift/lift.py', [
    ('''def build_cfg(insns):''',
     '''def prescan_switch_targets(insns, ctx):
    """Find `jmp reg` dispatch tables before block construction.

    The table targets must become basic-block leaders, otherwise the CFG never
    contains the case bodies and the switch cannot be resolved.
    """
    import struct as _s
    pe = (ctx or {}).get("pe")
    out = {}
    if pe is None:
        return out
    for i, ins in enumerate(insns):
        if ins.mnem != "jmp" or not ins.ops or not isinstance(ins.ops[0], Reg):
            continue
        for j in range(max(0, i - 10), i):
            prev = insns[j]
            if prev.mnem == "lea" and len(prev.ops) == 2 and isinstance(prev.ops[1], Mem):
                m = prev.ops[1]
                if not m.rip:
                    continue
                table = (prev.addr + (prev.length or 0) + m.disp) & ((1 << 64) - 1)
                targets = []
                for k in range(512):
                    try:
                        off = pe.rva2off((table + k * 4) - pe.image_base)
                        delta = _s.unpack_from("<i", pe.data, off)[0]
                    except Exception:
                        break
                    targets.append((table + delta) & ((1 << 64) - 1))
                if targets:
                    out[ins.addr] = targets
                break
    return out


def build_cfg(insns, extra_leaders=()):'''),
    ('''    leaders = {0}
    for i, ins in enumerate(insns):''',
     '''    leaders = {0}
    for a in extra_leaders:
        if a in idx_of:
            leaders.add(idx_of[a])
    for i, ins in enumerate(insns):'''),
    ('''    raw = build_cfg(insns)''',
     '''    sw = prescan_switch_targets(insns, ctx)
    extra = set()
    for tg in sw.values():
        extra.update(tg)
    raw = build_cfg(insns, extra)'''),
])
