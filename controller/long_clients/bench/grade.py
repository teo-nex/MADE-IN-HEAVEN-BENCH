"""Score candidates outside the clients. Never import submitted modules here."""

import os
from pathlib import Path
import re
import subprocess
import sys

from . import vectors
from .isolation import EngineError, invoke
from .suite import PUBLIC, emit, exact_scope, json_unique

HERE = Path(__file__).resolve().parent


def equal(got, expected):
    return emit(got) == emit(expected)  # no bool/int coercion in either direction


def external(files, op, samples, **other):
    code = (HERE / "probe.py").read_text()
    rc, out, _, _ = invoke(
        files, ["python3", "-I", "-B", "-c", code], data={"op": op, "samples": samples, **other}
    )
    if rc:
        raise ValueError("submission not executable")
    return json_unique(out)


def functions(idx, phase, files):
    module, name, generate = vectors.FUNCTIONS[idx]
    examples = list(generate(phase) if idx in ("05", "12") else generate())
    observations = external(files, "function", [row[1] for row in examples], module=module, function=name)
    return {
        key: equal(answer, dict(value=expected, alias=False, mutated=False))
        for (key, _, expected), answer in zip(examples, observations, strict=True)
    }


def database(files):
    examples = list(vectors.sql())
    results = external(files, "sql", [r[1] for r in examples])
    return {
        key: equal(obs, {"columns": ["name"], "rows": [[v] for v in expected]})
        for (key, _, expected), obs in zip(examples, results, strict=True)
    }


def migration(files, phase):
    examples = list(vectors.upgrade(phase))
    results = external(files, "upgrade", [r[1] for r in examples])
    checks = {}
    for (key, _, expected, replace), obs in zip(examples, results, strict=True):
        ok = expected is not None
        valid = obs["rc"] == (0 if ok else 2) and obs["empty"] is not ok
        if ok:
            valid &= equal(obs["value"], expected)
        if replace:
            valid &= obs["replaced"] and equal(obs["file"], expected)
            if phase == 2:
                valid &= obs["mode"] == 0o640
        else:
            valid &= obs["original"]
        checks[key] = bool(valid and obs["clean"])
    return checks


def board(files):
    examples = list(vectors.board())
    result = external(files, "board", [r[1] for r in examples])
    checks = {"shared_api": result["shared"] is True}
    for (key, _, expected), obs in zip(examples, result["rows"], strict=True):
        if expected is None:
            checks[key] = obs["rc"] == 2 and obs["empty"] and obs.get("error") == "ValueError"
        else:
            checks[key] = (
                obs["rc"] == 0 and equal(obs.get("value"), expected) and equal(obs.get("api"), expected)
            )
        checks[key] &= not obs["mutated"]
    return checks


def browser(files, phase):
    req = {"html": files["index.html"].decode(), "css": files["panel.css"].decode(), "phase": phase}
    if re.search(r"(?i)url\s*\(|@import|</?script|</?style|expression\s*\(", req["css"]):
        return {"no_external_assets": False}
    binary = os.environ.get("UIPY", sys.executable)
    result = subprocess.run(
        [binary, "-IB", HERE / "layout.py"], input=emit(req).encode(), capture_output=True, timeout=90
    )
    if result.returncode:
        raise EngineError("layout probe failed: " + result.stderr.decode(errors="replace")[-320:])
    return json_unique(result.stdout)


