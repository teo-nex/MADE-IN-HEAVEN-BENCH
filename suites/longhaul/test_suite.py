"""Offline checks for grading contracts, independent small oracles and accounting."""

import unittest
import random
from collections import Counter
from itertools import permutations
from tempfile import TemporaryDirectory
from pathlib import Path
from suite import (
    digest,
    NAMES,
    ARMS,
    case,
    control,
    dump,
    extract,
    grade,
    load,
    release,
    samples,
    gold,
    put,
)
from campaign import schedule, save, packet, assess, carry
from metrics import usage, decision, summary


class Longhaul(unittest.TestCase):
    def test_schedule(self):
        plan = list(schedule(NAMES, [37]))
        self.assertEqual(len(plan), 108)
        self.assertEqual(len(set(x["uid"] for x in plan)), 108)
        self.assertEqual(
            set(Counter((i % 3, x["arm"]) for i, x in enumerate(plan)).values()), {12}
        )
        self.assertEqual(sum(r["seconds_limit"] for r in plan), 120 * 3600)
        for pos in range(0, len(plan), 3):
            triple = plan[pos : pos + 3]
            self.assertEqual(
                len({(r["task"], r["seed"], r["stage"]) for r in triple}), 1
            )
            self.assertEqual(set(r["arm"] for r in triple), set(ARMS))

    def test_scope_and_carry(self):
        for n in NAMES:
            prev = {}
            for v in range(1, 5):
                files, scope = release(n, v, 37, prev)
                self.assertTrue(prev.items() <= files.items())
                self.assertLessEqual(len(scope), 12)
                self.assertLessEqual(sum(map(len, files.values())), 480 * 1024)
                self.assertTrue(
                    all(b"from gold" not in b for b in release(n, v, 37)[0].values())
                )
                with self.assertRaises(ValueError):
                    extract(n, v, 37, files | {"unexpected": b"a"})
                with self.assertRaises(ValueError):
                    extract(n, v, 37, files | {"TASK.md": b"a"})
                prev = {p: b"prior work" for p in scope}

    def test_paired_hidden_seed(self):
        from unittest.mock import patch
        from suite import hidden

        with TemporaryDirectory() as tmp:
            r = next(schedule(["access"], [37]))
            before, _ = release("access", 1, 37)
            slot = Path(tmp)
            put(slot / "repo", before | control("access", 1, 37))
            result = dict(
                arm=r["arm"],
                mock=False,
                protocol=False,
                rc=124,
                seconds=3600,
                setup_seconds=0,
                calls=0,
            )
            with patch("suite.adapter") as engine:
                engine.return_value.invoke.return_value = (1, b"", b"", {})
                row = assess(slot, r, before, result, [], 5)
            self.assertFalse(row["marks"]["hidden-1"])
            self.assertNotEqual(
                hidden("access", 1, (5, 37)), hidden("access", 1, (5, 38))
            )
            self.assertEqual(decision(row, None), 0)

    def test_strict_json(self):
        for v in ['{"a":1,"a":2}', "NaN", "Infinity"]:
            with self.assertRaises(ValueError):
                load(v)
        self.assertNotEqual(dump(1), dump(True))

    def test_adversarial(self):
        bad = release("prompt", 1, 37)[0] | control("prompt", 1, 37)
        bad["rules.json"] = b'{"1":[["********","ALLOW"]]}'
        self.assertFalse(grade("prompt", 1, 37, bad, 9)["1-unseen"])
        for n in NAMES[2:]:
            a = samples(n, 1, 1)
            b = samples(n, 1, 2)
            self.assertNotEqual(a, b)
            self.assertEqual(a, samples(n, 1, 1))

    def test_golden_arithmetic(self):
        q = dict(
            v=2,
            defs=dict(
                a="-7/3",
                b="-7%3",
                c="1/0+x",
                x="TRY(y,2)",
                y="TRY(x,3)",
                t="IF(1,2,3+)",
                h="x-y",
            ),
            ops=[["get", s] for s in "abcxyth"],
        )
        self.assertEqual(gold("formula", q), [-2, -1, "ZERO", 3, 2, "SYNTAX:9", 1])
        d = dict(
            v=4,
            runs=[["t", a, "OK", 50] for a in "ABC"],
            ledger=[[a, 0, "t", a, "worker", "x", 0, 1, 0, 0] for a in "ABC"],
            prices=[["x", 0, 2500, 0, 0]],
            weights={"A": [["Z", 1], ["B", 1], ["C", 1]]},
        )
        result = gold("meter", d)
        self.assertEqual(result["paired"][0], ["A", 1, 1, 2, 50, 2, 0, 50])
        self.assertEqual([x[-1] for x in result["allocation"]], [1, 1, 0, 2, 2])

    def test_replay(self):
        d = dict(
            v=4,
            ops=[
                [2, "b", 1, [1], "set", 1, "b"],
                [1, "a", 1, [], "ins", 0, "base"],
                [3, "a", 2, [], "set", 1, "a"],
                [4, "a", 3, [], "undo", 3, ""],
            ],
            cuts=[[1, 1], [3, 2], [4, 4]],
        )
        ans = gold("replica", d)
        self.assertEqual(ans[0]["pending"], [2])
        self.assertEqual(ans[1]["conflicts"], [[1, [2, 3]]])
        self.assertEqual(ans[2]["disabled"], [3])
        self.assertEqual(ans[2]["clips"], [[1, "b"]])

    def test_small_optima(self):
        # Exhaustive route enumeration, including two crews and all allocations.
        for seed in range(30):
            d = case("dispatch").build(4, random.Random(seed), 5)
            feasible = []
            for n in range(6):
                for seq in permutations(range(1, 6), n):
                    for cut in range(n + 1):
                        paths = [list(seq[:cut]), list(seq[cut:])]
                        ok = True
                        end = 0
                        for path, (t, deadline, mask) in zip(paths, d["crews"]):
                            prev = 0
                            seen = set()
                            for i in path + [0]:
                                while any(
                                    a == prev and b == i and x <= t < y
                                    for a, b, x, y in d["bans"]
                                ):
                                    t += 1
                                t += d["travel"][prev][i]
                                if i:
                                    l, h, w, _, need, req = d["jobs"][i - 1]
                                    t = max(t, l) + w
                                    ok &= (
                                        t <= h and not need & ~mask and set(req) <= seen
                                    )
                                    seen.add(i)
                                    prev = i
                            end += t
                            ok &= t <= deadline
                        if ok:
                            feasible.append(
                                (-sum(d["jobs"][i - 1][3] for i in seq), end, paths)
                            )
            feasible.sort()
            res = gold("dispatch", d)
            self.assertEqual((-res["value"], res["finish"], res["routes"]), feasible[0])
            self.assertEqual(
                res["critical"],
                sorted(
                    set.intersection(
                        *(
                            set(p[0] + p[1])
                            for a, b, p in feasible
                            if (a, b) == feasible[0][:2]
                        )
                    )
                ),
            )
            for j, sub in res["rescue"]:
                other = next((x for x in feasible if j in sum(x[2], [])), None)
                self.assertEqual(
                    None if not sub else (-sub["value"], sub["finish"], sub["routes"]),
                    other,
                )

    def test_accounting(self):
        calls = [
            dict(
                id=str(j),
                role=r,
                sent=True,
                http=200,
                state="completed",
                usage=dict(
                    input_tokens=100,
                    cached_tokens=0,
                    output_tokens=20,
                    input_tokens_details=dict(cached_tokens=50),
                ),
            )
            for j, r in enumerate(["parent", "worker"])
        ]
        met = usage(calls)
        self.assertEqual(met["total"]["nano"], 324650)
        self.assertFalse(usage([])["complete"])
        with self.assertRaises(ValueError):
            usage(calls + calls)
        calls[0]["usage"]["input_tokens_details"] = {}
        incomplete = usage(calls)
        self.assertFalse(incomplete["complete"])
        rows = [
            dict(
                task="access",
                arm=a,
                stage=v,
                seed=1,
                protocol=True,
                marks={"scope": True},
                seconds=1,
                usage=incomplete if a == "saas" and v == 2 else met,
            )
            for a in ARMS
            for v in (1, 2)
        ]
        for row in rows:
            row["pass"] = int(row["arm"] != "sky")
        result = summary(rows, 2)
        self.assertEqual(result["matched_cost"], 1)
        self.assertEqual(result["judged"], 2)
        self.assertIsNone(result["arms"]["sky"]["usd_per_pass"])
        self.assertEqual(result["arms"]["clean"]["usd_per_pass"], 0.00032465)
        with self.assertRaises(ValueError):
            summary(rows * 2, 2)

    def test_review(self):
        with TemporaryDirectory() as temp:
            root = Path(temp)
            r = next(schedule(["brief"], [37]))
            save(root / "plan.json", dict(secret=5, steps=[r]))
            (root / "plan.sha256").write_text(digest((root / "plan.json").read_bytes()))
            before, _ = release("brief", 1, 37)
            files = before | control("brief", 1, 37)
            slot = root / "slots" / r["uid"]
            put(slot / "repo", files)
            result = dict(
                arm=r["arm"],
                mock=False,
                protocol=True,
                rc=0,
                seconds=1,
                setup_seconds=0,
                calls=0,
            )
            with self.assertRaises(ValueError):
                assess(slot, r, before, result | {"mock": True}, [], 5)
            row = assess(slot, r, before, result, [], 5)
            self.assertFalse(row["usage"]["complete"])
            row["protocol"] = True
            save(slot / "assessment.json", row)
            self.assertEqual(carry(root, r | {"stage": 2}), control("brief", 1, 37))
            packet(root, root / "blind")
            self.assertEqual(len(load((root / "blind/ratings.json").read_bytes())), 1)
            self.assertIsNone(decision(row, None))
            vote = dict(
                application=4,
                evidence=3,
                transfer=4,
                specific=3,
                fatal=False,
                reason="example",
            )
            self.assertEqual(decision(row, [vote, vote]), 1)
            self.assertEqual(decision(row, [vote, vote | {"fatal": True}]), 0)
            self.assertEqual(decision(row | {"protocol": False}, None), 0)


if __name__ == "__main__":
    unittest.main()
