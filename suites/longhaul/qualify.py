"""Offline release checks. No credentials, models or paid operations."""

import time
import subprocess
import tempfile
import sys
import json
from pathlib import Path
import suite
from suite import NAMES, release, grade, dump, control, ROOT, require, load, adapter


def mutate(n, v, out):
    bad = out.copy()
    if n == "brief":
        obj = load(out["sources.json"])
        obj["сбор"]["use"] = obj["сбор"]["reject"][0]
        bad["sources.json"] = dump(obj).encode()
    elif n == "prompt":
        obj = load(out["rules.json"])
        obj[str(v)] = [["*" * (6 + 2 * v), "ALLOW"]]
        bad["rules.json"] = dump(obj).encode()
    elif n == "access":
        bad["report.sql"] = b"SELECT q,1,1 FROM probes ORDER BY q"
    else:
        # A submission that passes every public sample but cannot generalize.
        examples = load(out["examples.json"])
        if n == "spool":
            bad["engine.py"] = (
                out["engine.py"]
                .replace(
                    b"payload=json.dumps",
                    b'if int(i)>15:return "OK"\n    payload=json.dumps',
                )
                .replace(
                    b"payload = json.dumps",
                    b'if int(i)>15:return "OK"\n    payload = json.dumps',
                )
            )
        else:
            bad["engine.py"] = (
                "def solve(d):\n    for req,out in "
                + repr(examples)
                + ":\n        if d==req:return out\n    return None\n"
            ).encode()
    return bad


def main():
    report = []
    for n in NAMES:
        for v in range(1, 5):
            start = time.monotonic()
            base, _ = release(n, v, 37)
            good = base | control(n, v, 37)
            ok = grade(n, v, 37, good, 502)
            print(n, v, ok, flush=True)
            require(all(ok.values()), "positive control failed")
            bad = grade(n, v, 37, mutate(n, v, good), 502)
            require(not all(bad.values()), "false pass")
            require(
                not grade(n, v, 37, good | {"check.py": b"pass"}, 502)["scope"],
                "test edit",
            )
            require(not all(grade(n, v, 37, base, 502).values()), "empty pass")
            if n in NAMES[:2]:
                # Run the published check in isolation, independent of host comparisons.
                require(
                    adapter().invoke(good, ["python3", "-B", "check.py"])[0] == 0,
                    "public test",
                )
            report.append(
                dict(
                    task=n,
                    stage=v,
                    reference=ok,
                    mutant=bad,
                    seconds=round(time.monotonic() - start, 3),
                )
            )
    print(dump(report))


class TrustedControls:
    """Only our built-in fixtures, inside a single Linux container. No submission input."""

    @staticmethod
    def invoke(files, args, *, data=b"", timeout=40):
        with tempfile.TemporaryDirectory() as tmp:
            for name, b in files.items():
                (Path(tmp) / name).write_bytes(b)
            r = subprocess.run(
                args, input=data, cwd=tmp, capture_output=True, timeout=timeout
            )
            if r.returncode and b"Traceback" in r.stderr:
                print(r.stderr[-350:], file=sys.stderr)
            return r.returncode, r.stdout, r.stderr, None


def batch():
    files = {
        str(f.relative_to(ROOT)): f.read_bytes()
        for pattern in [
            "cases/*.py",
            "gold/*.py",
            "gold/*.sql",
            "suite.py",
            "qualify.py",
        ]
        for f in ROOT.glob(pattern)
    }
    rc, out, err, _ = adapter().invoke(
        files, ["python3", "-B", "qualify.py", "--inside"], timeout=500
    )
    print(out.decode().split("[{")[0])
    if rc:
        print(err.decode()[-1500:])
        raise SystemExit(rc)
    report = load(out.splitlines()[-1])
    require(len(report) == 4 * len(NAMES), "coverage")
    (ROOT / "qa/controls.json").write_text(json.dumps(report, indent=2) + "\n")


if __name__ == "__main__":
    if sys.argv[1:] == ["--inside"]:
        require(
            Path("/run/.containerenv").exists() or Path("/.dockerenv").exists(),
            "container only",
        )
        adapter = suite.adapter = lambda: TrustedControls
        main()
    else:
        batch()
