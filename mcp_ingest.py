"""Drive CapsuleCraft's MCP server: ingest the sint-lift project into .capsule."""
import json, subprocess, sys, time

EXE = r"C:/Program Files/CapsuleCraft/CapsuleCraft.exe"
PROJECT = r"C:/Users/Lab/AppData/Local/hermes/profiles/specessa/workspace/sint-lift"

TMPV = r"C:/Users/Lab/AppData/Local/hermes/profiles/specessa/cache/scratch/cc_tmp_vault"
proc = subprocess.Popen([EXE, "--mcp", "--vault", TMPV], stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                        stderr=subprocess.PIPE, text=True, encoding="utf-8",
                        errors="replace", bufsize=1)


def send(obj):
    line = json.dumps(obj, ensure_ascii=False)
    proc.stdin.write(line + "\n")
    proc.stdin.flush()


def read_until_id(want_id, timeout=120):
    t0 = time.time()
    while time.time() - t0 < timeout:
        line = proc.stdout.readline()
        if not line:
            break
        line = line.strip()
        if not line:
            continue
        try:
            obj = json.loads(line)
        except Exception:
            print("RAW:", line[:200])
            continue
        if obj.get("id") == want_id:
            return obj
        # notification (e.g. log) — ignore
    return None


send({"jsonrpc": "2.0", "id": 1, "method": "initialize",
      "params": {"protocolVersion": "2024-11-05", "capabilities": {},
                 "clientInfo": {"name": "specessa", "version": "1.0"}}})
print("init:", json.dumps(read_until_id(1), ensure_ascii=False)[:300])

send({"jsonrpc": "2.0", "method": "notifications/initialized"})

send({"jsonrpc": "2.0", "id": 2, "method": "tools/call",
      "params": {"name": "project_ingest", "arguments": {"path": PROJECT}}})
res = read_until_id(2, timeout=180)
print("ingest:", json.dumps(res, ensure_ascii=False)[:1200])

# project_overview for the map
send({"jsonrpc": "2.0", "id": 3, "method": "tools/call",
      "params": {"name": "project_overview", "arguments": {}}})
res3 = read_until_id(3, timeout=60)
print("overview:", json.dumps(res3, ensure_ascii=False)[:2500])

proc.stdin.close()
try:
    proc.terminate()
except Exception:
    pass
err = proc.stderr.read()[:800] if proc.stderr else ""
print("stderr:", err[:800])
