"""Per-attempt, loopback-only metering proxy. No raw bodies are persisted."""

from collections import Counter
import contextlib
import hashlib
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import json
import os
from pathlib import Path
import re
import secrets
import threading
import time
import uuid

from . import wire
from .profile import CARDS, RULES

LIMIT = {"worker": 64, "parent": 22}
SENSITIVE = re.compile(
    r"/Users/|/Volumes/|/private/var/folders/|(?:[A-Z]:\\Users\\)|"
    r"(?<!\d)(?:10\.\d{1,3}|192\.168|172\.(?:1[6-9]|2\d|3[01]))\.\d{1,3}\.\d{1,3}\b|"
    r"(?:\bsk-[A-Za-z0-9_-]{20,}|gh[pousr]_[A-Za-z0-9]{20,}|github_pat_[A-Za-z0-9_]{25,}|"
    r"AKIA[A-Z0-9]{16}|eyJ[A-Za-z0-9_-]{15,}\.[A-Za-z0-9_-]{15,}|-----BEGIN [\w ]*PRIVATE KEY-----|"
    r"MEMORY_SUMMARY BEGINS|<oai-mem-citation>|codex/memories/|rollout-[0-9]{4}-[0-9]{2}-)",
    re.I,
)
EMAIL = re.compile(r"[a-zA-Z0-9._%+-]+@[a-zA-Z0-9.-]+\.[a-zA-Z]{2,}")


def tag(value):
    return hashlib.sha256(value.encode()).digest()


def record_sealed(raw, known):
    def collect(v):
        if isinstance(v, dict):
            if v.get("type") == "reasoning" and isinstance(v.get("encrypted_content"), str):
                known.add(tag(v["encrypted_content"]))
            for k in ("response", "item", "output"):
                if k in v:
                    collect(v[k])
        elif isinstance(v, list):
            for k in v:
                collect(k)

    for line in raw.splitlines():
        if line.startswith(b"data:"):
            line = line[5:].strip()
        if line.startswith(b"{"):
            try:
                collect(json.loads(line))
            except ValueError:
                pass


def guard(req, known, ticket, upstream):
    # An encrypted reasoning item can contain coincidental regex matches. Exempt only
    # ciphertext this exact attempt already received, and never exempt credentials.
    raw = json.dumps(req, ensure_ascii=False)
    if ticket in raw or upstream and upstream in raw:
        raise ValueError("credential")
    clean = req.copy()
    if isinstance(req.get("input"), list):
        clean["input"] = []
        for item in req["input"]:
            if isinstance(item, dict) and item.get("type") == "reasoning":
                val = item.get("encrypted_content")
                if isinstance(val, str) and tag(val) in known:
                    item = {k: v for k, v in item.items() if k != "encrypted_content"}
            clean["input"].append(item)
    visible = json.dumps(clean, ensure_ascii=False)
    if SENSITIVE.search(visible) or EMAIL.search(re.sub(r"\\+[nrt](?=@)", "\n", visible)):
        raise ValueError("private-pattern")
    local_user = Path.home().name
    if len(local_user) > 4 and re.search(r"\b" + re.escape(local_user) + r"\b", visible, re.I):
        raise ValueError("personal-marker")


def persist(path, data):
    with path.open("a") as f:
        print(json.dumps(data, ensure_ascii=False), file=f, flush=True)


def normalize(req, slot, role, arm):
    for item in req.get("input", []):
        if isinstance(item, dict) and item.get("type") == "additional_tools":
            item["tools"] = [v for v in item["tools"] if v.get("name") != "collaboration"]
    if isinstance(req.get("client_metadata"), dict):
        req["client_metadata"].pop("x-codex-installation-id", None)
    text = json.dumps(req, ensure_ascii=False)
    markers = [json.dumps(s, ensure_ascii=False)[1:-1] in text for s in (CARDS, RULES)]
    expected = role == "parent" and arm == "bloated"
    if markers != [expected] * 2:
        raise ValueError("profile-mismatch")
    for path, repl in [
        (slot / "repo", "/work"),
        (slot, "/bench/attempt"),
        (Path(os.environ["D"]), "/bench"),
        (Path(__file__).resolve().parents[1], "/study"),
        (Path.home(), "/home/study"),
    ]:
        text = text.replace(str(path), repl)
    return json.loads(text), (125 if expected else 0)


