"""Function map of a lifted binary (IR) — markdown + CapsuleCraft capsules.

    python funcmap.py ir/charmap.sx --md docs/funcmap-charmap.md --capsules .capsule/functions

Reads the S-expression IR, builds the call graph of every lifted function
(address, blocks, ops, gaps, calls, callers, used imports) and writes:
  * a markdown map for humans and agents;
  * one .eml capsule per function for CapsuleCraft (canvas_state.json blocks).
"""
import argparse
import json
import os
import sys
from collections import Counter

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from sintlift import ir as irmod


def _op_kind(op):
    return op[0] if isinstance(op, list) and op else ""


def analyse(module):
    """Facts per function: {name: {...}} + reverse call edges."""
    facts = {}
    callers = {name: set() for name in module.funcs}
    for name, fn in module.funcs.items():
        blocks = fn.blocks
        ops = 0
        gaps = 0
        out = []          # callee names (guest or host import)
        api = set()
        for bid in fn.order:
            b = blocks[bid]
            ops += len(b.ops)
            gaps += len(getattr(b, "gaps", []) or [])
            for o in b.ops:
                if _op_kind(o) in ("call", "call-ind") and len(o) > 1 and isinstance(o[1], str):
                    c = o[1]
                    out.append(c)
                    if "!" in c:
                        api.add(c.split("!")[-1])
        # callers from guest calls
        for c in out:
            if c in callers:
                callers[c].add(name)
        facts[name] = {
            "name": name,
            "addr": getattr(fn, "addr", 0) or 0,
            "blocks": len(fn.order),
            "ops": ops,
            "gaps": gaps,
            "calls": out,
            "calls_uniq": sorted(set(out)),
            "calls_outside": sorted(c for c in set(out) if c not in module.funcs and "!" not in c),
            "apis": sorted(api),
        }
    for name, f in facts.items():
        f["callers"] = sorted(callers[name])
        f["callers_n"] = len(callers[name])
        f["calls_n"] = len(set(f["calls"]))
        f["direct_api_calls"] = len(f["apis"])
    return facts


def write_md(facts, module_name, path):
    rows = sorted(facts.values(), key=lambda f: f["addr"])
    total_ops = sum(f["ops"] for f in rows)
    total_gaps = sum(f["gaps"] for f in rows)
    api_all = Counter(a for f in rows for a in f["apis"])
    out = []
    out.append("# Function map — %s\n" % module_name)
    out.append("- functions: **%d**" % len(rows))
    out.append("- ops (IR): **%d**" % total_ops)
    out.append("- gaps: **%d**" % total_gaps)
    out.append("- distinct imports used: **%d**\n" % len(api_all))
    out.append("## Top by callers (hot functions)\n")
    out.append("| function | callers | calls out | ops | blocks | addr |")
    out.append("|---|---:|---:|---:|---:|---|")
    for f in sorted(rows, key=lambda f: (-f["callers_n"], -f["ops"]))[:20]:
        out.append("| `%s` | %d | %d | %d | %d | `%#x` |" % (
            f["name"], f["callers_n"], f["calls_n"], f["ops"], f["blocks"], f["addr"]))
    out.append("\n## Top by size\n")
    out.append("| function | ops | blocks | calls | callers |")
    out.append("|---|---:|---:|---:|---:|")
    for f in sorted(rows, key=lambda f: -f["ops"])[:20]:
        out.append("| `%s` | %d | %d | %d | %d |" % (
            f["name"], f["ops"], f["blocks"], f["calls_n"], f["callers_n"]))
    out.append("\n## Most used imports\n")
    out.append("| API | call sites | functions |")
    out.append("|---|---:|---:|")
    per_api_funcs = Counter()
    for f in rows:
        for a in f["apis"]:
            per_api_funcs[a] += 1
    for a, n in api_all.most_common(30):
        out.append("| `%s` | %d | %d |" % (a, n, per_api_funcs[a]))
    out.append("\n## All functions (by address)\n")
    out.append("| addr | function | ops | blocks | gaps | callers | calls |")
    out.append("|---|---|---:|---:|---:|---:|---:|")
    for f in rows:
        out.append("| `%#x` | `%s` | %d | %d | %d | %d | %d |" % (
            f["addr"], f["name"], f["ops"], f["blocks"], f["gaps"],
            f["callers_n"], f["calls_n"]))
    with open(path, "w", encoding="utf-8") as fh:
        fh.write("\n".join(out) + "\n")
    print("wrote", path, "(%d functions)" % len(rows))


# --- CapsuleCraft capsules --------------------------------------------------

