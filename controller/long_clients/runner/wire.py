"""Allowlisted local OmniRoute paths, source effort validation and API-equivalent priced receipts."""

import http.client
import json
import subprocess
import time
from pathlib import Path

MODELS = {
    "parent": ("gpt-6.2-sol", "xhigh", (200, 10, 1000)),
    "worker": ("command-code/deepseek/deepseek-v4.1-flash", "high", (15, 0.3, 60)),
}
MAX = 16 * 1024 * 1024


def key():
    import os

    # Never copy gateway credentials to a child environment or an artifact.
    path = Path(os.environ["MRHOME"]) / ".runtime/agent/auth.json"
    if (
        not path.is_file()
        or path.is_symlink()
        or path.stat().st_uid != os.getuid()
        or path.stat().st_mode & 0o077
    ):
        raise PermissionError("gateway credentials require a user-owned file")
    value = json.loads(path.read_bytes())["omniroute"]["key"]
    if not isinstance(value, str) or not value.strip() or "\n" in value or "\r" in value:
        raise ValueError("invalid gateway credential")
    return value


def model_ok(phase, x):
    if phase == "parent":
        return x.removeprefix("codex/") == MODELS[phase][0]
    return x in (
        MODELS[phase][0],
        "deepseek/deepseek-v4.1-flash",
        "deepseek-v4.1-flash",
        "deepseek-v4.1-flash-1214",
    )


def models():
    c = http.client.HTTPConnection("127.0.0.1", 20128, timeout=10)
    try:
        c.request("GET", "/v1/models", headers={"Authorization": "Bearer " + key()})
        r = c.getresponse()
        data = json.loads(r.read())
        assert r.status == 200
        ids = {m["id"] for m in data["data"]}
        want = {"codex/" + MODELS["parent"][0], MODELS["worker"][0]}
        assert want <= ids
        return sorted(want)
    finally:
        c.close()


def decode(raw):
    if len(raw) > MAX:
        raise ValueError("payload-size")
    if raw.startswith(b"\x28\xb5\x2f\xfd"):
        raw = subprocess.run(["zstd", "-qdc"], input=raw, capture_output=True, check=True, timeout=10).stdout
    if len(raw) > MAX:
        raise ValueError("payload-size")
    return json.loads(raw)


def source(phase, path, body):
    if phase not in MODELS:
        raise ValueError("unknown-actor")
    model, effort, _ = MODELS[phase]
    if body.get("model") not in (model, "codex/" + model):
        raise ValueError("model-mismatch")
    if path == "/v1/responses":
        req = dict(body)
        actual = (body.get("reasoning") or {}).get("effort")
    elif path == "/v1/chat/completions" and phase == "worker":
        actual = body.get("reasoning_effort")
        req = dict(body)
    else:
        raise ValueError("endpoint-mismatch")
    if actual != effort:
        raise ValueError("source-effort-mismatch")
    req["model"] = ("codex/" if phase == "parent" else "") + model
    if phase == "worker" and req.get("stream"):
        req.setdefault("stream_options", {})["include_usage"] = True
    return req


def parse(raw):
    if raw.lstrip().startswith(b"{"):
        return json.loads(raw)
    ans = {}
    for line in raw.splitlines():
        if not line.startswith(b"data:") or line[5:].strip() in (b"[DONE]", b""):
            continue
        item = json.loads(line[5:])
        kind = item.get("type")
        if kind in ("response.completed", "response.failed", "response.incomplete"):
            ans = item.get("response") or {}
        elif kind == "error":
            ans = {"error": item.get("error", item)}
    return ans


def parse_chat(raw):
    is_sse = not raw.lstrip().startswith(b"{")
    events = []
    done = not is_sse
    if is_sse:
        for line in raw.splitlines():
            if not line.startswith(b"data:"):
                continue
            v = line[5:].strip()
            if v == b"[DONE]":
                done = True
            elif v:
                events.append(json.loads(v))
    else:
        events = [json.loads(raw)]
    result = {}
    finish = False
    usage = {}
    for e in events:
        for k in ("id", "model", "error", "cost", "cost_usd"):
            if e.get(k) is not None:
                result[k] = e[k]
        if e.get("usage"):
            usage = e["usage"]
        if any(c.get("finish_reason") for c in e.get("choices", [])):
            finish = True
    result["raw_chat_usage"] = usage
    result["usage"] = dict(usage)
    result["usage"].update(
        {
            k: usage[v]
            for k, v in (
                ("input_tokens", "prompt_tokens"),
                ("output_tokens", "completion_tokens"),
                ("input_tokens_details", "prompt_tokens_details"),
                ("output_tokens_details", "completion_tokens_details"),
                ("total_tokens", "total_tokens"),
                ("cost", "cost"),
            )
            if v in usage
        }
    )
    result["status"] = "completed" if done and finish and not result.get("error") else "incomplete"
    result["stream_done"] = done
    return result


def safe_usage(u, raw=None):
    def val(k, d):
        return d.get(k) if type(d.get(k)) is int and d[k] >= 0 else None
    a = u.get("input_tokens_details") or {}
    b = u.get("output_tokens_details") or {}
    if a.get("cached_tokens") is None and type(u.get("prompt_cache_hit_tokens")) is int:
        a = {"cached_tokens": u["prompt_cache_hit_tokens"]}
    from .cache_fields import cache_metrics

    return dict(
        cache_observations=cache_metrics(u if raw is None else raw),
        input_tokens=val("input_tokens", u),
        output_tokens=val("output_tokens", u),
        total_tokens=val("total_tokens", u),
        input_tokens_details={"cached_tokens": val("cached_tokens", a)},
        output_tokens_details={"reasoning_tokens": val("reasoning_tokens", b)},
    )


def fetch(req, port, token, started, path, *, deadline=None):
    import socket
    import threading

    if deadline is None:
        deadline = time.monotonic() + 360

    def remaining():
        left = deadline - time.monotonic()
        if left <= 0:
            raise ValueError("unforwarded-local-deadline")
        return left

    c = http.client.HTTPConnection("127.0.0.1", port, timeout=remaining())
    timer = None

    def expire(sock):
        try:
            sock.shutdown(socket.SHUT_RDWR)
        except OSError:
            pass

    headers = {
        "Authorization": "Bearer " + token,
        "Content-Type": "application/json",
        "X-Request-ID": started["meter_id"],
    }
    if req.get("prompt_cache_key"):
        headers.update({"session_id": req["prompt_cache_key"], "session-id": req["prompt_cache_key"]})
    try:
        body = json.dumps(req, separators=(",", ":"))
        c.connect()
        c.sock.settimeout(remaining())
        timer = threading.Timer(remaining(), expire, args=(c.sock,))
        timer.daemon = True
        timer.start()
        remaining()
        c.request("POST", path, body, headers)
        r = c.getresponse()
        raw = r.read()
        if time.monotonic() >= deadline:
            raise TimeoutError("local request budget exhausted")
        return r.status, r.getheader("Content-Type", "application/json"), raw
    finally:
        if timer is not None:
            timer.cancel()
        c.close()
