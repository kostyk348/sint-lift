"""Reverse call graph: who can reach charmap's window-creation functions?"""

import sys

sys.path.insert(0, ".")

from sintlift import ir

WINDOW_MAKERS = {"sub_140011BCC", "sub_14001A318"}
ENTRY = "sub_140002200"

mod = ir.load(open("charmap.sx", encoding="utf-8").read())

rev = {}
for name, fn in mod.funcs.items():
    for bid in fn.order:
        for op in fn.blocks[bid].ops:
            if op[0] in ("call", "call-ind") and isinstance(op[1], str):
                rev.setdefault(op[1], set()).add(name)


def ancestors(target, depth=8):
    """BFS upwards, returns {function: (child, depth)}."""
    seen = {}
    frontier = [(target, 0)]
    while frontier:
        node, d = frontier.pop(0)
        if d >= depth:
            continue
        for parent in rev.get(node, ()):  # who calls `node`
            if parent not in seen:
                seen[parent] = (node, d + 1)
                frontier.append((parent, d + 1))
    return seen


for target in sorted(WINDOW_MAKERS):
    up = ancestors(target)
    print("== %s is called by %d ancestors" % (target, len(up)))
    # print shortest path to entry if it exists
    if ENTRY in up:
        path = [ENTRY]
        node = ENTRY
        while node in up and len(path) < 12:
            nxt, _d = up[node]
            path.append(nxt)
            node = nxt
        print("   path entry -> target:", " -> ".join(path))
    else:
        near = sorted(up.items(), key=lambda kv: kv[1][1])[:6]
        print("   NOT reachable from entry; nearest callers:",
              ", ".join("%s(d=%d)" % (k, v[1]) for k, v in near))
