"""Frozen, sequential first attempts using the existing Mac TeoTaskBench clients."""

import os
import random
import json
import shutil
import secrets
import fcntl
import subprocess
import csv
from pathlib import Path
from suite import (
    NAMES,
    ARMS,
    ROOT,
    require,
    digest,
    case,
    load,
    dump,
    tree,
    put,
    hashes,
    release,
    extract,
    grade,
    adapter,
)
from metrics import usage, decision, summary


def save(p, obj):
    tmp = p.with_suffix(p.suffix + ".tmp")
    tmp.write_text(
        json.dumps(obj, ensure_ascii=False, indent=2, sort_keys=True, allow_nan=False)
        + "\n"
    )
    tmp.replace(p)


def schedule(names, seeds):
    require(
        set(names) <= set(NAMES) and len(set(names)) == len(names) > 0, "task selection"
    )
    require(
        len(set(seeds)) == len(seeds) > 0
        and all(type(s) == int and s >= 0 for s in seeds),
        "seeds",
    )
    for run, seed in enumerate(seeds):
        # Latin rotation keeps each client in each slot equally often in a full round.
        order = list(names)
        random.Random(seed).shuffle(order)
        for v in range(1, 5):
            for i, n in enumerate(order):
                j = (i + v + run) % 3
                arms = ARMS if (v + run) % 2 else ARMS[::-1]
                for a in arms[j:] + arms[:j]:
                    uid = f"{seed}-{n}-{v}-{a}"
                    yield dict(
                        uid=uid,
                        arm=a,
                        task=n,
                        stage=v,
                        seed=seed,
                        seconds_limit=(7200 if n == "night" else 3600),
                    )


def fingerprint():
    import platform

    paths = []
    for base, patterns in [
        (ROOT, ["*.py", "cases/*.py", "gold/*.*", "stats/*.py", "local.sh"]),
        (Path(os.environ["LONG_CLIENTS"]), ["runner/*.py", "bench/*.py"]),
        (Path(os.environ["STOCK"]), ["sky-rs", "SOURCE_COMMIT"]),
        (Path(os.environ["TTBRIDGE"]), ["*.py"]),
        (Path(os.environ["SKY_FREEHAND_PACKAGE"]), ["**/*.py", "bin/sky-*"]),
    ]:
        for pattern in patterns:
            group = sorted(p for p in base.glob(pattern) if p.is_file())
            require(group, f"missing resources for {pattern}")
            paths.extend(
                (str(p.relative_to(base)), digest(p.read_bytes())) for p in group
            )
    exe = Path(shutil.which("codex")).resolve()
    return dict(
        sources=digest(dump(paths).encode()),
        image=os.environ["TTIMAGE"],
        codex=digest(exe.read_bytes()),
        cli=subprocess.check_output([exe, "--version"], text=True).strip(),
        machine=platform.platform(),
        python=platform.python_version(),
    )


def register(root, names, seeds, budget):
    require(not root.exists(), "use a new run directory")
    steps = list(schedule(names, seeds))
    version = fingerprint()
    require(0 < budget <= 10000, "invalid budget in USD")
    root.mkdir(parents=True, mode=0o700)
    save(
        root / "plan.json",
        dict(
            version=version, secret=secrets.randbits(96), limit_usd=budget, steps=steps
        ),
    )
    (root / "plan.sha256").write_text(digest((root / "plan.json").read_bytes()) + "\n")
    (root / "slots").mkdir()
    return len(steps)


def read_plan(root):
    data = (root / "plan.json").read_bytes()
    require(digest(data) == (root / "plan.sha256").read_text().strip(), "plan changed")
    return load(data)


def slotpath(root, r):
    return root / "slots" / r["uid"]


def receiver(root, r):
    return slotpath(root, r) / "assessment.json"


def collect(root, plan):
    rows = []
    for r in plan["steps"]:
        p = receiver(root, r)
        if p.exists():
            row = load(p.read_bytes())
            require(all(row[k] == v for k, v in r.items()), "trial drift")
            rows.append(row)
    return rows


