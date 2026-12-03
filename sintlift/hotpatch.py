"""Live IR patching: rewrite a lifted function without touching the binary.

This is the hot-reload half of the workflow: find the function that blocks
progress, rewrite its body in S-expressions (here: force a return value),
re-run, observe.  The binary on disk is never modified.
"""

import re


def _func_span(text, name):
    """Character span of one (:func NAME ...) form."""
    start = text.find("(:func %s " % name)
    if start < 0:
        start = text.find("(:func %s\n" % name)
    if start < 0:
        raise KeyError("function %s not found in IR" % name)
    depth = 0
    i = start
    while i < len(text):
        c = text[i]
        if c == "(":
            depth += 1
        elif c == ")":
            depth -= 1
            if depth == 0:
                return start, i + 1
        i += 1
    raise ValueError("unbalanced IR around %s" % name)


def replace_body(text, name, forms, ret=":rax"):
    """Replace a function's blocks with a single block of `forms` + (:ret)."""
    start, end = _func_span(text, name)
    head = text[start:end]
    m = re.match(r"\(:func (\S+) :addr (0x[0-9a-fA-F]+)([^\n]*)", head)
    if not m:
        raise ValueError("unexpected func header for %s" % name)
    addr, rest = m.group(2), m.group(3)
    rest = re.sub(r":calls \([^)]*\)", ":calls ()", rest)
    body = "\n".join("    " + f for f in forms)
    new = "(:func %s :addr %s%s\n  (:bb b0\n%s\n    (:ret))\n)" % (
        name, addr, rest, body)
    return text[:start] + new + text[end:]


def force_return(text, name, value):
    return replace_body(text, name, ["(:mov :rax (const %d))" % (value & 0xFFFFFFFFFFFFFFFF)])


def patch_file(path, name, value, out=None):
    text = open(path, encoding="utf-8").read()
    new = force_return(text, name, value)
    dst = out or path
    open(dst, "w", encoding="utf-8").write(new)
    return dst
