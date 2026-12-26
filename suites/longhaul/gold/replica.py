from collections import defaultdict


def solve(d):
    ops = {x[0]: x for x in d["ops"]}
    pos = {(x[1], x[2]): x[0] for x in ops.values()}
    pre = {
        i: set(ds) | ({pos[a, s - 1]} if s > 1 else set())
        for i, a, s, ds, *_ in ops.values()
    }
    children = defaultdict(list)
    for i, parents in pre.items():
        for j in parents:
            children[j].append(i)
    order = [i for i in pre if not pre[i]]
    left = {i: len(ps) for i, ps in pre.items()}
    stamps = {}
    anc = {}
    bits = {i: 1 << j for j, i in enumerate(ops)}
    for i in order:
        stamps[i] = (1 + max((stamps[j][0] for j in pre[i]), default=0), ops[i][1], i)
        anc[i] = bits[i]
        for j in pre[i]:
            anc[i] |= anc[j]
        for j in children[i]:
            left[j] -= 1
            if left[j] == 0:
                order.append(j)
    ranked = sorted(order, key=stamps.get, reverse=True)

    def state(ready):
        disabled = set()
        deleted = set()
        edits = defaultdict(list)
        nodes = []
        anchors = {}
        for i in ranked:
            if i not in ready:
                continue
            kind, t, v = ops[i][4:]
            if kind == "ins":
                nodes.append(i)
            elif i in disabled:
                continue
            if kind == "undo":
                disabled.add(t)
            if kind == "del":
                deleted.add(t)
            if kind in ("ins", "set"):
                edits[i if kind == "ins" else t].append(i)
            if kind in ("ins", "move"):
                x, y = (i, t) if kind == "ins" else (t, v)
                if x in anchors:
                    continue
                j = y
                while j in anchors:
                    j = anchors[j]
                if j != x:
                    anchors[x] = y
        tree = defaultdict(list)
        for i in reversed(nodes):
            tree[anchors.setdefault(i, 0)].append(i)
        stack = tree[0][:]
        clips = []
        conflicts = []
        while stack:
            i = stack.pop()
            stack.extend(tree[i])
            if i in disabled or i in deleted:
                continue
            clips.append([i, ops[edits[i][0]][-1]])
            mask = 0
            keep = []
            for j in edits[i]:
                if not bits[j] & mask:
                    keep.append(j)
                mask |= anc[j]
            if len(keep) > 1:
                conflicts.append([i, keep])
        return (
            clips,
            sorted(conflicts),
            sorted(disabled),
            sorted([i, j] for i, j in anchors.items()),
        )

    ans = []
    for x, audit in d["cuts"]:
        seen = {x[0] for x in d["ops"][:x]}
        ready = set()
        for i in order:
            if i in seen and pre[i] <= ready:
                ready.add(i)
        clips, c, f, a = state(ready)
        z = dict(pending=sorted(seen - ready), clips=clips)
        if d["v"] >= 2:
            z.update(conflicts=c)
        if d["v"] >= 3:
            z.update(disabled=f)
        if d["v"] >= 4:
            old = dict(clips)
            new = state({i for i in ready if not anc[i] & bits[audit]})[0]
            z.update(anchors=a, impact=[i for i, v in new if old.get(i) != v])
        ans.append(z)
    return ans
