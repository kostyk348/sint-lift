"""IR text -> executable structures.

The text is the artifact a human or an AI edits, so both the VM and the C
emitter always load from text (never from the lifter's in-memory objects).
That is what makes hot reload meaningful: edit text -> same behaviour in both
engines.
"""

from .sexpr import parse


class IRError(Exception):
    pass


class IRBlock:
    __slots__ = ("bid", "ops", "term", "target", "fthrough", "cond", "reg", "cases", "addr")

    def __init__(self, bid):
        self.bid = bid
        self.ops = []
        self.term = "fall"
        self.target = None
        self.fthrough = None
        self.cond = None
        self.reg = None
        self.cases = []


class IRFunc:
    __slots__ = ("name", "addr", "params", "blocks", "order", "calls")

    def __init__(self, name):
        self.name = name
        self.addr = 0
        self.params = []
        self.blocks = {}
        self.order = []
        self.calls = []


class IRModule:
    def __init__(self):
        self.meta = {}
        self.funcs = {}
        self.order = []

    def func(self, name):
        if name not in self.funcs:
            raise IRError("no such function in IR: %r" % (name,))
        return self.funcs[name]


def _kw(form, key, default=None):
    for i in range(0, len(form) - 1):
        if form[i] == key:
            return form[i + 1]
    return default


def load(src):
    roots = parse(src)
    mod = IRModule()
    for form in roots:
        if not isinstance(form, list) or not form:
            continue
        if form[0] == ":module":
            i = 1
            while i + 1 < len(form):
                mod.meta[form[i]] = form[i + 1]
                i += 2
            continue
        if form[0] != ":func":
            continue
        fn = IRFunc(form[1])
        fn.addr = _kw(form, ":addr", 0)
        fn.params = [p for p in _kw(form, ":params", [])]
        fn.calls = [c for c in _kw(form, ":calls", [])]
        for child in form[2:]:
            if isinstance(child, list) and child and child[0] == ":bb":
                blk = IRBlock(child[1])
                body = child[2:]
                if len(body) >= 2 and body[0] == ":at":
                    blk.addr = int(body[1], 0) if isinstance(body[1], str) else body[1]
                    body = body[2:]
                for op in body:
                    if not isinstance(op, list) or not op:
                        raise IRError("bad op in %s/%s: %r" % (fn.name, blk.bid, op))
                    head = op[0].lstrip(":") if isinstance(op[0], str) else op[0]
                    op = [head] + list(op[1:])
                    if head == "ret":
                        blk.term = "ret"
                    elif head == "jmp":
                        blk.term = "jmp"
                        blk.target = op[1]
                    elif head == "switch":
                        blk.term = "switch"
                        blk.reg = op[1].lstrip(":") if isinstance(op[1], str) else op[1]
                        rest = op[2:]
                        blk.cases = [(rest[i], rest[i + 1]) for i in range(0, len(rest) - 1, 2)]
                    elif head == "jcc":
                        blk.term = "jcc"
                        blk.cond = op[1][1:] if isinstance(op[1], str) and op[1].startswith(":") else op[1]
                        blk.target = op[2]
                        blk.fthrough = op[3]
                    else:
                        blk.ops.append(op)
                fn.blocks[blk.bid] = blk
                fn.order.append(blk.bid)
        # validate block references
        for bid in fn.order:
            b = fn.blocks[bid]
            for t in (b.target, b.fthrough):
                if t is not None and t not in fn.blocks:
                    raise IRError("%s/%s references missing block %r" % (fn.name, bid, t))
        if not fn.blocks:
            raise IRError("function %s has no blocks" % fn.name)
        mod.funcs[fn.name] = fn
        mod.order.append(fn.name)
    return mod


def block_text(b):
    return "(%s)" % " ".join(_dump(x) for x in b.ops)


def _dump(x):
    from .sexpr import dump
    return dump(x)