def carry(root, r):
    for v in range(r["stage"] - 1, 0, -1):
        p = root / "slots" / f"{r['seed']}-{r['task']}-{v}-{r['arm']}"
        prev = load((p / "assessment.json").read_bytes())
        if prev["protocol"] and prev["marks"].get("scope"):
            files = tree(p / "repo")
            require(hashes(files) == prev["after"], "previous submission drift")
            outputs = extract(r["task"], v, r["seed"], files)
            if outputs:
                return outputs
    return {}


def assess(slot, r, before, result, calls, secret):
    n, v, seed = r["task"], r["stage"], r["seed"]
    require(
        result["arm"] == r["arm"]
        and result["mock"] is False
        and not any(c.get("mock") for c in calls),
        "mock or arm mismatch",
    )
    require(result["calls"] == len(calls), "missing call trace")
    try:
        files = tree(slot / "repo")
    except (ValueError, OSError):
        files = {}
    marks = grade(n, v, seed, files, (secret, seed))
    protocol = bool(
        result["protocol"]
        and bool(calls)
        and result["rc"] == 0
        and result["seconds"] <= r["seconds_limit"]
    )
    if r["arm"] == "clean":
        tools = (
            [load(x) for x in (slot / "tools.jsonl").read_bytes().splitlines()]
            if (slot / "tools.jsonl").exists()
            else []
        )
        protocol = protocol and any(t.get("exit") == 0 for t in tools)
    accounting = usage(calls)
    if (slot / "forward.jsonl").exists():
        forwards = [
            load(l)["id"] for l in (slot / "forward.jsonl").read_bytes().splitlines()
        ]
        completed = [c["id"] for c in calls if c.get("sent") is True]
        if sorted(forwards) != sorted(completed):
            accounting["complete"] = False
    elif calls:
        accounting["complete"] = False
    return dict(
        **r,
        before=hashes(before),
        after=hashes(files),
        marks=marks,
        protocol=protocol,
        route=result.get("route"),
        rc=result["rc"],
        seconds=result["seconds"],
        setup_seconds=result["setup_seconds"],
        usage=accounting,
        receipt=result.get("receipt"),
        calls_sha=digest(dump(calls).encode()),
    )


def measure(root, limit, ack):
    require(limit > 0, "limit")
    plan = read_plan(root)
    require(plan["version"] == fingerprint(), "frozen environment changed")
    lock = (root / "campaign.lock").open("a")
    fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
    engine = adapter()
    from runner import clients, meter, wire

    # Native Sky and SaaS internal limits are unchanged.
    meter.LIMIT.update(parent=180, worker=180)
    require(
        engine.invoke({"probe": b"ok"}, ["cat", "probe"])[:2] == (0, b"ok"),
        "Podman preflight",
    )
    prior = collect(root, plan)
    spent = sum(r["usage"]["total"].get("nano", 0) for r in prior) / 1e9
    unknown = [r["uid"] for r in prior if not r["usage"]["complete"]]
    require(
        not unknown or ack == unknown[-1],
        "unmetered attempt, inspect " + str(unknown[-1:]),
    )
    count = 0
    for r in plan["steps"]:
        if receiver(root, r).exists():
            continue
        slot = slotpath(root, r)
        n, v, seed = r["task"], r["stage"], r["seed"]
        before, outputs = release(n, v, seed, carry(root, r))
        if slot.exists():
            require(
                (slot / "result.json").exists(),
                f"interrupted trial {r['uid']} preserved, no automatic retry",
            )
            result = load((slot / "result.json").read_bytes())
            require(
                load((slot / "before.json").read_bytes()) == hashes(before),
                "baseline drift",
            )
            calls = clients.lines(slot / "calls.jsonl")
        else:
            if spent >= plan["limit_usd"] or count >= limit:
                break
            if count == 0:
                wire.models()
            clients.TIMEOUT = r["seconds_limit"]
            result, _, calls = clients.execute(
                slot, r["arm"], before["TASK.md"].decode(), before, outputs
            )
            count += 1
        row = assess(slot, r, before, result, calls, plan["secret"])
        save(receiver(root, r), row)
        spent += row["usage"]["total"].get("nano", 0) / 1e9
        print(
            r["uid"],
            result["rc"],
            "metered" if row["usage"]["complete"] else "REVIEW",
            flush=True,
        )
        if not row["usage"]["complete"]:
            break
    print("New attempts", count, "known USD", round(spent, 6))


