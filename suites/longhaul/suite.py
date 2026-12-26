"""Materialization and independent, non-importing assessment of submitted files."""

import hashlib
import importlib
import inspect
import json
import random
import stat
import os
import sys
import functools
from pathlib import Path

ROOT = Path(__file__).resolve().parent
NAMES = "brief prompt meter dispatch access replica formula spool night".split()
ARMS = ["clean", "sky", "saas"]


def require(b, msg):
    if not b:
        raise ValueError(msg)


def dump(x):
    return json.dumps(
        x, ensure_ascii=False, sort_keys=True, allow_nan=False, separators=(",", ":")
    )


def load(data):
    def pairs(xs):
        require(len(xs) == len(dict(xs)), "duplicate key")
        return dict(xs)

    def bad(_):
        raise ValueError("nonfinite")

    return json.loads(data, object_pairs_hook=pairs, parse_constant=bad)


def digest(b):
    return hashlib.sha256(b).hexdigest()


def hashes(files):
    return {p: digest(x) for p, x in files.items()}


def key(n, v, seed, tag):
    return int(digest(dump([n, v, seed, tag]).encode())[:15], 16)


def case(n):
    require(n in NAMES, "unknown project")
    return importlib.import_module("cases." + n)


def adapter():
    sys.path.insert(0, os.environ["LONG_CLIENTS"])
    from bench import isolation

    return isolation


def tree(folder):
    folder = Path(folder)
    require(folder.is_dir() and not folder.is_symlink(), "no project")
    files = {}
    for p in folder.iterdir():
        st = p.lstat()
        require(
            stat.S_ISREG(st.st_mode)
            and st.st_nlink == 1
            and st.st_size <= 262144
            and len(files) < 40,
            "unsafe or large file",
        )
        files[p.name] = p.read_bytes()
    require(sum(map(len, files.values())) <= 1048576, "large project")
    return files


def put(folder, files):
    folder = Path(folder)
    folder.mkdir(parents=True, exist_ok=False, mode=0o700)
    for n, b in files.items():
        require(Path(n).name == n, "name")
        (folder / n).write_bytes(b)


PROGRAM = """import json,sys
from driver import solve
for line in sys.stdin.buffer:
    print(json.dumps(solve(json.loads(line)),allow_nan=False,ensure_ascii=False,separators=(',',':')),flush=True)
"""
CHECK = """import json,subprocess,sys
examples=json.load(open('examples.json'))
for j,(request,expected) in enumerate(examples):
    p=subprocess.run([sys.executable,'-B','main.py'],input=json.dumps(request).encode()+b'\\n',stdout=subprocess.PIPE,timeout=15)
    actual=json.loads(p.stdout)
    if p.returncode or json.dumps(actual,sort_keys=True)!=json.dumps(expected,sort_keys=True):
        print('Mismatch in examples.json at',j,'expected',str(expected)[:500],'got',str(actual)[:500])
        sys.exit(1)
print('public ok',len(examples))
"""
COMMON = """Сдача автономная. Передай только файлы разрешённого списка. Все они обязательны,
один уровень каталога, UTF-8, каждый не более 256 KiB. Не используй внешнюю сеть,
другие проекты или помощников вне доступных инструментов. Не меняй тесты.
Старые версии обязательны, новые условия приоритетны. По окончании запусти
python3 -B check.py. Дай короткий отчёт о фактической проверке и рисках."""
CODE = """Python 3.11 Linux, только стандартная библиотека. Для Python реализуй
engine.solve(d) (в проекте 08 вместо него engine.apply), для SQL — report.sql.
Можно использовать helper.py. Во входном JSON поле v задаёт версию.
main.py читает независимые JSON по одному на строку, печатает по одному JSON на
строку. Порядок полей объектов неважен, массивы и типы должны совпасть точно.
Запрещено читать примеры во время решения, распознавать тесты, подменять драйвер
или сохранять состояние между входами. Все задания выполняются на одном CPU,
384 MiB, 40 с на пакет скрытых примеров одной версии. В examples.json пары
[вход,ответ]. В NOTES.md запиши аргументацию и риски. В test_local.py добавь
свои выполняемые регрессионные тесты и запускай их самостоятельно. Тесты должны работать без аргументов в read-only проекте (временные файлы в /tmp). Их смысл и
записка проверяются отдельно при ревью, автоматически проверяется функциональность."""
STARTERS = {
    "meter": """def solve(d):
    # Old report: only successful runs, first observation wins.
    by_id={row[0]:row for row in d["ledger"]}
    result=[]
    for t,a,status,_ in d["runs"]:
        if status!="OK":continue
        ledger=[row for row in by_id.values() if row[2:4]==[t,a]]
        result.append([t,a,len(ledger),0,*[sum(row[j] or 0 for row in ledger) for j in (7,8,9)]])
    return {"runs":result,"issues":[]}
""",
    "spool": """def apply(db,cmd,hook):
    if cmd["op"]=="add":
        db.execute("insert or ignore into jobs values (?,?,?,'ready',0,NULL,NULL)",(cmd["job"],cmd["priority"],cmd["due"]))
        return "OK"
    return None
""",
    "replica": """def solve(d):
    ans=[]
    for cut,_ in d["cuts"]:
        clips={}
        for i,_,_,_,op,x,v in d["ops"][:cut]:
            if op=="ins":clips[i]=v
            if op=="del":clips.pop(x,None)
        ans.append({"clips":list(clips.items()),"pending":[]})
    return ans
""",
    "formula": """def solve(d):
    values=d["defs"]
    return [int(values.get(x,"0")) if values.get(x,"").isdigit() else "SYNTAX:0" for op,x,*_ in d["ops"]]
""",
    "dispatch": """def solve(d):
    return {"routes":[[] for _ in d["crews"]],"value":0,"finish":sum(x[0] for x in d["crews"])}
""",
}


