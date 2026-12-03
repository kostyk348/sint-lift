"""Minimal S-expression reader/printer shared by every sint-lift module.

The IR text format is the contract between the lifter, the VM, the C emitter and
whatever the human (or an AI) edits by hand.  Keeping the reader in one place is
what makes "the IR is the only source of truth" true rather than aspirational.
"""


def tokenize(src):
    out = []
    i, n = 0, len(src)
    while i < n:
        ch = src[i]
        if ch in " \t\r\n":
            i += 1
        elif ch == ";":  # to end of line comment
            while i < n and src[i] != "\n":
                i += 1
        elif ch in "()":
            out.append(ch)
            i += 1
        elif ch == '"':
            j = i + 1
            buf = []
            while j < n and src[j] != '"':
                if src[j] == "\\" and j + 1 < n:
                    buf.append(src[j + 1])
                    j += 2
                else:
                    buf.append(src[j])
                    j += 1
            out.append(("str", "".join(buf)))
            i = j + 1
        else:
            j = i
            while j < n and src[j] not in " \t\r\n();":
                j += 1
            out.append(src[i:j])
            i = j
    return out


def atom(tok):
    if isinstance(tok, tuple):
        return tok[1]
    if tok.startswith(":"):
        return tok
    try:
        return int(tok, 0)
    except ValueError:
        pass
    try:
        return float(tok)
    except ValueError:
        pass
    return tok


def parse(src):
    stack, roots = [], []
    for tok in tokenize(src):
        if tok == "(":
            node = []
            (stack[-1] if stack else roots).append(node)
            stack.append(node)
        elif tok == ")":
            if not stack:
                raise SyntaxError("unbalanced ')'")
            stack.pop()
        else:
            if not stack:
                raise SyntaxError("atom outside form: %r" % (tok,))
            stack[-1].append(atom(tok))
    if stack:
        raise SyntaxError("unbalanced '('")
    return roots


def _fmt_atom(x):
    if isinstance(x, str):
        plain = x and all(c not in ' \t\r\n()";' for c in x)
        if plain and not x[0].isdigit() and x not in ("-", "+"):
            return x
        return '"%s"' % x.replace('"', '\\"')
    return str(x)


def dump(node):
    """Print a form; long lists wrap by nesting depth for diffable output."""
    if not isinstance(node, list):
        return _fmt_atom(node)
    return "(" + " ".join(dump(x) for x in node) + ")"


def pretty(node, indent=0, width=110):
    """Human/AI friendly printer: one child per line when the form is wide."""
    flat = dump(node)
    if len(flat) + indent <= width:
        return " " * indent + flat
    head = dump(node[0]) if node else ""
    head = head[1:] if head.startswith(":") and False else head
    pad = " " * indent
    parts = [pad + "(" + head]
    for child in node[1:]:
        parts.append(pretty(child, indent + 2, width))
    parts[-1] += ")"
    return "\n".join(parts)
