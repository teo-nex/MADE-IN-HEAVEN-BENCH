from collections import defaultdict, Counter
from fractions import Fraction


def finals(rows):
    g = defaultdict(set)
    for x in rows:
        g[x[0]].add(tuple(x))
    return {
        i: [list(x) for x in s if x[1] == max(y[1] for y in s)] for i, s in g.items()
    }


def solve(d):
    k = d["v"]
    aux = finals(d.get("backup", []))
    runs = {(t, a): [0] * (5 + (k >= 2)) for t, a, *_ in d["runs"]}
    issues = []
    alloc = Counter()
    for i, rs in finals(d["ledger"]).items():
        x = rs[0]
        _, rev, t, a, role, m, ts = x[:7]
        z = runs[t, a]
        z[0] += 1
        why = "conflict" if len(rs) > 1 else None
        if not why and len(aux.get(i, [])) == 1:
            y = aux[i][0]
            if x[:7] == y[:7]:
                for j in range(7, 10):
                    if x[j] is None:
                        x[j] = y[j]
                    elif y[j] is not None and x[j] != y[j]:
                        why = "conflict"
        u, c, o = x[-3:]
        if not why:
            if None in (u, c, o):
                why = "missing"
            elif min(u, c, o) < 0 or c > u:
                why = "invalid"
        if why:
            issues.append([i, why])
            z[1] += 1
            continue
        for j, b in enumerate((u, c, o)):
            z[2 + j] += b
        if k < 2:
            continue
        _, _, p, q, s = max(v for v in d["prices"] if v[0] == m and v[1] <= ts)
        cost = round(Fraction((u - c) * p + c * q + o * s, 1000))
        z[5] += cost
        if k < 3:
            continue
        w = Counter()
        for center, h in d["weights"].get(i, [["CORE", 1]]):
            w[center] += h
        quota = {j: Fraction(cost * v, sum(w.values())) for j, v in w.items()}
        rem = cost - sum(map(int, quota.values()))
        for j, name in enumerate(
            sorted(w, key=lambda name: (-(quota[name] % 1), name))
        ):
            alloc[a, role, name] += int(quota[name]) + (j < rem)
    ans = dict(runs=sorted([*i, *v] for i, v in runs.items()), issues=sorted(issues))
    if k >= 3:
        ans["allocation"] = sorted([*i, v] for i, v in alloc.items())
    if k == 4:
        tasks = {
            t
            for t, _ in runs
            if all(
                (t, b) in runs and runs[t, b][0] and not runs[t, b][1] for b in "ABC"
            )
        }
        total = {a: sum(runs[t, a][5] for t in tasks) for a in "ABC"}
        paired = []
        sense = []

        def sign(x):
            return (x > 0) - (x < 0)

        for a in "ABC":
            times = sorted(ms for t, b, _, ms in d["runs"] if b == a and t in tasks)
            wins = sum(
                1
                for t, b, status, _ in d["runs"]
                if b == a and t in tasks and status == "OK"
            )
            gap = total["A"] - total[a]
            paired.append(
                [
                    a,
                    len(times),
                    wins,
                    total[a],
                    sum(times),
                    round(Fraction(total[a], wins)) if wins else None,
                    round(Fraction(gap * 10**6, total["A"])) if total["A"] else None,
                    times[(95 * len(times) - 1) // 100] if times else None,
                ]
            )
            for t in tasks:
                if sign(gap) != sign(gap - runs[t, "A"][5] + runs[t, a][5]):
                    sense.append([t, a])
        ans.update(paired=paired, sensitivity=sorted(sense))
    return ans