@contextlib.contextmanager
def meter(slot, arm, mock=False):
    key = None if mock else wire.key()
    ticket = secrets.token_urlsafe(32)
    counter, known, lock = Counter(), set(), threading.Lock()
    accepted = {
        "clean": {"parent"},
        "bloated": {"parent"},
        "sky": {"parent", "worker"},
        "saas": {"parent", "worker"},
        "project": {"worker", "parent"},
    }[arm]

    class Handler(BaseHTTPRequestHandler):
        def log_message(self, *args):
            return

        def do_POST(self):
            if not secrets.compare_digest(self.headers.get("Authorization", ""), "Bearer " + ticket):
                return self.send_error(403)
            started = time.monotonic()
            row = dict(id=uuid.uuid4().hex, path=self.path, sent=False, time=time.time(), mock=mock)
            status, ct, raw = 502, "application/json", b'{"error":{"message":"measurement transport error"}}'
            try:
                size = int(self.headers.get("Content-Length", "0"))
                if not 0 < size <= wire.MAX:
                    raise ValueError("size")
                body = wire.decode(self.rfile.read(size))
                role = (
                    "parent"
                    if body.get("model", "").removeprefix("codex/") == wire.MODELS["parent"][0]
                    else "worker"
                )
                if role not in accepted:
                    raise ValueError("role")
                with lock:
                    counter[role] += 1
                    seq = counter[role]
                row.update(
                    seq=seq,
                    role=role,
                    effort=wire.MODELS[role][1],
                    request_bytes=size,
                    source_model=body["model"],
                    step="plan"
                    if arm == "project"
                    and role == "worker"
                    and body.get("stream") is False
                    and "tools" not in body
                    else "solve",
                )
                # Stop spending inference on a project that the client cannot access.
                if (slot / "engine-outage").exists():
                    raise ValueError("engine-outage")
                req = wire.source(role, self.path, body)
                if seq > LIMIT[role]:
                    raise ValueError("request-limit")
                req, row["cards"] = normalize(req, slot, role, arm)
                guard(req, known, ticket, key)
                if mock:
                    from .offline import reply

                    status, ct, raw = reply(slot, role, seq, req)
                else:
                    row["sent"] = None
                    persist(slot / "forward.jsonl", row)
                    status, ct, raw = wire.fetch(req, 20128, key, {"meter_id": row["id"]}, self.path)
                    row["sent"] = True
                row["http"] = status
                if role == "parent" and status == 200:
                    record_sealed(raw, known)
                res = wire.parse_chat(raw) if self.path.endswith("/chat/completions") else wire.parse(raw)
                model = str(res.get("model", ""))
                err = res.get("error") or {}
                code = err.get("code") if isinstance(err, dict) else None
                row.update(
                    model=model[:100],
                    state=res.get("status"),
                    error=str(code)[:64] if code else None,
                    usage=wire.safe_usage(res.get("usage") or {}, res.get("raw_chat_usage")),
                )
                if res.get("id"):
                    row["response_hash"] = hashlib.sha256(str(res["id"]).encode()).hexdigest()
                if not mock and (status != 200 or err or not wire.model_ok(role, model)):
                    row["unexpected"] = True
            except Exception as exc:
                row["exception"] = type(exc).__name__
                if type(exc) is ValueError and len(str(exc)) < 45 and re.fullmatch("[a-z0-9-]+", str(exc)):
                    row["why"] = str(exc)
                status, ct, raw = (
                    502,
                    "application/json",
                    b'{"error":{"message":"measurement transport error"}}',
                )
            finally:
                row["seconds"] = round(time.monotonic() - started, 4)
                persist(slot / "calls.jsonl", row)
            self.send_response(status)
            self.send_header("Content-Type", ct)
            self.send_header("Content-Length", str(len(raw)))
            self.end_headers()
            try:
                self.wfile.write(raw)
            except OSError:
                pass

    with ThreadingHTTPServer(("127.0.0.1", 0), Handler) as server:
        server.daemon_threads = False
        thread = threading.Thread(target=server.serve_forever, args=(0.05,), daemon=True)
        thread.start()
        try:
            yield server.server_port, ticket
        finally:
            server.shutdown()
            thread.join()
