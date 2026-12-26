from collections import defaultdict, deque


def solve(d):
    ans = []
    for q, u, a, v, t in sorted(d["probes"]):

        def active(name):
            rev = {}
            for row in sorted(d[name], key=lambda row: (row[2], row[0])):
                if row[2] <= t:
                    rev[row[1]] = row
            return [x for x in rev.values() if not x[5] and x[3] <= v < x[4]]

        def walk(name, start):
            links = defaultdict(set)
            for *_, x, y in active(name):
                links[x].add(y)
            todo = deque([[start]])
            paths = {}
            while todo:
                p = todo.popleft()
                x = p[-1]
                if x in paths:
                    continue
                paths[x] = p
                for y in sorted(links[x]):
                    todo.append(p + [y])
            return paths

        us = walk("members", u)
        ob = walk("parents", a)
        rules = []
        for _, i, _, _, _, _, x, y, b, h in active("grants"):
            if x in us and y in ob:
                rules.append((-h, len(us[x]) + len(ob[y]), len(ob[y]), b, i, x, y))
        rules.sort()
        vals = [q, 0, None, None, None, 0, None, None, None]
        if rules:
            _, _, _, b, i, x, y = rules[0]
            vals = [
                q,
                b,
                i,
                len(us[x]) - 1,
                len(ob[y]) - 1,
                len(rules),
                "/".join(map(str, us[x])),
                "/".join(map(str, ob[y])),
                next((z[4] for z in rules if z[3] != b), None),
            ]
        ans.append(vals[: [0, 3, 4, 6, 9][d["v"]]])
    return ans