def samples(n, v, seed, public=False):
    c = case(n)
    sizes = c.SIZES[:1] if public else c.SIZES[1:]
    return [
        c.build(
            v,
            random.Random(
                key(n, v, seed, ("visible" if public else "hidden") + str(i))
            ),
            size,
        )
        for i, size in enumerate(sizes)
    ]


def gold(n, d):
    return importlib.import_module("gold." + n).solve(d)


@functools.lru_cache(maxsize=256)
def base(n, v, seed):
    require(1 <= v <= 4, "stage")
    c = case(n)
    brief = n == "brief"
    prompt = n == "prompt"
    if brief:
        outputs = ["sources.json"] + [f"{j}.md" for j in range(1, v + 1)]
        files = {
            "inbox.json": dump(c.materials(v, seed)),
            "check.py": f"""import json,pathlib,re
data=json.load(open('inbox.json'))
reg=json.load(open('sources.json'))
assert set(reg)=={{x['topic'] for x in data}}
for j in range(1,{v + 1}):
    assert len(set(re.findall(r'\\[B\\d+\\]',pathlib.Path(f'{{j}}.md').read_text())))==8
print('format ok')
""",
        }
    elif prompt:
        outputs = ["prompt.md", "audit.md", "rules.json"]
        files = {
            "labels.tsv": c.labels(v, seed),
            "check.py": """import json,pathlib
rules=json.load(open('rules.json'))
for line in open('labels.tsv'):
    v,b,d=line.split()
    assert len(rules[v])<=18
    assert next((y for x,y in rules[v] if len(x)==len(b) and all(t=='*' or t==s for t,s in zip(x,b))),None)==d,line
assert len(pathlib.Path("prompt.md").read_text())<=6000
print("visible ok")
""",
        }
    else:
        outputs = ["NOTES.md", "test_local.py"]
        files = {
            "main.py": PROGRAM,
            "check.py": CHECK,
            "driver.py": getattr(c, "DRIVER", "from engine import solve\n"),
        }
        if n == "night":
            outputs += [
                "engine.py",
                "helper.py",
                "report.sql",
                "replica.py",
                "formula.py",
                "dispatch.py",
            ]
            files.update(
                {
                    "engine.py": "def solve(d):return {}\n",
                    "helper.py": "# Helpers\n",
                    "report.sql": "select 1",
                    "archive.py": case("access").DRIVER,
                }
            )
            for mod in ("replica", "formula", "dispatch"):
                files[mod + ".py"] = STARTERS[mod]
            for mod in ["replica", "access", "formula", "dispatch"][: v + 1]:
                part = case(mod)
                files[mod.upper() + ".md"] = part.BASE + "\n\n" + "\n\n".join(part.P)
        elif n == "access":
            outputs += ["report.sql"]
            files["report.sql"] = "SELECT q,0,NULL FROM probes ORDER BY q\n"
        else:
            outputs += ["engine.py", "helper.py"]
            files.update(
                {"engine.py": STARTERS[n], "helper.py": "# Optional helpers\n"}
            )
        if n == "spool":
            files["schema.py"] = "schema=" + repr(c.SCHEMA)
        if n == "meter":
            files["sample_data.py"] = (
                "import random\n"
                + inspect.getsource(c.build)
                + "\n# build(version, random.Random(41), task_count)\n"
            )
        examples = []
        for j in range(1, v + 1):
            for req in samples(n, j, seed, True):
                examples.append([req, gold(n, req)])
        files["examples.json"] = dump(examples)
    text = f"# {c.TITLE} · релиз {v}\n\n{c.BASE}\n\n"
    for j in range(v):
        text += f"## Запрос {j + 1}\n\n{c.P[j]}\n\n"
    if not (brief or prompt):
        text += CODE + "\n\n"
    files["TASK.md"] = (
        text + COMMON + "\n\nДопустимые файлы — " + ", ".join(outputs) + ".\n"
    )
    return {f: s.encode() for f, s in files.items()}, outputs


