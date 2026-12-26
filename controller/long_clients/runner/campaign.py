"""Bounded first attempts. Resume consumes receipts, never resubmits a partial attempt."""

import argparse
import concurrent.futures
import fcntl
import json
import os
from pathlib import Path
import threading
import time
import traceback
from bench.grade import evaluate
from bench.isolation import invoke
from bench.suite import ROOT, diff, digest, material, read, save, sha
from .clients import execute, lines, safe_tree
from .plan import LIMITS, REG, check
from . import wire

WORK = Path(os.environ["D"])
STATE = WORK / "slots"
stop = threading.Event()
mutex = threading.Lock()


def current_usage():
    requests, tokens, cash, unknown = 0, 0, 0, 0
    for p in STATE.glob("*/calls.jsonl"):
        for r in lines(p):
            if r["mock"] or r["sent"] is False:
                continue
            requests += 1
            u = r.get("usage") or {}
            i, o = u.get("input_tokens"), u.get("output_tokens")
            if i is None or o is None:
                unknown += 1
                continue
            h = (u.get("input_tokens_details") or {}).get("cached_tokens") or 0
            tokens += i + o
            a, b, c = (
                (300, 6, 1200)
                if r["role"] == "worker"
                else (2000, 100, 10000)
                if i <= 272000
                else (4000, 200, 15000)
            )
            cash += (i - h) * a + h * b + o * c
    return dict(requests=requests, tokens=tokens, ceiling_usd=round(cash / 1e9, 6), incomplete=unknown)


def status():
    progress = [read(p) for p in STATE.glob("*/graded.json")]
    print(
        json.dumps(
            dict(
                completed=len(progress),
                passed=sum(r["strict"] for r in progress),
                active=sum(1 for p in STATE.iterdir() if p.is_dir() and not (p / "graded.json").exists()),
                **current_usage(),
            )
        ),
        flush=True,
    )


def halt(reason):
    stop.set()
    print("REVIEW", reason, flush=True)


def permit():
    if stop.is_set() or (WORK / "pause").exists():
        return False
    with mutex:
        usage = current_usage()
        if (
            usage["tokens"] >= LIMITS["review_tokens"]
            or usage["requests"] >= LIMITS["review_calls"]
            or usage["ceiling_usd"] >= LIMITS["review_cost_usd"]
        ):
            halt("meter")
        if time.time() - read(WORK / "begin.json")["at"] > 3600 * LIMITS["review_hours"]:
            halt("wall")
        if usage["incomplete"] > 0 and not (WORK / "allow-incomplete").is_file():
            halt("missing usage")
    return not stop.is_set()


def slot_name(name, arm, phase):
    return f"{name[:2]}-{phase}-{arm}"


def step(plan, name, phase, arm, prior):
    slot = STATE / slot_name(name, arm, phase)
    task, before, scope = material(name, phase, prior)
    if (slot / "graded.json").exists():
        row = read(slot / "graded.json")
        after = safe_tree(slot / "repo")
        assert row["changes"] == diff(before, after)
    else:
        if not permit():
            return None
        if (slot / "result.json").exists():
            row = read(slot / "result.json")
            after = safe_tree(slot / "repo")
            calls = lines(slot / "calls.jsonl")
        elif slot.exists():
            raise ValueError("partial slot must be reconciled before continuing")
        else:
            print("START", slot.name, flush=True)
            row, after, calls = execute(slot, arm, task, before, scope)
        assert not row["mock"] and row["arm"] == arm and row["changes"] == diff(before, after)
        assert row["prompt_sha"] == plan["cases"][name]["prompts"][phase - 1][arm]
        started = time.monotonic()
        grade = evaluate(name, phase, before, after, scope)
        assert len(calls) == len({c["id"] for c in calls})
        sent = {c["id"] for c in lines(slot / "forward.jsonl")}
        assert all(not c["mock"] for c in calls)
        assert sent == {c["id"] for c in calls if c["sent"] is not False}
        row.update(
            grade,
            case=name,
            phase=phase,
            key=slot.name,
            grading_seconds=round(time.monotonic() - started, 4),
            input_digest=sha(json.dumps({k: sha(v) for k, v in before.items()}, sort_keys=True)),
            strict=bool(row["protocol"] and all(grade[k] for k in ("scope", "public", "hidden"))),
        )
        save(slot / "graded.json", row)
        print(
            "DONE",
            slot.name,
            row["strict"],
            row["seconds"],
            len(calls),
            row.get("route", "-"),
            [k for k, v in grade["checks"].items() if not v][:9],
            flush=True,
        )
        if (
            (slot / "engine-outage").exists()
            or not calls
            or any(c.get("exception") or c.get("unexpected") for c in calls)
            or row["rc"] == 124
        ):
            halt("inspect " + slot.name)
    if row["protocol"] and row["scope"] and row["public"]:
        return {k: after[k] for k in scope}
    return None


def group(plan, item):
    name = item["case"]
    try:
        for arm in item["order"]:
            if stop.is_set():
                return
            prior = step(plan, name, 1, arm, None)
            if prior is not None and plan["cases"][name]["stages"] == 2:
                step(plan, name, 2, arm, prior)
    except Exception:
        halt(name)
        (WORK / ("issue-" + name + ".txt")).write_text(traceback.format_exc())
        raise


def run(max_blocks=None):
    os.umask(0o077)
    assert not WORK.is_relative_to(ROOT)
    STATE.mkdir(mode=0o700, parents=True, exist_ok=True)
    with (WORK / "measurement.lock").open("a") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        plan = check()
        if invoke({}, ["python3", "-I", "-B", "-c", "assert 1+1 == 2"])[0] != 0:
            raise RuntimeError("sandbox preflight")
        wire.models()
        start = WORK / "begin.json"
        if not start.exists():
            if any(STATE.iterdir()):
                raise RuntimeError("folder not empty")
            save(start, {"at": time.time(), "registration": digest(REG)})
        assert read(start)["registration"] == digest(REG)
        with concurrent.futures.ThreadPoolExecutor(LIMITS["concurrent"]) as pool:
            list(pool.map(lambda block: group(plan, block), plan["schedule"][:max_blocks]))
        status()
        return int(stop.is_set())


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--status", action="store_true")
    ap.add_argument("--measure", action="store_true")
    ap.add_argument("--first-blocks", type=int)
    args = ap.parse_args()
    if args.status:
        status()
    elif args.measure:
        raise SystemExit(run(args.first_blocks))
    else:
        ap.print_help()
