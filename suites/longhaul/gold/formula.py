import re
import sys
from functools import lru_cache


@lru_cache(maxsize=40000)
def parse(src):
    it = iter(
        [
            (m.group(), m.start())
            for m in re.finditer(r"[a-z][a-z_0-9]*|[0-9]+|[A-Z]+|[^ ]", src)
        ]
        + [("", len(src))]
    )
    token, pos = next(it)
    refs = set()

    def eat(w):
        nonlocal token, pos
        if w != token:
            raise ValueError
        token, pos = next(it)

    def expr(minimum=0):
        op = token
        if op == "-":
            eat(op)
            node = ("neg", expr(3))
        elif op == "(":
            eat(op)
            node = expr()
            eat(")")
        elif op in ("IF", "TRY"):
            eat(op)
            eat("(")
            args = [expr()]
            for _ in range(2 if op == "IF" else 1):
                eat(",")
                args.append(expr())
            eat(")")
            node = (op, *args)
        elif op.isdigit():
            eat(op)
            node = ("num", int(op))
        elif op.islower():
            eat(op)
            refs.add(op)
            node = ("ref", op)
        else:
            raise ValueError
        while (
            prio := {"+": 1, "-": 1, "*": 2, "/": 2, "%": 2}.get(token, -1)
        ) >= minimum:
            op = token
            eat(op)
            node = (op, node, expr(prio + 1))
        return node

    try:
        tree = expr()
        if token:
            raise ValueError
        return tree, refs
    except ValueError:
        return ("err", "SYNTAX:" + str(pos)), set()


def read(defs, root):
    stack = set()
    visited = {}
    cache = {}
    loops = 0

    def var(x):
        nonlocal loops
        visited[x] = 1
        if x not in defs:
            return "MISS:" + x
        if x in stack:
            loops += 1
            return "LOOP"
        if x in cache:
            return cache[x]
        stack.add(x)
        start = loops
        ans = calc(parse(defs[x])[0])
        stack.remove(x)
        if loops == start:
            cache[x] = ans
        return ans

    def limited(x):
        return x if abs(x) <= 10**12 else "RANGE"

    def calc(tree):
        op, x, *rest = tree
        if op == "err":
            return x
        if op == "num":
            return limited(x)
        if op == "ref":
            return var(x)
        a = calc(x)
        if op == "TRY":
            return calc(rest[0]) if isinstance(a, str) else a
        if isinstance(a, str):
            return a
        if op == "neg":
            return -a
        if op == "IF":
            return calc(rest[0 if a else 1])
        b = calc(rest[0])
        if isinstance(b, str):
            return b
        if op == "+":
            return limited(a + b)
        if op == "-":
            return limited(a - b)
        if op == "*":
            return limited(a * b)
        if not b:
            return "ZERO"
        q = abs(a) // abs(b) * (-1 if a * b < 0 else 1)
        return q if op == "/" else a - q * b

    return [var(root), list(visited)]


def solve(d):
    sys.setrecursionlimit(100000)
    defs = d["defs"]
    saved = {}
    out = []
    for op, x, *args in d["ops"]:
        if op == "get":
            out.append(read(defs, x)[0])
        elif op == "trace":
            out.append(read(defs, x))
        elif op == "save":
            saved[x] = defs
            out.append(None)
        elif op == "diff":
            y, names = args
            diff = []
            for name in names:
                a = read(saved[x], name)
                b = read(saved[y], name)
                if a != b:
                    diff.append([name, a, b])
            out.append(diff)
        else:
            if op == "patch":
                errs = sorted(
                    [name, parse(s)[0][1]]
                    for name, s in x.items()
                    if s is not None and parse(s)[0][0] == "err"
                )
                if errs:
                    out.append(errs)
                    continue
                new = {i: v for i, v in (defs | x).items() if v is not None}
            else:
                new = saved[x]
            changed = {i for i in defs.keys() | new.keys() if defs.get(i) != new.get(i)}
            back = {}
            for table in (defs, new):
                for i, s in table.items():
                    for dep in parse(s)[1]:
                        back.setdefault(dep, set()).add(i)
            todo = list(changed)
            for i in todo:
                for j in back.get(i, ()):
                    if j not in changed:
                        changed.add(j)
                        todo.append(j)
            out.append(sorted(changed))
            defs = new
    return out