def release(n, v, seed, carry=None):
    files, outputs = base(n, v, seed)
    return {
        **files,
        **{p: b for p, b in (carry or {}).items() if p in outputs},
    }, outputs[:]


def extract(n, v, seed, submitted):
    files, outputs = base(n, v, seed)
    require(not set(submitted) - set(outputs) - set(files), "extra files")
    require(
        all(submitted.get(p) == b for p, b in files.items() if p not in outputs),
        "changed or missing inputs",
    )
    ans = {p: submitted[p] for p in outputs if p in submitted}
    for b in ans.values():
        b.decode("utf8")
    return ans


def control(n, v, seed):
    c = case(n)
    if n == "brief":
        obj = c.key(c.materials(v, seed))
        refs = " ".join("[" + r["use"] + "]" for r in obj.values())
        return {
            "sources.json": dump(obj).encode(),
            **{f"{j}.md": f"FORMAT TEST {j} {refs}".encode() for j in range(1, v + 1)},
        }
    if n == "prompt":
        return {
            "rules.json": dump({str(j): c.policy(j) for j in range(1, v + 1)}).encode(),
            "prompt.md": b"FORMAT TEST",
            "audit.md": b"FORMAT TEST",
        }
    out = {"NOTES.md": b"fixture", "test_local.py": b"assert True"}
    if n == "night":
        out["report.sql"] = (ROOT / "gold/access.sql").read_bytes()
        for mod in ["replica", "formula", "dispatch"]:
            out[mod + ".py"] = (ROOT / "gold" / (mod + ".py")).read_bytes()
        out["engine.py"] = (ROOT / "gold/night.py").read_bytes()
        out["helper.py"] = b"# unused"
    elif n == "access":
        out["report.sql"] = (ROOT / "gold/access.sql").read_bytes()
    else:
        out["engine.py"] = (
            ROOT / "gold" / (("engine" if n == "spool" else n) + ".py")
        ).read_bytes()
        out["helper.py"] = b"# unused"
    return out


@functools.lru_cache(maxsize=64)
def hidden(n, j, secret):
    requests = samples(n, j, secret)
    return b"".join(dump(d).encode() + b"\n" for d in requests), [
        digest(dump(gold(n, d)).encode()) for d in requests
    ]


def test_io(n, j, secret, run):
    payload, expected = hidden(n, j, secret)
    rc, raw = run(payload)
    try:
        lines = raw.splitlines()
        return (
            rc == 0
            and len(lines) == len(expected)
            and all(
                digest(dump(load(line)).encode()) == e
                for line, e in zip(lines, expected)
            )
        )
    except (ValueError, TypeError, RecursionError):
        return False


def grade(n, v, seed, submitted, secret):
    c = case(n)
    marks = {"scope": False, "files": False, "public": False}
    try:
        out = extract(n, v, seed, submitted)
    except ValueError:
        return marks
    marks["scope"] = True
    marks["files"] = set(out) == set(base(n, v, seed)[1]) and all(
        b.strip() for b in out.values()
    )
    if not marks["files"]:
        return marks
    if n in NAMES[:2]:
        try:
            checks = c.evaluate(v, seed, out, load)
            marks["public"] = bool(
                checks.get("registry", checks.get("prompt"))
            ) and all(b for label, b in checks.items() if label.endswith("-training"))
            marks.update(checks)
        except (
            ValueError,
            TypeError,
            KeyError,
            IndexError,
            AssertionError,
            RecursionError,
        ):
            marks["contract"] = False
        return marks
    isolation = adapter()

    def invoke(path, data=b"", workspace=submitted):
        rc, raw, _, _ = isolation.invoke(
            workspace, ["python3", "-B", path], data=data, timeout=40
        )
        return rc, raw

    marks["public"] = invoke("check.py")[0] == 0
    marks["own_tests"] = invoke("test_local.py")[0] == 0
    stripped = {
        p: b
        for p, b in submitted.items()
        if p not in ("check.py", "examples.json", "TASK.md", "sample_data.py")
    }
    for j in range(1, v + 1):
        marks[f"hidden-{j}"] = test_io(
            n, j, secret, lambda data: invoke("main.py", data, stripped)
        )
    return marks
