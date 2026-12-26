"""Invoke the release backend synchronously inside a disposable profile."""

import json
import os
from pathlib import Path
import sys


def execute(slot, port, arm):
    # Only the local port, throwaway client token and job launcher change for measurement.
    # The release modules themselves and their models, limits, checks and repair policy are unchanged.
    sys.path.insert(0, str(Path(os.environ["TTBRIDGE"]).resolve(strict=True)))
    import server

    runtime = server.runtime
    assert not runtime.FIXTURE
    runtime.PORT = port
    runtime.SESSION_KEY = sys.stdin.read().strip()
    runtime.runtime_check()
    server.launch = server.execute
    db = server.connect()
    repo = slot / "repo"
    req = json.loads((slot / "request.json").read_bytes())
    text, paths = req["task"], req["outputs"]

    def call(op, **args):
        return server.dispatch(db, dict(op=op, **args))

    common = dict(text=text, project=str(repo))
    if arm == "project":
        screen = call("project_plan", **common, options={"kind": "build"})
        submitted = call("project_start", **common, options={"kind": "build"}, snapshot=screen["snapshot"])
    else:
        files = sorted(p.relative_to(repo).as_posix() for p in repo.rglob("*") if p.is_file())
        scope = dict(
            read=[n for n in files if n not in paths and n != "check.py"],
            write=[n for n in paths if n in files],
            create=[n for n in paths if n not in files],
            check_inputs=["check.py"],
            check="python3 -B check.py",
        )
        submitted = call("start", **common, mode="task", scope=scope, route="auto")
    tid = submitted["id"]
    turn = server.one(db, "turns", tid)
    p = turn["payload"]
    result = dict(
        state=turn["state"],
        route=p["routing"]["selected"],
        receipt=p.get("receipt"),
        planner=p.get("planner_requests", 0),
        jobs=p.get("project_attempts"),
        repairs=p.get("repairs", 0),
        model_parent=p.get("parent_model"),
        applied=False,
    )
    if turn["state"] == "review":
        info = call("diff", id=tid)
        receipt = result["receipt"]
        if receipt and receipt == info.get("receipt") and info.get("changes"):
            delivery = call("apply", id=tid, receipt=receipt)
            result["applied"] = (
                delivery.get("state") == "applied" and server.one(db, "turns", tid)["state"] == "applied"
            )
    else:
        (slot / "studio-error.txt").write_text(turn.get("error") or turn["state"])
    db.close()
    return result


if __name__ == "__main__":
    print(json.dumps(execute(Path(sys.argv[1]), int(sys.argv[2]), sys.argv[3])))
