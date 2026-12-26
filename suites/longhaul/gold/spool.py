def solve(d):
    jobs = {a[0]: a[:] for a in d["seed"]}
    seen = {}
    out = []

    def snapshot():
        return sorted(x[:] for x in jobs.values())

    def free(x):
        x[3] = "dead" if x[4] >= 3 else "ready"
        x[5:] = [None, None]

    def perform(c):
        op = c["op"]
        j = c.get("job")
        x = jobs.get(j)
        if op == "add":
            if x:
                return "EXISTS"
            jobs[j] = [j, c["priority"], c["due"], "ready", 0, None, None]
            return "OK"
        if op in ("take", "sweep"):
            valid = sorted(
                (y for y in jobs.values() if y[3] == "ready" and y[2] <= t),
                key=lambda y: (-y[1], y[2], y[0]),
            )
            result = []
            for y in valid[: c.get("limit", 1)]:
                y[3] = "lease"
                y[4] += 1
                y[5] = f"{y[0]}/{y[4]}/{c['worker']}"
                y[6] = t + c["ttl"]
                result.append([y[0], y[5], y[6]])
            return result if op == "sweep" else (result or [None])[0]
        if op == "batch":
            old = snapshot()
            for i, item in enumerate(c["items"]):
                v = perform(item)
                if v != "OK":
                    jobs.clear()
                    jobs.update({x[0]: x for x in old})
                    return [i, v]
            return "OK"
        if not x or x[3] != "lease" or x[5] != c["token"]:
            return "STALE"
        free(x)
        if op == "done":
            x[3] = "done"
        else:
            x[2] = t + 2 ** x[4]
        return "OK"

    for mode, c in d["log"]:
        i = c["id"]
        t = c["t"]
        if mode == "before":
            out.append(snapshot())
        if i not in seen:
            if d["v"] >= 2:
                for x in jobs.values():
                    if x[3] == "lease" and x[6] <= t:
                        free(x)
            seen[i] = (c, perform(c))
        a, v = seen[i]
        if a != c:
            v = "CONFLICT"
        if mode == "after":
            out.append(snapshot())
        out.append([v, v] if mode == "race" else v)
    return out + [snapshot()]
