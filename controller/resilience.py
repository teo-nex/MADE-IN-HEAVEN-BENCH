"""Bounded sandbox checks and offline validation for preserved trials."""
import time


def retry_engine(operation, engine_error, sleep=time.sleep):
    """Only call with a read-only probe or a deterministic, isolated grader."""
    for pause in (1, 3, 0):
        try:
            return operation()
        except engine_error:
            if not pause:
                raise
            sleep(pause)


def validate_saved(slot, step, before, outputs, clients, require):
    """Check all saved client evidence before invoking any grader."""
    import json
    read = lambda name: json.loads((slot / name).read_bytes())
    result = read("result.json")
    task = before["TASK.md"].decode()
    arm = step["arm"]
    require(result["arm"] == arm and result["mock"] is False, "wrong saved client")
    require(read("before.json") == {k: clients.sha(v) for k, v in before.items()}, "baseline drift")
    require(read("request.json") == dict(task=task, outputs=outputs), "request drift")
    require(result["prompt_sha"] == clients.sha(clients.question(arm, task, outputs)), "prompt drift")
    after = clients.safe_tree(slot / "repo")
    require(result["changes"] == clients.diff(before, after), "delivery drift")
    calls = clients.lines(slot / "calls.jsonl")
    require(len(calls) == result["calls"] and not any(c.get("mock") for c in calls), "trace drift")
    protocol, extra = clients.protocol(slot, arm, result["rc"], before, after, calls)
    require(result["protocol"] is protocol and all(result[k] == v for k, v in extra.items()),
            "client protocol drift")
    return result, calls
