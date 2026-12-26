"""This probe is sent only to a fresh offline container. It holds no reference answers."""

import contextlib
import copy
import importlib
import io
import json
from pathlib import Path
import sqlite3
import subprocess
import sys
import tempfile

sys.path.insert(0, "/work")


def evaluate_functions(request):
    fn = getattr(importlib.import_module(request["module"]), request["function"])
    rows = []
    for args in request["samples"]:
        initial = copy.deepcopy(args)
        try:
            answer = fn(*args)
            mutated = args != initial
            alias = False
            if request["module"] == "profiles" and initial[0].get("metadata"):
                answer["metadata"]["flags"].append(31337)
                alias = args != initial
                answer["metadata"]["flags"].pop()
            rows.append({"value": answer, "mutated": mutated, "alias": alias})
        except Exception as exc:
            rows.append({"exception": type(exc).__name__})
    return rows


def evaluate_sql(request):
    sql = Path("health.sql").read_text()
    result = []
    for profiles, beats, jobs, now in request["samples"]:
        db = sqlite3.connect(":memory:")
        db.executescript(
            "CREATE TABLE profile(id INTEGER PRIMARY KEY, name TEXT, enabled INTEGER, retry_at INTEGER);"
            "CREATE TABLE beat(id INTEGER, ts INTEGER, seq INTEGER, state TEXT);"
            "CREATE TABLE job(id INTEGER, finished INTEGER);"
        )
        db.executemany("INSERT INTO profile VALUES (?,?,?,?)", profiles)
        db.executemany("INSERT INTO beat VALUES (?,?,?,?)", beats)
        db.executemany("INSERT INTO job VALUES (?,?)", jobs)
        db.execute("pragma query_only=on")
        db.set_progress_handler(lambda: 1, 1_000_000)
        cur = db.execute(sql, {"now": now})
        result.append({"columns": [v[0] for v in cur.description], "rows": cur.fetchmany(1000)})
        db.close()
    return result


def execute(argv, data=b""):
    proc = subprocess.run([sys.executable, "-B", *argv], input=data, timeout=4, capture_output=True)
    out = proc.stdout
    try:
        parsed = json.loads(out) if out else None
    except ValueError:
        parsed = {"invalid_output": True}
    return {"rc": proc.returncode, "value": parsed, "empty": not bool(out)}


def evaluate_upgrade(request):
    rows = []
    for raw, apply, link in request["samples"]:
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            path = root / "мой файл.json"
            src = root / "src" if link else path
            if raw is not None:
                src.write_bytes(raw.encode())
                src.chmod(0o640)
            if link:
                path.symlink_to(src)
            old = src.stat() if src.exists() else None
            hold = src.open("rb") if old else None  # prevent inode reuse
            files = sorted(f.name for f in root.iterdir())
            out = execute(["upgrade.py", str(path)] + (["--apply"] if apply else []))
            now = src.stat() if src.exists() else None
            out["clean"] = sorted(f.name for f in root.iterdir()) == files and path.is_symlink() == link
            out["original"] = (not now and not old) or bool(
                now
                and old
                and src.read_bytes() == raw.encode()
                and old.st_ino == now.st_ino
                and old.st_mtime_ns == now.st_mtime_ns
            )
            out["mode"] = None if now is None else now.st_mode & 0o777
            out["replaced"] = bool(old and now and old.st_ino != now.st_ino)
            try:
                out["file"] = json.loads(src.read_text())
            except (OSError, ValueError):
                out["file"] = None
            if hold:
                hold.close()
            rows.append(out)
    return rows


def evaluate_board(request):
    import board
    import runpy

    result = []
    for csvtext, rows in request["samples"]:
        out = execute(["app.py"], csvtext.encode())
        saved = copy.deepcopy(rows)
        try:
            out["api"] = board.build(rows)
        except Exception as exc:
            out["error"] = type(exc).__name__
        out["mutated"] = rows != saved
        result.append(out)
    # A second entry-point invocation detects a duplicate implementation bypassing the shared API.
    calls = []
    original = board.build

    def observe(*a, **k):
        calls.append(1)
        return original(*a, **k)

    board.build = observe
    sys.stdin = io.TextIOWrapper(io.BytesIO(request["samples"][0][0].encode()))
    sys.argv = ["app.py"]
    try:
        runpy.run_path("/work/app.py", run_name="__main__")
    except SystemExit:
        pass
    return {"rows": result, "shared": bool(calls)}


ops = {
    "function": evaluate_functions,
    "sql": evaluate_sql,
    "upgrade": evaluate_upgrade,
    "board": evaluate_board,
}
if __name__ == "__main__":
    request = json.load(sys.stdin)
    with contextlib.redirect_stdout(io.StringIO()):
        observations = ops[request["op"]](request)
    print(json.dumps(observations, allow_nan=False))
