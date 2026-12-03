"""Toolchain discovery: never require hardcoded absolute paths.

objdump and gcc are looked up in PATH first, then in the usual places on
Windows (winlibs, Strawberry, MSYS2 mingw64).  Everything can be overridden
with SINTLIFT_OBJDUMP / SINTLIFT_GCC.
"""

import os
import shutil
import sys

CANDIDATE_DIRS = [
    r"C:\Users\{user}\Documents\toolchains\winlibs\mingw64\bin",
    r"C:\mingw64\bin",
    r"C:\msys64\mingw64\bin",
    r"C:\Strawberry\c\bin",
    r"C:\Program Files\mingw-w64\mingw64\bin",
    "/usr/local/bin",
    "/usr/bin",
]


def _dirs():
    user = os.environ.get("USERNAME") or os.environ.get("USER") or ""
    out = []
    for d in CANDIDATE_DIRS:
        out.append(d.format(user=user))
    return out


def find_tool(name, env_var=None):
    """Locate an executable by name; returns absolute path or None."""
    if env_var:
        p = os.environ.get(env_var)
        if p and os.path.isfile(p):
            return p
    hit = shutil.which(name)
    if hit:
        return hit
    for d in _dirs():
        for fname in (name, name + ".exe"):
            p = os.path.join(d, fname)
            if os.path.isfile(p):
                return p
    return None


def objdump():
    return find_tool("objdump", "SINTLIFT_OBJDUMP")


def gcc():
    return find_tool("gcc", "SINTLIFT_GCC")


def require(name, path):
    if not path:
        raise SystemExit(
            "%s not found. Install it or set SINTLIFT_%s to an absolute path."
            % (name, name.upper()))
    return path


def doctor(verbose=True):
    """Environment report: what works, what is missing, what to install."""
    rows = []
    od = objdump()
    cc = gcc()
    rows.append(("python", sys.version.split()[0], True))
    rows.append(("objdump", od or "NOT FOUND", bool(od)))
    rows.append(("gcc", cc or "NOT FOUND", bool(cc)))
    if verbose:
        for name, where, ok in rows:
            print("%-10s %-60s %s" % (name, where, "ok" if ok else "MISSING"))
    return od, cc
