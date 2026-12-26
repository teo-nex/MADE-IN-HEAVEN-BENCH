from collections import defaultdict


def solve(d):
    bans = defaultdict(list)
    for a, b, x, y in sorted(d["bans"]):
        bans[a, b].append((x, y))

    def go(a, b, t):
        for x, y in bans[a, b]:
            if x <= t < y:
                t = y
        return t + d["travel"][a][b]

    states = {0: (0, [])}
    value = {0: 0}
    for start, end, cap in d["crews"]:
        routes = {0: (start, [])}
        seen = {}

        # Lexical DFS: a no-later prefix visited before this one also wins all ties.
        def dfs(mask, prev, t, path, score):
            if seen.get((mask, prev), 10**9) <= t:
                return
            seen[mask, prev] = t
            back = go(prev, 0, t)
            if back <= end:
                routes[mask] = min(routes.get(mask, (10**9, [])), (back, path))
                value[mask] = score
            for i, (l, h, duration, v, need, requires) in enumerate(d["jobs"], 1):
                if (
                    mask >> i & 1
                    or need & ~cap
                    or any(not (mask >> p & 1) for p in requires)
                ):
                    continue
                fin = max(l, go(prev, i, t)) + duration
                if fin <= min(end, h):
                    dfs(mask | 1 << i, i, fin, path + [i], score + v)

        dfs(0, 0, start, [], 0)
        nxt = {}
        for m, (t, p) in states.items():
            for n, (s, q) in routes.items():
                if m & n:
                    continue
                u = m | n
                if u not in nxt or (t + s, p + [q]) < nxt[u]:
                    nxt[u] = (t + s, p + [q])
                    value[u] = value[m] + value[n]
        states = nxt
    ranked = sorted((-value[m], t, p, m) for m, (t, p) in states.items())

    def pack(row):
        return dict(value=-row[0], finish=row[1], routes=row[2])

    best = ranked[0]
    ans = pack(best)
    if d["v"] == 4:
        common = best[3]
        for a in ranked:
            if a[:2] != best[:2]:
                break
            common &= a[3]
        missing = []
        critical = []
        for i in range(1, len(d["jobs"]) + 1):
            if common >> i & 1:
                critical.append(i)
            if not best[3] >> i & 1:
                missing.append(
                    [i, next((pack(x) for x in ranked if x[3] >> i & 1), None)]
                )
        ans.update(critical=critical, rescue=missing)
    return ans
