"""Minimal project MCP bundled with the benchmark. No host shell in the model-facing surface."""

import json
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from bench.isolation import EngineError, apply_edits, invoke
from bench.suite import PUBLIC, diff, digest, read, safe_tree, save, sha


def verified(run, expected):
    """An exact local digest and complete file inventory are required before importing a draft."""
    receipt = run / "state/VERIFIED-CANDIDATE.json"
    if not receipt.is_file() or receipt.is_symlink() or digest(receipt) != expected:
        raise ValueError("invalid receipt")
    obj = read(receipt)
    ws = run / "state/prepared/workspace"
    files = safe_tree(ws)
    if obj["files"] != {n: sha(b) for n, b in files.items()}:
        raise ValueError("candidate data changed")
    dirs = {str(p.relative_to(ws)) for p in ws.rglob("*") if p.is_dir()}
    if set(obj["directories"]) != dirs:
        raise ValueError("candidate directory drift")
    return files


def promote(slot):
    repo = slot / "repo"
    runs = list((slot / "install/runs").glob("run-*/RESULT.json"))
    if len(runs) != 1:
        raise ValueError("expected one job")
    result = read(runs[0])
    if not (
        result.get("ok")
        and result.get("source_changed_without_apply") is False
        and result.get("checks")
        and all(item.get("passed") is True for item in result["checks"])
    ):
        raise ValueError("no verified draft")
    receipt = result["candidate_receipt_sha256"]
    candidate = verified(runs[0].parent, receipt)
    scope = read(slot / "request.json")["outputs"]
    before = safe_tree(repo)
    baseline = read(slot / "before.json")
    if {k: sha(b) for k, b in before.items()} != baseline:
        raise ValueError("baseline drift")
    changes = diff(before, candidate)
    if not changes or not set(changes) <= set(scope) or not all(changes.values()):
        raise ValueError("scope drift")
    apply_edits(repo, before, candidate)
    delivery = dict(receipt=receipt, changed_files=changes)
    save(slot / "delivery.json", delivery)
    return delivery


def tool_call(slot, name, args):
    if name == "deliver_candidate":
        return promote(slot)
    repo = slot / "repo"
    before = safe_tree(repo)
    if name == "run":
        command = args["command"]
        if not isinstance(command, str) or not 0 < len(command) < 30000:
            raise ValueError("invalid command")
        rc, out, err, after = invoke(before, ["/bin/sh", "-c", command], writable=True)
        apply_edits(repo, before, after)
    else:
        rc, out, err, _ = invoke(before, PUBLIC)
    data = (out + err).decode("utf-8", "replace")
    return {
        "exit": rc,
        "output": data if len(data) <= 22000 else data[:13000] + "\n[truncated]\n" + data[-6000:],
    }


def serve(slot):
    actions = {
        "run": (
            "Run a shell command in the isolated project at /work. Files persist between calls. Python 3, grep and sed are available. Use python3 or cat to edit. No internet.",
            {"command": {"type": "string"}},
        ),
        "public_check": ("Execute python3 -B check.py in the delivered project.", {}),
        "deliver_candidate": (
            "Import the latest receipt-verified Sky candidate into the project, byte for byte.",
            {},
        ),
    }
    names = ("deliver_candidate", "public_check") if slot.name.endswith("-sky") else ("run",)
    for line in sys.stdin:
        req = json.loads(line)
        if "id" not in req:
            continue
        method = req.get("method")
        if method == "initialize":
            result = dict(
                protocolVersion=req["params"]["protocolVersion"],
                capabilities={"tools": {}},
                serverInfo={"name": "project", "version": "1"},
            )
        elif method == "tools/list":
            result = {
                "tools": [
                    dict(
                        name=n,
                        description=actions[n][0],
                        inputSchema=dict(
                            type="object",
                            properties=actions[n][1],
                            required=list(actions[n][1]),
                            additionalProperties=False,
                        ),
                    )
                    for n in names
                ]
            }
        elif method == "tools/call":
            try:
                n, args = req["params"]["name"], req["params"].get("arguments", {})
                if n not in names or set(args) != set(actions[n][1]):
                    raise ValueError("unknown interface")
                result = {
                    "content": [
                        dict(type="text", text=json.dumps(tool_call(slot, n, args), ensure_ascii=False))
                    ],
                    "isError": False,
                }
            except EngineError:
                (slot / "engine-outage").touch()
                result = {"content": [dict(type="text", text="Project sandbox unavailable")], "isError": True}
            except Exception as e:
                result = {
                    "content": [dict(type="text", text=type(e).__name__ + ": " + str(e)[:140])],
                    "isError": True,
                }
        else:
            result = {}
        print(json.dumps(dict(jsonrpc="2.0", id=req["id"], result=result)), flush=True)


if __name__ == "__main__":
    serve(Path(sys.argv[1]).resolve(strict=True))