def _blocks_html(blocks):
    esc = lambda s: (s.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;"))
    parts = []
    for b in blocks:
        d = b["data"]
        if b["type"] == "heading":
            parts.append("<h%d>%s</h%d>" % (d.get("level", 2), esc(d.get("text", "")), d.get("level", 2)))
        elif b["type"] == "callout":
            parts.append("<blockquote>%s</blockquote>" % esc(d.get("text", "")).replace("\n", "<br>"))
        elif b["type"] == "code":
            parts.append("<pre><code>%s</code></pre>" % esc(d.get("text", "")))
        else:
            parts.append("<p>%s</p>" % esc(d.get("text", "")).replace("\n", "<br>"))
    return ("<!doctype html><html><head><meta charset=\"utf-8\"><meta name=\"generator\" "
            "content=\"sint-lift funcmap\"></head><body>" + "".join(parts) + "</body></html>")


def write_capsule(facts, name, capsule_dir, project):
    f = facts[name]
    mid = "<fn-%s@capsuleos.local>" % name.replace("_", "-")
    subj = "🔧 %s / %s" % (project, name)
    stats = ("Addr: %#x\nOps: %d  Blocks: %d  Gaps: %d\nCallers: %d  Calls out: %d  Direct imports: %d"
             % (f["addr"], f["ops"], f["blocks"], f["gaps"], f["callers_n"],
                f["calls_n"], f["direct_api_calls"]))
    blocks = [
        {"type": "heading", "data": {"level": 1, "text": "🔧 " + name}},
        {"type": "callout", "data": {"icon": "info", "text": stats}},
        {"type": "heading", "data": {"level": 2, "text": "Calls"}},
        {"type": "paragraph", "data": {"text": "\n".join("- `%s`" % c for c in f["calls_uniq"]) or "- (none)"}},
        {"type": "heading", "data": {"level": 2, "text": "Called by"}},
        {"type": "paragraph", "data": {"text": "\n".join("- `%s`" % c for c in f["callers"]) or "- (none)"}},
        {"type": "heading", "data": {"level": 2, "text": "Imports"}},
        {"type": "paragraph", "data": {"text": "\n".join("- `%s`" % a for a in f["apis"]) or "- (none)"}},
    ]
    numbered = []
    for i, b in enumerate(blocks):
        b2 = dict(b)
        b2["id"] = "blk_native_%s_%d" % (b["type"], i)
        b2["managed_by"] = "sint_lift_funcmap"
        numbered.append(b2)

    canvas = {
        "version": "1.0",
        "generator": "sint-lift funcmap",
        "messageId": mid,
        "subject": subj,
        "tags": ["project", project.replace("-", "_"), "function", name.lower()],
        "blocks": numbered,
    }
    boundary = "BOUNDARY_ROOT_FNMAP"
    payload = "BOUNDARY_PAYLOAD_FNMAP"
    html = _blocks_html(numbered)
    eml = (
        "From: sint-lift funcmap <fnmap@sint-lift.local>\r\n"
        "To: Vault <vault@capsuleos.local>\r\n"
        "Subject: %s\r\n"
        "Message-ID: %s\r\n"
        "X-Capsule-Tags: project, %s, function\r\n"
        "X-Capsule-Status: Active\r\n"
        "MIME-Version: 1.0\r\n"
        "Content-Type: multipart/mixed; boundary=\"%s\"\r\n"
        "\r\n"
        "--%s\r\n"
        "Content-Type: multipart/alternative; boundary=\"%s\"\r\n"
        "\r\n"
        "--%s\r\n"
        "Content-Type: application/json; name=\"canvas_state.json\"\r\n"
        "Content-Disposition: inline; filename=\"canvas_state.json\"\r\n"
        "\r\n"
        "%s\r\n"
        "\r\n"
        "--%s\r\n"
        "Content-Type: text/html; charset=\"utf-8\"\r\n"
        "Content-Disposition: inline\r\n"
        "\r\n"
        "%s\r\n"
        "\r\n"
        "--%s--\r\n"
        "--%s--\r\n"
    ) % (subj, mid, project.replace("-", "_"), boundary, boundary, payload,
         payload, json.dumps(canvas, ensure_ascii=False, indent=2), payload, html,
         payload, boundary)
    os.makedirs(capsule_dir, exist_ok=True)
    fname = "fn_%s.eml" % name
    with open(os.path.join(capsule_dir, fname), "w", encoding="utf-8", newline="") as fh:
        fh.write(eml)


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("ir", help="path to .sx IR file")
    ap.add_argument("--md", help="write markdown function map here")
    ap.add_argument("--capsules", help="directory for per-function CapsuleCraft .eml capsules")
    ap.add_argument("--project", default=None, help="project name for capsule subjects")
    ap.add_argument("--limit", type=int, default=0, help="only first N capsules (debug)")
    args = ap.parse_args(argv)

    src = open(args.ir, encoding="utf-8").read()
    module = irmod.load(src)
    facts = analyse(module)
    proj = args.project or os.path.splitext(os.path.basename(args.ir))[0]
    if args.md:
        os.makedirs(os.path.dirname(os.path.abspath(args.md)), exist_ok=True)
        write_md(facts, proj, args.md)
    if args.capsules:
        names = sorted(facts, key=lambda n: facts[n]["addr"])
        if args.limit:
            names = names[:args.limit]
        for n in names:
            write_capsule(facts, n, args.capsules, proj)
        print("wrote %d capsules -> %s" % (len(names), args.capsules))
    return 0


if __name__ == "__main__":
    sys.exit(main())
