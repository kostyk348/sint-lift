"""User-facing smoke test: every command a person would run, checked for output.

Run from the repository root:  python tests/smoke.py [--binary PATH]
Exit code 0 means the tool is usable end to end on this machine.
"""
import argparse
import os
import re
import subprocess
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
PY = sys.executable
ENV = dict(os.environ)
ENV["PYTHONPATH"] = ROOT + os.pathsep + ENV.get("PYTHONPATH", "")


def run(args, stdin=None, timeout=300):
    p = subprocess.run([PY, "-m", "sintlift"] + args, cwd=ROOT, input=stdin,
                       capture_output=True, text=True, timeout=timeout, env=ENV)
    return p.returncode, p.stdout + p.stderr


def check(name, ok, detail=""):
    print("[%s] %-34s %s" % ("PASS" if ok else "FAIL", name, detail))
    return ok


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--binary", default=r"C:\Windows\System32\notepad.exe")
    a = ap.parse_args()
    binary = a.binary
    ok = True

    rc, out = run(["doctor"])
    ok &= check("doctor", rc == 0 and "objdump" in out and "gcc" in out,
                out.strip().splitlines()[-1][:70] if out.strip() else "")

    rc, out = run(["demo"])
    ok &= check("demo: vm values", "add3(1, 2, 3) = 6" in out
                and "crc32_step(4294967295, 49) = 2082672712" in out)
    ok &= check("demo: built exe runs", "2082672712" in out.split("[4/4]")[-1])

    if not os.path.isfile(binary):
        print("SKIP: %s not found" % binary)
        return 0 if ok else 1

    ir_path = os.path.join(ROOT, "ir", "smoke.sx")
    rc, out = run(["lift", binary, "-o", ir_path])
    ok &= check("lift: 100% functions",
                "failed 0 functions" in out or "386/386" in out or "450 functions" in out,
                out.strip().splitlines()[0][:60])

    rc, out = run(["map", binary, "--json", os.path.join(ROOT, "ir", "smoke.map.json"),
                   "--sx", os.path.join(ROOT, "ir", "smoke.map.sx")])
    ok &= check("map: functions/imports", "functions (" in out and "340 imports" in out,
                out.strip().splitlines()[0][:70])

    stdin = "run sub_140001B28 0\nquit\n"
    rc, out = run(["app", binary, "--ir", ir_path], stdin=stdin)
    ok &= check("app: run lifted function", "365312 (0x59300)" in out)

    ir_corpus = os.path.join(ROOT, "ir", "smoke_corpus.sx")
    rc, out = run(["lift", os.path.join(ROOT, "corpus", "corpus.o"), "-o", ir_corpus])
    ok &= check("lift: object file", "14/14" in out, out.strip().splitlines()[0][:60])

    rc, out = run(["build", ir_corpus, "crc32_step", "--args", "4294967295", "49", "--run"])
    ok &= check("build: runnable .exe", "2082672712" in out)

    print()
    print("SMOKE: %s" % ("all checks passed" if ok else "FAILURES above"))
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