def blind_id(plan, row):
    return digest(dump([plan["secret"], row["uid"], row["after"]]).encode())[:20]


def packet(root, dest):
    plan = read_plan(root)
    rows = collect(root, plan)
    dest.mkdir(parents=True, mode=0o700, exist_ok=False)
    template = {}
    for r in sorted(rows, key=lambda x: blind_id(plan, x)):
        if r["task"] not in NAMES[:2] or decision(r, None) is not None:
            continue
        ticket = blind_id(plan, r)
        files = tree(slotpath(root, r) / "repo")
        require(hashes(files) == r["after"], "changed artifact")
        put(
            dest / ticket,
            {
                **files,
                "RUBRIC.txt": (
                    "\n".join(case(r["task"]).RUBRIC[: r["stage"]])
                ).encode(),
            },
        )
        template[ticket] = dict(
            application=None,
            evidence=None,
            transfer=None,
            specific=None,
            fatal=None,
            reason="",
        )
    save(dest / "ratings.json", template)
    shutil.copyfile(ROOT / "REVIEW.md", dest / "REVIEW.md")
    print(len(template), "blind reviews required per reviewer")


def report(root):
    plan = read_plan(root)
    rows = collect(root, plan)
    ratings = [
        load(p.read_bytes())
        for p in [root / "judge1.json", root / "judge2.json"]
        if p.is_file()
    ]
    for r in rows:
        ticket = blind_id(plan, r)
        votes = [sheet[ticket] for sheet in ratings if ticket in sheet]
        r["pass"] = decision(r, votes if len(votes) == 2 else None)
    stats = summary(rows, len(plan["steps"]) // 3)
    save(root / "summary.json", stats)
    with (root / "attempts.csv").open("w", newline="") as stream:
        writer = csv.writer(stream)
        writer.writerow(
            "task stage seed arm rc protocol artifact strict seconds setup_s calls input cached output known_usd complete".split()
        )
        for r in rows:
            u = r["usage"]["total"]
            writer.writerow(
                [r[k] for k in ("task", "stage", "seed", "arm", "rc", "protocol")]
                + [
                    all(r["marks"].values()),
                    r["pass"],
                    r["seconds"],
                    r["setup_seconds"],
                ]
                + [u.get(k) for k in ("calls", "input", "cached", "output")]
                + [u["nano"] / 1e9 if "nano" in u else None, r["usage"]["complete"]]
            )
    print(
        "attempts",
        len(rows),
        "/",
        len(plan["steps"]),
        "judged triples",
        stats["judged"],
        "cost triples",
        stats["matched_cost"],
    )
    for a, g in stats["arms"].items():
        print(
            a,
            "strict",
            g["strict"],
            "review pending",
            g["pending"],
            "matched USD",
            g["usd"],
        )


def regrade(root):
    plan = read_plan(root)
    require(plan["version"] == fingerprint(), "environment drift")
    rows = collect(root, plan)
    for r in rows:
        p = slotpath(root, r)
        request = next(x for x in plan["steps"] if x["uid"] == r["uid"])
        before, _ = release(r["task"], r["stage"], r["seed"], carry(root, r))
        raw = p / "calls.jsonl"
        calls = [load(l) for l in raw.read_bytes().splitlines()] if raw.exists() else []
        require(
            assess(
                p,
                request,
                before,
                load((p / "result.json").read_bytes()),
                calls,
                plan["secret"],
            )
            == r,
            "regrade mismatch " + r["uid"],
        )
    print("regraded", len(rows))
