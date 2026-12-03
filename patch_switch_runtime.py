import io


def patch(path, pairs):
    s = io.open(path, encoding='utf-8').read()
    for a, b in pairs:
        assert a in s, "%s: missing %r" % (path, a[:80])
        s = s.replace(a, b, 1)
    io.open(path, 'w', encoding='utf-8').write(s)
    print("patched", path)


# ---- ir: parse switch ----
patch('sintlift/ir.py', [
    ('''class IRBlock:
    __slots__ = ("bid", "ops", "term", "target", "fthrough", "cond")''',
     '''class IRBlock:
    __slots__ = ("bid", "ops", "term", "target", "fthrough", "cond", "reg", "cases")'''),
    ('''        self.fthrough = None
        self.cond = None''',
     '''        self.fthrough = None
        self.cond = None
        self.reg = None
        self.cases = []'''),
    ('''                    elif head == "jcc":''',
     '''                    elif head == "switch":
                        blk.term = "switch"
                        blk.reg = op[1].lstrip(":") if isinstance(op[1], str) else op[1]
                        rest = op[2:]
                        blk.cases = [(rest[i], rest[i + 1]) for i in range(0, len(rest) - 1, 2)]
                    elif head == "jcc":'''),
])

# ---- vm: dispatch ----
patch('sintlift/vm.py', [
    ('''            if b.term == "ret":
                return''',
     '''            if b.term == "ret":
                return
            if b.term == "switch":
                v = self.regs.get(b.reg, 0)
                nxt = None
                for addr, bid in b.cases:
                    if addr == v:
                        nxt = bid
                        break
                if nxt is None:
                    raise VMError("switch on %s=%#x has no matching case in %s"
                                  % (b.reg, v, fn.name))
                bid = nxt
                continue'''),
])

# ---- cemit: emit switch ----
patch('sintlift/cemit.py', [
    ('''        elif b.term == "jcc":
            lines.append("  if (cc(%d, &F)) goto %s; else goto %s;"
                         % (COND_CODE[b.cond], b.target, b.fthrough))''',
     '''        elif b.term == "switch":
            lines.append("  switch (%s) {" % (b.reg or "rax"))
            for addr, bid in b.cases:
                lines.append("    case 0x%xull: goto %s;" % (addr, bid))
            lines.append("    default: __builtin_trap();")
            lines.append("  }")
        elif b.term == "jcc":
            lines.append("  if (cc(%d, &F)) goto %s; else goto %s;"
                         % (COND_CODE[b.cond], b.target, b.fthrough))'''),
])
