from copy import deepcopy

try:
    from gold import replica, access, formula, dispatch
except ImportError:
    import replica
    import archive as access
    import formula
    import dispatch


def scenario(d):
    timeline = replica.solve(d["replica"])
    rights = access.solve(d["access"])
    last = timeline[-1]
    enabled = {x[0] for x in rights if x[1]}
    dispute = {x[0] for x in last["conflicts"]}
    dec = []
    for i, _ in last["clips"]:
        q = d["links"][str(i)]
        dec.append(
            [
                i,
                q,
                "DENY" if q not in enabled else "CONFLICT" if i in dispute else "READY",
            ]
        )
    out = dict(timeline=timeline, rights=rights, decisions=dec)
    if d["v"] >= 2:
        f = deepcopy(d["formula"])
        for name, label in zip(["nr", "nd", "nc"], ["READY", "DENY", "CONFLICT"]):
            f["defs"][name] = str(sum(x[2] == label for x in dec))
        f["ops"].append(["trace", "gate"])
        res = formula.solve(f)
        count = res[-1][0]
        ready = [i for i, _, s in dec if s == "READY"]
        out.update(
            policy=res,
            selected=ready[:count] if type(count) == int and count > 0 else [],
        )
    if d["v"] >= 3:
        dist = deepcopy(d["dispatch"])
        for i in out["selected"]:
            dist["jobs"][i % len(dist["jobs"])][3] += 7
        out.update(plan=dispatch.solve(dist))
    return out


def solve(d):
    out = scenario(d)
    if d["v"] < 4:
        return out
    out["shocks"] = []
    for x, g in d["shocks"]:
        sub = deepcopy(d)
        rep = sub["replica"]
        ops = rep["ops"]
        gone = {x}
        while True:
            actors = [(a, s) for i, a, s, *_ in ops if i in gone]
            after = {
                i
                for i, a, s, ds, *_ in ops
                if gone.intersection(ds) or any(t == a and p <= s for t, p in actors)
            }
            if after <= gone:
                break
            gone.update(after)
        rep["ops"] = [z for z in ops if z[0] not in gone]
        rep["cuts"] = [[len(rep["ops"]), rep["ops"][0][0]]]
        sub["access"]["grants"] = [r for r in sub["access"]["grants"] if r[1] != g]
        fresh = scenario(sub)
        a, b = [
            {i: s for i, q, s in response["decisions"]} for response in (out, fresh)
        ]
        changes = sorted(i for i in a.keys() | b.keys() if a.get(i) != b.get(i))
        out["shocks"].append(
            [
                changes,
                fresh["selected"],
                fresh["plan"]["value"] - out["plan"]["value"],
                fresh["plan"]["routes"],
            ]
        )
    return out
