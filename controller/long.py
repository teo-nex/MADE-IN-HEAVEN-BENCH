"""Paired first attempts on Longhaul. Recovery never starts a client."""
import contextlib
import fcntl
import os
import secrets
import subprocess
import sys
import tempfile
from pathlib import Path

from resilience import retry_engine, validate_saved

src = Path(__file__).resolve().parents[1] / "suites/longhaul"
sys.path.insert(0, str(src))
import campaign as c
from suite import adapter, release, digest, require, load


def schedule():
    arms = ("clean", "sky")
    tasks = ["meter", "dispatch", "access", "brief", "formula", "spool", "prompt", "replica", "night"]
    return [dict(task=n, stage=v, seed=37, arm=a, uid=f"37-{n}-{v}-{a}",
                 seconds_limit=7200 if n == "night" else 3600)
            for v in range(1, 5) for i, n in enumerate(tasks)
            for a in (arms if (i + v) % 2 else arms[::-1])]


@contextlib.contextmanager
def registered_clients(root, recover):
    """Use the exact original adapters when grading the pre-fix round offline."""
    original = os.environ["LONG_CLIENTS"]
    if not recover or c.read_plan(root)["version"] == c.fingerprint():
        yield
        return
    # Never accept code or Git refs from an attempt, and never run a client
    # from this snapshot. The full source/environment pin is checked in run().
    repo = Path(__file__).resolve().parents[1]
    ref = "d722d115b23481853135c149013a893cf6a3e89b:controller/long_clients"
    with tempfile.TemporaryDirectory() as temp:
        dest = Path(temp)
        (dest / "cases").mkdir()
        for folder in ("runner", "bench"):
            (dest / folder).mkdir()
            tree = ref + "/" + folder
            names = subprocess.check_output(["git", "ls-tree", "--name-only", tree], cwd=repo, text=True)
            for name in names.splitlines():
                if name.endswith(".py") and Path(name).name == name:
                    (dest / folder / name).write_bytes(subprocess.check_output(
                        ["git", "cat-file", "blob", tree + "/" + name], cwd=repo))
        os.environ["LONG_CLIENTS"] = temp
        try:
            yield
        finally:
            os.environ["LONG_CLIENTS"] = original


def main(args):
    require(args in ([], ["--measure"], ["--recover"]), "unknown mode")
    recover = args == ["--recover"]
    root = Path(os.environ["D"]) / "long"
    require(not recover or (root / "plan.json").is_file(), "no saved plan")
    root.mkdir(exist_ok=True)
    with (root / "lock").open("a") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        with registered_clients(root, recover):
            run(root, recover, args == ["--measure"])


def run(root, recover, measure):
    steps = schedule()
    version = c.fingerprint()
    if not (root / "plan.json").exists():
        require(not recover, "no saved plan")
        c.save(root / "plan.json", dict(version=version, secret=secrets.randbits(96), limit_usd=100, steps=steps))
        (root / "plan.sha256").write_text(digest((root / "plan.json").read_bytes()) + "\n")
        (root / "slots").mkdir()
    plan = c.read_plan(root)
    require(plan["version"] == version and plan["steps"] == steps, "trial drift")
    engine = adapter()
    from runner import clients, meter, wire
    actual = load(subprocess.check_output([clients.STOCK / "sky-rs", "--version"]))
    require(actual["version"] == "0.1.0-beta.5.0.10" and
            actual["source_commit"] == "59f5abea5bfe7caa036142738d0e2de910d56d2b", "Sky pin")

    def preflight():
        probe = retry_engine(lambda: engine.invoke({"probe": b"ok"}, ["cat", "probe"]), engine.EngineError)
        require(probe[:2] == (0, b"ok"), "Podman preflight")

    if not recover:
        preflight()
        meter.LIMIT.update(parent=180, worker=180)
        print("PREPARED", actual["version"], wire.models(), len(steps), flush=True)
    if not (recover or measure):
        return
    for r in steps:
        if c.receiver(root, r).exists():
            continue
        slot = c.slotpath(root, r)
        if recover and not slot.exists():
            continue
        before, outputs = release(r["task"], r["stage"], r["seed"], c.carry(root, r))
        print("START", r["uid"], flush=True)
        if slot.exists():
            require((slot / "result.json").is_file(), "preserved incomplete client, no resubmit")
            result, calls = validate_saved(slot, r, before, outputs, clients, require)
        else:
            require(measure and not recover, "live client disabled")
            prior = c.collect(root, plan)
            total = sum(x["usage"]["total"].get("nano", 0) for x in prior)
            require(total < plan["limit_usd"] * 10**9, "review cost before continuing")
            if len(prior) >= 3 and all(not x["usage"]["total"].get("input") for x in prior[-3:]):
                raise RuntimeError("three missing traffic receipts")
            preflight()
            clients.TIMEOUT = r["seconds_limit"]
            result, _, calls = clients.execute(slot, r["arm"], before["TASK.md"].decode(), before, outputs)
        row = retry_engine(lambda: c.assess(slot, r, before, result, calls, plan["secret"]), engine.EngineError)
        if (slot / "engine-outage").exists():
            row.update(protocol=False, infrastructure="engine_outage")
        c.save(c.receiver(root, r), row)
        print("DONE", r["uid"], row["protocol"], row["marks"], row["usage"]["complete"], flush=True)
    print("END", flush=True)


if __name__ == "__main__":
    main(sys.argv[1:])
