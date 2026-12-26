"""Counters for paired three-arm experiments. No imputation for an unobserved call."""

from collections import defaultdict, Counter
from stats.paired import interval
from suite import ARMS, require, NAMES


# Scenario rates in thousandths of USD per million tokens.
def usage(calls):
    roles = defaultdict(Counter)
    ids = set()
    missing = 0
    for call in calls:
        role = call.get("role")
        cid = call.get("id")
        require(cid and cid not in ids, "duplicate/missing call id")
        ids.add(cid)
        usage = call.get("usage") or {}
        u, c, o = (
            usage.get("input_tokens"),
            (usage.get("input_tokens_details") or {}).get("cached_tokens"),
            usage.get("output_tokens"),
        )
        row = roles[role or "unclassified"]
        row["calls"] += 1
        if (
            call.get("error")
            or call.get("exception")
            or call.get("http") != 200
            or call.get("state") != "completed"
        ):
            row["errors"] += 1
        if (
            role not in ("parent", "worker")
            or call.get("mock")
            or call.get("unexpected")
            or call.get("sent") is not True
            or not all(type(v) == int and v >= 0 for v in (u, c, o))
            or c > u
        ):
            missing += 1
            continue
        p, q, r = (
            ((4000, 200, 15000) if u > 272000 else (2000, 100, 10000))
            if role == "parent"
            else (150, 3, 600)
        )
        row.update(
            input=u,
            cached=c,
            output=o,
            nano=(u - c) * p + c * q + o * r,
            uncached_nano=u * p + o * r,
        )
    total = Counter()
    for part in roles.values():
        total.update(part)
    return dict(
        total=dict(total),
        roles=dict(roles),
        missing=missing,
        complete=bool(calls) and missing == 0,
    )


def decision(row, ratings):
    if not row["protocol"] or not all(row["marks"].values()):
        return 0
    if row["task"] not in NAMES[:2]:
        return 1
    if ratings is None:
        return None
    require(len(ratings) == 2, "need two raters")
    for r in ratings:
        require(
            set(r)
            == {"application", "evidence", "transfer", "specific", "reason", "fatal"},
            "rating keys",
        )
        require(
            type(r["fatal"]) is bool
            and type(r["reason"]) is str
            and r["reason"].strip(),
            "review evidence",
        )
        require(
            all(
                type(r[k]) is int and 0 <= r[k] <= 4
                for k in ("application", "evidence", "transfer", "specific")
            ),
            "rating",
        )
    return int(
        all(
            not r["fatal"]
            and min(r[k] for k in ("application", "evidence", "transfer", "specific"))
            >= 3
            for r in ratings
        )
    )


def summary(rows, expected):
    by = defaultdict(dict)
    for r in rows:
        key = (r["task"], r["seed"], r["stage"])
        require(r["arm"] not in by[key], "duplicate trial")
        by[key][r["arm"]] = r
    triples = [g for g in by.values() if set(g) == set(ARMS)]
    judged = [g for g in triples if all(r["pass"] is not None for r in g.values())]
    paid = [g for g in judged if all(r["usage"]["complete"] for r in g.values())]
    out = dict(
        expected_per_arm=expected,
        triples=len(triples),
        judged=len(judged),
        matched_cost=len(paid),
        arms={},
    )
    for arm in ARMS:
        mine = [r for r in rows if r["arm"] == arm]
        all_usage = Counter()
        roles = defaultdict(Counter)
        for r in mine:
            all_usage.update(r["usage"]["total"])
            for name, part in r["usage"]["roles"].items():
                roles[name].update(part)
        wins = sum(g[arm]["pass"] for g in paid)
        nano = sum(g[arm]["usage"]["total"]["nano"] for g in paid)
        base = sum(g["clean"]["usage"]["total"]["nano"] for g in paid)
        pairs = defaultdict(list)
        cost_pairs = defaultdict(list)
        for g in judged:
            pairs[g[arm]["task"]].append(g[arm]["pass"] - g["clean"]["pass"])
        for g in paid:
            cost_pairs[g[arm]["task"]].append(
                (
                    g[arm]["usage"]["total"]["nano"]
                    - g["clean"]["usage"]["total"]["nano"]
                )
                / 1e9
            )
        full = defaultdict(list)
        for g in sorted(judged, key=lambda g: g[arm]["stage"]):
            full[g[arm]["task"], g[arm]["seed"]].append(g[arm]["pass"])
        # Final delivery, recoveries and broken releases are separate from an unbroken run.
        complete = [series for series in full.values() if len(series) == 4]
        out["arms"][arm] = dict(
            final_success=sum(series[-1] for series in complete),
            recovered=sum(series[-1] and sum(series) < 4 for series in complete),
            regressions=sum(
                sum(a > b for a, b in zip(series, series[1:])) for series in complete
            ),
            matched_seconds=round(sum(g[arm]["seconds"] for g in paid), 3),
            no_cache_usd=sum(g[arm]["usage"]["total"]["uncached_nano"] for g in paid)
            / 1e9
            if paid
            else None,
            timeouts=sum(r.get("rc") == 124 for r in mine),
            attempts=len(mine),
            artifact=sum(all(r["marks"].values()) for r in mine),
            protocol=sum(r["protocol"] for r in mine),
            pending=sum(r["pass"] is None for r in mine),
            strict=sum(g[arm]["pass"] for g in judged),
            projects_4_of_4=sum(sum(v) == 4 for v in full.values()),
            complete_projects=sum(len(v) == 4 for v in full.values()),
            by_task={
                t: [
                    sum(g[arm]["pass"] for g in judged if g[arm]["task"] == t),
                    sum(g[arm]["task"] == t for g in judged),
                ]
                for t in NAMES
            },
            elapsed_s=round(sum(g[arm]["seconds"] for g in triples), 3),
            known_all=dict(all_usage),
            roles=dict(roles),
            incomplete_usage=sum(not r["usage"]["complete"] for r in mine),
            known_cache_pct=100 * all_usage["cached"] / all_usage["input"]
            if all_usage["input"]
            else None,
            usd=nano / 1e9 if paid else None,
            usd_per_pass=nano / 1e9 / wins if wins else None,
            matched_pass=wins,
            savings_pct=100 * (base - nano) / base if base else None,
            delta_pass_vs_clean=interval(list(pairs.values())) if pairs else None,
            delta_usd_vs_clean=interval(list(cost_pairs.values()))
            if cost_pairs
            else None,
        )
    return out
