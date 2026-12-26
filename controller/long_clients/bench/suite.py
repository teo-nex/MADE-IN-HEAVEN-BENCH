"""Separation between released inputs, per-arm workspaces and independent verification."""

from pathlib import Path
import hashlib
import json
import re
import stat

ROOT = Path(__file__).resolve().parents[1]
CASES = ROOT / "cases"
PUBLIC = ["python3", "-B", "check.py"]
NAMES = tuple(sorted(p.name for p in CASES.iterdir() if p.is_dir() and (p / "case.json").is_file()))


def sha(data):
    return hashlib.sha256(data if isinstance(data, bytes) else data.encode()).hexdigest()


def emit(data):
    return json.dumps(data, ensure_ascii=False, allow_nan=False, sort_keys=True, separators=(",", ":"))


def json_unique(text):
    def object_no_dupes(pairs):
        if len(dict(pairs)) != len(pairs):
            raise ValueError("duplicate key")
        return dict(pairs)

    def fail(t):
        raise ValueError("nonfinite")

    return json.loads(text, object_pairs_hook=object_no_dupes, parse_constant=fail)


def read(path):
    return json_unique(path.read_bytes())


def save(path, obj):
    tmp = path.with_name(path.name + ".pending")
    tmp.write_text(json.dumps(obj, ensure_ascii=False, allow_nan=False, indent=2, sort_keys=True) + "\n")
    tmp.replace(path)


def digest(path):
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def spec(name):
    if name not in NAMES:
        raise ValueError("unknown case")
    return read(CASES / name / "case.json")


def safe_tree(root, *, limit=262144):
    if root.is_symlink() or not root.is_dir():
        raise ValueError("not a project")
    files, size = {}, 0
    for file in root.rglob("*"):
        if len(files) >= 48 or len(file.relative_to(root).parts) > 8:
            raise ValueError("unexpected tree")
        info = file.lstat()
        rel = file.relative_to(root).as_posix()
        if stat.S_ISDIR(info.st_mode):
            continue
        if (
            not stat.S_ISREG(info.st_mode)
            or info.st_nlink != 1
            or info.st_size > limit
            or not re.fullmatch(r"[\w./ -]+", rel)
            or ".." in file.relative_to(root).parts
        ):
            raise ValueError("unsafe artifact")
        size += info.st_size
        if size > 2**20:
            raise ValueError("large project")
        files[rel] = file.read_bytes()
    return files


def material(name, phase=1, previous=None):
    case = spec(name)
    base = safe_tree(CASES / name / "seed")
    if phase == 1 and previous is None:
        task = case["task"]
    elif phase == 2 and "revision" in case and set(previous or {}) == set(case["outputs"]):
        # Same assignment, but the editor receives its own previous delivery. The new instruction wins.
        base.update(previous)
        base["check.py"] += b"\n" + (CASES / name / "revision.py").read_bytes()
        task = case["revision"]
    else:
        raise ValueError("invalid stage")
    spec_text = "# Задача\n\n" + case["task"] + "\n"
    if phase == 2:
        spec_text += "\n## Новое требование имеет приоритет\n\n" + task + "\n"
    spec_text += (
        "\nДопустимые изменения — " + ", ".join(case["outputs"]) + ".\nПроверка — `python3 -B check.py`.\n"
    )
    base["TASK.md"] = spec_text.encode()
    return task, base, case["outputs"]


def diff(before, after):
    return {
        name: sha(after[name]) if name in after else None
        for name in sorted(set(before) | set(after))
        if before.get(name) != after.get(name)
    }


def exact_scope(before, after, scope):
    changes = diff(before, after)
    return (
        set(changes) == set(scope)
        and all(after.get(name, b"").strip() for name in scope)
        and all(b"\0" not in after[name] for name in scope)
    )


def write_files(root, files):
    root.mkdir(parents=True, exist_ok=True)
    for name, data in files.items():
        rel = Path(name)
        if rel.is_absolute() or ".." in rel.parts:
            raise ValueError("invalid relative path")
        target = root / rel
        target.parent.mkdir(parents=True, exist_ok=True)
        with target.open("xb") as f:
            f.write(data)
