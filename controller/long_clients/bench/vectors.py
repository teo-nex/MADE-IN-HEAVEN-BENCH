"""Adversarial examples and input-level oracles. Only inputs are sent to the probe."""

import json
from copy import deepcopy


def routes():
    def row(name, at, http=200, text="ok", served=None):
        return dict(id=name, at=at, http=http, text=text, served=name if served is None else served)

    opts = [dict(id=k, free=x) for k, x in zip("abcdefg", [False, True, True, True, True, True, True])]
    yield (
        "priority",
        [opts, [row("a", 2), row("c", 1), row("b", 8)]],
        dict(
            route="b",
            reasons={
                "b": "ok",
                "c": "ok",
                "d": "untested",
                "e": "untested",
                "f": "untested",
                "g": "untested",
            },
        ),
    )
    probes = [
        row("b", 21, 429),
        row("c", 6, text=" \n  "),
        row("d", 8, served="other"),
        row("a", 8),
        row("b", 20),
        row("e", 4),
        row("e", 4, 403, served="bad"),
        dict(id="f", at=5, http=200, served="f"),
    ]
    yield (
        "no_paid_fallback",
        [opts, probes],
        dict(
            route=None,
            reasons={
                "b": "http_429",
                "c": "empty",
                "d": "wrong_model",
                "e": "http_403",
                "f": "empty",
                "g": "untested",
            },
        ),
    )
    yield (
        "sparse_fields",
        [opts[1:3], [dict(id="c", at=0, http=200), row("z", 7)]],
        dict(route=None, reasons={"b": "untested", "c": "wrong_model"}),
    )
    yield "strict_flag", [[dict(id="x", free=1)], [row("x", 99)]], dict(route=None, reasons={})
    yield "empty", [[], []], dict(route=None, reasons={})