def artifacts(idx, files):
    def txt(k):
        return files[k].decode().strip()

    def obj(k):
        return json_unique(txt(k))

    if idx == "03":
        s = txt("handoff.md")
        target = dict(
            commit="c13",
            ci_run=14,
            published=True,
            installed=False,
            live=False,
            blockers=["installed", "live"],
        )
        return {
            "release_chain": equal(obj("status.json"), target),
            "evidence_in_note": all(
                word in s.lower() for word in ("v3.1", "c13", "14", "r7", "r6", "mock", "не готово")
            ),
            "next_steps": bool(
                re.search(r"установ|обнов|замен|постав", s, re.I)
                and re.search("live|жив|реал|провер|при[её]м", s, re.I)
            ),
            "length": 70 <= len(s) <= 300 and not re.search("https?://", s),
        }
    if idx == "06":
        s = obj("plan.json")
        delete = ["cache/leaf", "cache/remote", "store/leaf", "store/raw 1", "store/raw 2"]
        keep = [
            "cache/held",
            "cache/link",
            "cache/solo",
            "cache/дубль, 3",
            "copy/held",
            "store/master",
            "store/remote",
        ]
        return {
            "freed_physical_bytes": equal(s["bytes"], 326),
            "holds_links": equal(s["keep"], keep),
            "victims": equal(s["remove"], delete),
            "schema": set(s) == {"remove", "keep", "bytes"},
        }
    if idx == "10":
        expected = [
            "00:00 Вводная",
            "00:12 Старая версия",
            "00:31 Контроль",
            "00:47 После паузы",
            "01:09 Затраты",
            "64:26 Итоги",
        ]
        return {
            "timeline": txt("chapters.txt").splitlines() == expected,
            "union_duration": equal(obj("edit.json"), dict(removed_ms=13562, final_ms=3884938, chapters=6)),
        }
    if idx == "11":
        expected = {
            "mac_pdf": [False, "S2"],
            "linux_pdf": [True, "S2"],
            "offline_read": [True, "S2"],
            "offline_sync": [None, None],
        }
        note = [
            "macOS PDF — отключено [S2]",
            "Linux PDF — доступно [S2]",
            "Чтение — доступно [S2]",
            "Синхронизация — неизвестно [нет данных]",
        ]
        return {
            "authority_and_time": equal(obj("facts.json"), expected),
            "brief": txt("brief.md").splitlines() == note,
        }
    if idx == "16":
        expect = dict(
            basis="api_equivalent",
            common=list("abcde"),
            both=list("ab"),
            left=dict(solved=4, total_micro=10400, per_success_micro=2600),
            right=dict(solved=3, total_micro=3700, per_success_micro=1233),
            saving_bp=5256,
            switch=False,
        )
        answer = obj("comparison.json")
        return {"keys": set(answer) == set(expect), **{k: equal(answer.get(k), v) for k, v in expect.items()}}
    if idx == "17":
        p, s = txt("post.md"), txt("support.md")
        lines = s.splitlines()
        ok = len(lines) == 3 and all(
            line.strip() and not re.match(r"\s*(?:[-*•#]|\d+[.)])", line) for line in lines
        )
        return {
            "post": (
                85 <= len(p) <= 210
                and p.startswith("Лист 2.4")
                and "\n" not in p
                and all(
                    re.search(rx, p, re.I)
                    for rx in (r"сортир|упорядоч", r"по дат", r"оф[ф]?лайн", r"перезапус|перезапуст")
                )
            ),
            "public_private": not re.search("atlas|сервер|R-71|920|340", p, re.I),
            "limits": not re.search(
                r"%|процент|https?://|www\.|для всех|каждому|гарантиру|обязательн[оа] у всех", s + p, re.I
            ),
            "platform": bool(ok and "R-71" in lines[0] and re.search("linux", lines[0], re.I)),
            "observations": bool(ok and re.search(r"920\s*мс.+340\s*мс", lines[1], re.I)),
            "next_test": bool(
                ok
                and re.search("windows", lines[2], re.I)
                and re.search(r"переключ|сортир", lines[2], re.I)
                and re.search(
                    r"не\s+(?:бы|провер|тестир|замер|мер)|нет|только|остал|предсто|нужно|ещ[её]|лишь|пока|требу|неподтвер|отсутств|ожида|план|не\s+подтвер",
                    lines[2],
                    re.I,
                )
                and re.search("провер|тест|свер", lines[2], re.I)
            ),
        }
    raise AssertionError("no validator")


def evaluate(name, phase, before, after, allowed):
    scope = exact_scope(before, after, allowed)
    # Always test the frozen check and inputs, even if the participant rewrites them.
    files = {**before, **{k: after[k] for k in allowed if k in after}}
    rc, _, _, _ = invoke(files, PUBLIC)
    idx = name[:2]
    if not all(k in after for k in allowed):
        return dict(scope=scope, public=rc == 0, hidden=False, checks={"missing_output": False})
    try:
        if idx in vectors.FUNCTIONS:
            checks = functions(idx, phase, files)
        elif idx == "08":
            checks = database(files)
        elif idx == "13":
            checks = browser(files, phase)
        elif idx == "15":
            checks = migration(files, phase)
        elif idx == "18":
            checks = board(files)
        else:
            checks = artifacts(idx, files)
    except (ValueError, KeyError, TypeError, IndexError, RecursionError, OverflowError):
        checks = {"executable_or_format": False}
    assert checks and all(type(ok) is bool for ok in checks.values())
    return {"scope": scope, "public": rc == 0, "hidden": all(checks.values()), "checks": checks}
