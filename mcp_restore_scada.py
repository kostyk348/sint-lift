"""Re-ingest eml-scada into its own project vault (undo the accidental sint-lift ingest)."""
import json, subprocess, time

EXE = r"C:/Program Files/CapsuleCraft/CapsuleCraft.exe"
SCADA = r"C:/Users/Lab/Documents/eml-scada"

proc = subprocess.Popen([EXE, "--mcp"], stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                        stderr=subprocess.PIPE, text=True, encoding="utf-8",
                        errors="replace", bufsize=1)


def send(o):
    proc.stdin.write(json.dumps(o, ensure_ascii=False) + "\n")
    proc.stdin.flush()


def until(i, t=180):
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
      "params": {"name": "project_ingest", "arguments": {"path": SCADA}}})
print("restore:", json.dumps(until(2), ensure_ascii=False)[:900])
proc.stdin.close()
proc.terminate()
