"""Check that CapsuleCraft's MCP sees the generated function capsules."""
import json, subprocess, time

EXE = r"C:/Program Files/CapsuleCraft/CapsuleCraft.exe"
VAULT = r"C:/Users/Lab/AppData/Local/hermes/profiles/specessa/workspace/sint-lift/.capsule"

proc = subprocess.Popen([EXE, "--mcp", "--vault", VAULT], stdin=subprocess.PIPE,
                        stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True,
                        encoding="utf-8", errors="replace", bufsize=1)


def send(o):
    proc.stdin.write(json.dumps(o, ensure_ascii=False) + "\n")
    proc.stdin.flush()


def until(i, t=60):
    end = time.time() + t
    while time.time() < end:
        line = proc.stdout.readline()
        if not line:
            return None
        try:
            o = json.loads(line)
        except Exception:
            continue
        if o.get("id") == i:
            return o
    return None


send({"jsonrpc": "2.0", "id": 1, "method": "initialize",
      "params": {"protocolVersion": "2024-11-05", "capabilities": {},
                 "clientInfo": {"name": "specessa", "version": "1.0"}}})
until(1)
send({"jsonrpc": "2.0", "method": "notifications/initialized"})
send({"jsonrpc": "2.0", "id": 2, "method": "tools/call",
      "params": {"name": "capsule_list", "arguments": {}}})
r = until(2, 60)
txt = ""
try:
    txt = r["result"]["content"][0]["text"]
except Exception:
    txt = json.dumps(r)[:500]
print("len:", len(txt))
print("has fn capsule:", "fn_sub_14001890C" in txt or "sub_14001890C" in txt)
print(txt[:600])
proc.stdin.close()
proc.terminate()