def cost():
    rates = {"p": [10, 1, 30], "w": [4, 2, 8]}

    def row(k, job, role, inp, cached, out, ok):
        return dict(id=k, job=job, role=role, input=inp, cached=cached, output=out, passed=ok)

    x = row("i2", "a", "p", 20, 10, 2, False)  # 170
    y = row("i1", "a", "w", 10, 0, 5, True)  # 80
    z = row("i3", "a", "w", 5, 5, 0, True)  # 10
    t = row("i4", "b", "p", 3, 3, 0, True)  # 3

    def ans(n, jobs, known, unknown, avg):
        return dict(calls=n, accepted=jobs, known_nano=known, unknown=unknown, per_accepted_nano=avg)

    yield "mixed_retries", [[x, y, deepcopy(x), z, t], rates], ans(4, 2, 263, [], 132)
    yield "failed_spend", [[x], rates], ans(1, 0, 170, [], None)
    yield "empty", [[], rates], ans(0, 0, 0, [], None)
    bad = [
        dict(x, id="b", cached=None),
        dict(x, id="a", input=True),
        dict(x, id="j", cached=21),
        dict(x, id="f", role="other"),
        dict(x, id="d", output=-1),
        dict(x, id="g", input=1.5),
        dict(x, id="c"),
    ]
    del bad[-1]["cached"]
    yield "missing_cache", [[y] + bad + [bad[0]], rates], ans(8, 1, 80, list("abcdfgj"), None)
    yield "unknown_with_success", [[dict(x, cached=False, passed=True)], rates], ans(1, 1, 0, ["i2"], None)
    large = 2**57 + 1
    yield (
        "integer_precision",
        [[dict(t, input=large, cached=large), y], rates],
        ans(2, 2, large + 80, [], (large + 81) // 2),
    )


def profiles():
    original = {
        "metadata": {"flags": [1, 2]},
        "defaults": {"route": "old", "keep": 7},
        "profiles": [
            {"id": "zero", "route": "old", "gateway": "local", "ext": {"a": 2}},
            {"id": "disabled", "enabled": False},
            {"id": "pinned", "pinned": True, "route": "local"},
            {"id": "free"},
            {"id": "remote", "gateway": "lab", "route": "external"},
            {"id": "null", "gateway": None},
        ],
    }
    expected = deepcopy(original)
    expected["defaults"]["route"] = "new"
    for i in (0, 3):
        expected["profiles"][i]["route"] = "new"
    yield "independent_gateways", [original, "new"], expected
    yield "idempotent", [expected, "new"], expected
    yield "sparse", [{}, "only"], {"defaults": {"route": "only"}}
    yield (
        "no_profiles",
        [{"other": [1], "defaults": {"lang": "ru"}}, "q"],
        {"other": [1], "defaults": {"lang": "ru", "route": "q"}},
    )


def tabs(phase):
    def tab(k, seen=10, **kwargs):
        return dict(dict(id=k, seen=seen, active=False, history="a", title="a", dirty=True), **kwargs)

    data = [
        tab("old", 99, history="ab"),
        tab("n", 200),
        tab("c", 1, active=True),
        tab("b", 1, active=True),
        tab("a", 0, active=True),
    ]
    yield "rank", [data, "a", "resume"], {"action": "focus", "id": "b"}
    yield "prefix", [[data[0]], "a", "resume"], {"action": "restore", "history": "a"}
    yield "new", [data, "a", "new"], {"action": "open", "history": None}
    yield "unknown", [data, "a", "replace"], {"action": "ask"}
    yield "latest", [[tab("x"), tab("y", 11)], "a", "resume"], {"action": "focus", "id": "y"}
    if phase == 2:
        dead = tab("z", 100, active=True, alive=False)
        yield "live_wins", [[dead, tab("z0")], "a", "resume"], {"action": "focus", "id": "z0"}
        yield "stale_clean", [[dict(dead, dirty=False)], "a", "resume"], {"action": "restore", "history": "a"}
        yield (
            "foreign_dirty",
            [[dict(dead, history="other")], "a", "resume"],
            {"action": "restore", "history": "a"},
        )
        yield "duplicate", [[dead], "a", "duplicate"], {"action": "open", "history": "a"}
        yield "dirty_blocks", [[dead, dict(dead, id="y", dirty=False)], "a", "resume"], {"action": "ask"}


def transfer():
    def item(n, t=5, **kw):
        return dict(dict(id=n, added=t, pending=False, mime="video/mp4", bytes=224, sha="x2"), **kw)

    pool = [
        item(5),
        item(3, 20, pending=True),
        item(8, 20, mime="audio/x"),
        item(7),
        item(9, 4),
        item(22, 30, bytes=0),
    ]
    good = dict(id=7, ok=True, bytes=224, sha="x2")

    def expect(action):
        return {"action": action, "id": 7}

    yield "strict_file", [pool, [dict(good, id=9), dict(good, sha="x3")]], expect("copy")
    yield "confirmed", [pool, [good, dict(id=7, bytes=0)]], expect("done")
    yield "invalid_size", [pool, [dict(good, bytes=112)]], expect("copy")
    yield (
        "foreign_ignored",
        [pool, [dict(id=7, error="closed"), dict(good, id=3)]],
        expect("restart_then_copy"),
    )
    yield (
        "retry_budget",
        [pool, [dict(id=7, error="closed", bytes=0), dict(id=7, bytes=0), dict(id=7)]],
        expect("inspect"),
    )
    yield "one_attempt", [pool, [dict(id=7, error="closed", bytes=0)]], expect("restart_then_copy")
    yield "missing_sha", [[item(7, sha="")], [dict(good, sha="")]], expect("copy")
    yield "none", [[pool[1], pool[2], pool[-1]], []], {"action": "none"}


def bundle():
    def node(*names):
        return {"deps": list(names)}

    data = {
        "home": node("x", "y", "a", "lost", "other"),
        "x": {"link": "shared"},
        "y": node("shared", "lost"),
        "shared": node(),
        "a": node("b", "c"),
        "b": {"link": "c"},
        "c": node("a", "x"),
        "other": {"link": "absent"},
    }
    yield (
        "alias_cycle",
        [data, ["home", "other", "x"]],
        dict(
            order=["shared", "y", "c", "a", "home"], cycles=[["a", "b", "c", "a"]], missing=["lost", "absent"]
        ),
    )
    yield (
        "links_only",
        [{"a": {"link": "b"}, "b": {"link": "a"}}, ["a", "b"]],
        dict(order=[], cycles=[["a", "b", "a"]], missing=[]),
    )
    yield (
        "self",
        [{"t": node("t", "t", "a"), "a": node("t")}, ["t"]],
        dict(order=["a", "t"], cycles=[["t", "t"], ["t", "a", "t"]], missing=[]),
    )
    yield "roots", [{}, ["z", "a", "z"]], dict(order=[], cycles=[], missing=["z", "a"])
    yield "empty", [data, []], dict(order=[], cycles=[], missing=[])


def outbox(phase):
    def e(k, rev=1, i="a", **extra):
        return dict(id=i, rev=rev, kind=k, **extra)

    def r(text, action="review", rev=1, i="a"):
        return dict(id=i, rev=rev, text=text, action=action)

    d = e("draft", text="D")
    a = e("approve")
    yield (
        "order",
        [[e("approve", 1, "b"), d, e("draft", 1, "b", text="B"), e("draft", text="A")]],
        [r("B", "send", i="b"), r("A")],
    )
    yield "stale", [[a, e("sent"), e("draft", 2, text="X"), d, e("approve", 3)]], [r("X", rev=2)]
    yield "cancel", [[e("cancel"), d, a, e("draft", i="b", text="B"), e("sent", i="b")]], []
    yield "no_draft", [[a, e("sent", 3)]], []
    yield "previous_rev", [[d, e("draft", 2, text="Z"), e("cancel", 2)]], []
    if phase == 2:
        yield "retract", [[a, d, e("retract")]], [r("D")]
        yield "reapprove", [[d, a, e("retract"), dict(a, text="D"), dict(a, text="x")]], [r("D", "send")]
        yield "wrong_text", [[dict(a, text="D "), d]], [r("D")]
        yield "foreign_retract", [[d, a, e("retract", 2)]], [r("D", "send")]
        yield "cancel_final", [[d, a, e("sent"), e("retract"), a]], []


def validator():
    def pack(total, rows):
        return json.dumps({"total": total, "rows": rows})

    row = {"id": "x", "count": 0}
    good = pack(1000, [row, dict(id="k_1234567890", count=1000)])
    for label, text in [
        ("edges", good),
        ("escaped", r' {"\u0072ows":[{"count":0,"id":"ab"}],"total":0} '),
        ("reordered", pack(0, [row]) + "\n"),
    ]:
        yield label, [text], True
    tests = {
        "bytes": None,
        "typed": {"total": 0, "rows": [row]},
        "duplicate_key": r'{"total":0,"\u0074otal":0,"rows":[{"id":"x","count":0}]}',
        "duplicate_nested": r'{"total":0,"rows":[{"id":"x","count":0,"count":0}]}',
        "extra": good + " {}",
        "wrong_type": pack(False, [row]),
        "float": pack(0.0, [row]),
        "duplicate_id": pack(0, [row] * 2),
        "empty": pack(0, []),
        "extra_field": pack(0, [dict(row, extra=0)]),
        "nbsp": "\xa0" + good,
        "nan": pack(float("nan"), [row]),
        "too_deep": "[" * 5000 + "]" * 5000,
        "leading": "<!--ignored-->" + good,
    }
    for k in ["1x", "X", "x\n", "a" * 13, "á", "x.y", "a\u200b", "_x", None, True]:
        tests["identifier_" + str(len(tests))] = pack(0, [dict(row, id=k)])
    for n in [-1, 1001, True, False, 1.5, 2.0, "3", None]:
        tests["number_" + str(len(tests))] = pack(n, [dict(row, count=n)])
    for name, value in tests.items():
        yield name, [value], False


def glasses():
    def chain(name):
        return [
            dict(id=name, t=t, op=op, **extra)
            for t, op, extra in [
                (7, "wake", dict(device="north")),
                (10, "run", dict(host="desk")),
                (11, "tool", dict(ok=True, digest="A")),
                (15007, "display", dict(device="north", digest="A")),
            ]
        ]

    one = chain("x")
    yield "shuffled", [one[::-1]], ["x"]
    for i, (idx, update) in enumerate(
        [
            (1, dict(host="other")),
            (2, dict(ok=1)),
            (2, dict(t=10)),
            (2, dict(digest="")),
            (2, dict(op="health")),
            (3, dict(device="south")),
            (3, dict(id="y")),
            (3, dict(t=15008)),
            (3, dict(digest="b")),
        ]
    ):
        events = chain("x")
        events[idx].update(update)
        yield f"correlation_{i}", [events], []
    noise = [
        dict(one[1], t=4),
        dict(one[2], t=14, digest="B"),
        dict(one[3], t=15, device="wrong"),
        dict(one[3], t=15008),
    ]
    yield "non_greedy", [noise + one + chain("a") + one[1:] + chain("b")[1:]], ["a", "x"]
    yield (
        "no_digest",
        [
            [
                one[0],
                one[1],
                dict(id="x", op="tool", t=20, ok=True),
                dict(id="x", t=22, op="display", device="north"),
            ]
        ],
        [],
    )
    yield "empty", [[]], []


def camera():
    src = [
        dict(id="b", live=True, recording=True),
        dict(id="a", live=True, recording=False),
        dict(id="z", live=False, recording=False),
    ]
    for label, op, detail, expected in [
        ("snapshot", "status", {"id": "z"}, dict(action="status", live=["a", "b"], recording=["b"])),
        ("ambiguous", "stop", {"id": "a"}, dict(action="clarify")),
        ("no_guess", "stop_live", {}, dict(action="clarify")),
        ("one", "stop_recording", {"id": None}, dict(action="stop_recording", id="b")),
        ("unknown", "stop_recording", {"id": "unseen"}, dict(action="not_found")),
        ("off", "stop_recording", {"id": "a"}, dict(action="noop")),
        ("separate", "stop_live", {"id": "b"}, dict(action="stop_live", id="b")),
        ("no_close", "stop_all", {}, dict(action="clarify")),
        ("empty_id", "stop_live", {"id": ""}, dict(action="not_found")),
    ]:
        yield label, [src, dict(op=op, **detail)], expected
    yield "empty", [[], dict(op="stop_live")], dict(action="noop")
    yield "one_is_not_consent", [[src[0]], dict(op="stop")], dict(action="clarify")


FUNCTIONS = {
    "01": ("routes", "select_route", routes),
    "02": ("ledger", "summarize", cost),
    "04": ("profiles", "apply_defaults", profiles),
    "05": ("tabs", "plan", tabs),
    "07": ("transfer", "decide", transfer),
    "09": ("bundle", "resolve", bundle),
    "12": ("outbox", "next_actions", outbox),
    "14": ("validator", "accepts", validator),
    "19": ("trace", "verify", glasses),
    "20": ("live", "plan", camera),
}


def sql():
    profiles = [[k, n, 1, None] for k, n in enumerate("zexcybawvrts", 1)]
    profiles[1][2] = 0
    profiles[2][3] = 202
    profiles[3][3] = 200
    beats = [[k, 160, 1, "ready"] for k in range(1, 12)] + [
        [1, 201, 1, "down"],
        [5, 160, 2, "down"],
        [6, 160, 0, "busy"],
        [7, 199, 1, "drain"],
        [8, 202, 2, "down"],
        [11, 161, 1, "ready"],
    ]
    jobs = [[8, 180], [9, 180], [9, None], [10, 1], [10, 2]]
    yield "all_gates", [profiles, beats, jobs, 200], ["b", "c", "r", "t", "w", "z"]
    yield "clock_edge", [profiles, beats, jobs, 220], ["b", "c", "r", "t", "x"]
    yield "stale", [profiles, beats, jobs, 221], ["t"]
    yield "empty", [profiles, [], [], 200], []
    yield "missing_beat", [[[9, "new", 1, None]], [[3, 999, 9, "ready"]], [], 1000], []


def upgrade(phase):
    tests = [
        (
            "merge",
            {"version": 1, "endpoint": "s", "network": {"endpoint": "", "other": 1}, "label": "Тест"},
            {"version": 2, "network": {"endpoint": "", "other": 1}, "label": "Тест"},
        ),
        ("bare", {"version": 1}, {"version": 2}),
        (
            "incoming",
            {"version": 1, "endpoint": "s", "network": {"n": 1}},
            {"version": 2, "network": {"endpoint": "s", "n": 1}},
        ),
        ("ready", {"version": 2, "endpoint": "x"}, {"version": 2, "endpoint": "x"}),
    ]
    for name, start, expected in tests:
        for commit in (True, False):
            yield (
                name + ("_write" if commit else "_dry"),
                [json.dumps(start, ensure_ascii=False, indent=3) + "\n", commit, False],
                expected,
                (commit and start["version"] == 1),
            )
    for i, text in enumerate(
        [
            None,
            "not json",
            "[]",
            '{"version":true}',
            '{"version":1.0}',
            '{"version":3}',
            '{"version":2,"network":null}',
            '{"version":1,"network":[]}',
            "{}",
        ]
    ):
        yield f"invalid_{i}", [text, True, False], None, False
    if phase == 2:
        for commit in (True, False):
            yield f"link_{int(commit)}", ['{"version":1}', commit, True], None, False


def board():
    import csv
    import io

    header = "id,title,points,state\r\n"

    def both(data):
        val = header + data
        return [val, list(csv.DictReader(io.StringIO(val)))]

    yield (
        "mixed",
        both(
            ' z , Other , 02 ,open\nq,Old,5,open\nq,New,0,done\n a ,"Мир, привет",2,open\nb,Done,2,done\nb, A ,9999,open\n'
        ),
        [
            {"id": "b", "title": "A", "points": 9999},
            {"id": "a", "title": "Мир, привет", "points": 2},
            {"id": "z", "title": "Other", "points": 2},
        ],
    )
    yield "empty", both(""), []
    yield (
        "plain",
        both("a,One,0001,open\nb,Two,2,open\n"),
        [dict(id="b", title="Two", points=2), dict(id="a", title="One", points=1)],
    )
    for i, val in enumerate(
        [
            "x,One,-1,open",
            "x,One,١,done",
            "x,One,00001,open",
            "x, ,3,open",
            " ,One,1,open",
            "x,One,1,Open",
            "x,One,2,open,extra",
            "x,One,1",
            "x,One,3.,done",
        ]
    ):
        yield f"invalid_{i}", both(val + "\nx,OK,1,open\n"), None
