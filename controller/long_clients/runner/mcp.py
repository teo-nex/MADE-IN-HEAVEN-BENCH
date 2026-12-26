import os
import sys
import json
import time
import subprocess
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
from project_receipt import project_receipt

slot = Path(sys.argv[1])
server = sys.argv[2]
spec = json.loads((slot / "servers.json").read_text())[server]
env = dict(os.environ)
if server == "project":
    env.pop("SKY_WORKER", None)
    env.update(json.loads((slot / "podman.json").read_bytes()))
with (
    (slot / (server + ".log")).open("a") as log,
    subprocess.Popen(
        spec, env=env, stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=log, cwd=slot / "repo"
    ) as proc,
):
    try:
        for line in sys.stdin.buffer:
            req = json.loads(line)
            proc.stdin.write(line)
            proc.stdin.flush()
            if "id" not in req:
                continue
            raw = proc.stdout.readline()
            if not raw:
                break
            now = time.time()
            if req.get("method") == "tools/call":
                args = req["params"]
                name = args["name"]
                res = json.loads(raw).get("result", {})
                err = bool(res.get("isError", True))
                audit = {"server": server, "tool": name, "error": err, "time": now}
                try:
                    info = json.loads(res["content"][0]["text"])
                    for k in ("state", "candidate_receipt_sha256", "request_id", "exit"):
                        if k in info:
                            audit[k] = info[k]
                except Exception:
                    pass
                with (slot / "tools.jsonl").open("a") as out:
                    print(json.dumps(audit), file=out)
                if server == "sky":
                    raw = project_receipt(raw, slot / "install")
            raw = raw.replace(os.fsencode(slot), b"/bench/slot").replace(
                os.fsencode(str(Path.home())), b"/bench/home"
            )
            sys.stdout.buffer.write(raw.strip() + b"\n")
            sys.stdout.buffer.flush()
    finally:
        proc.stdin.close()
