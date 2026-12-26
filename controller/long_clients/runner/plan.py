"""Reproducible design. No model traffic. Run once before launching measured slots."""

import collections
import os
from pathlib import Path
import platform
import random
import subprocess
import sys

from bench.suite import NAMES, ROOT, digest, emit, material, read, save, sha, spec
from .clients import ARMS, BRIDGE, CODEX, SAAS, STOCK, TIMEOUT, question
from . import meter, profile, wire

REG = ROOT / "docs/registration.json"
SEED = 20261224
RATES = {"parent": [2.0, 0.10, 10.0], "parent_long": [4.0, 0.20, 15.0], "worker": [0.15, 0.003, 0.60]}
LIMITS = {
    "concurrent": 4,
    "review_calls": 1900,
    "review_tokens": 18_000_000,
    "review_cost_usd": 15,
    "review_hours": 5,
    "per_role_calls": meter.LIMIT,
    "per_client_seconds": TIMEOUT,
}


def sequence():
    rng = random.Random(SEED)
    names = list(NAMES)
    rng.shuffle(names)
    # Ten Williams rows for five arms, twice. Every ordered transition occurs four times.
    rows = []
    for _ in range(2):
        labels = list(ARMS)
        rng.shuffle(labels)
        base = [[labels[(i + k) % 5] for k in (0, 1, 4, 2, 3)] for i in range(5)]
        block = base + [list(reversed(x)) for x in base]
        rng.shuffle(block)
        rows.extend(block)
    assert all(set(collections.Counter(x).values()) == {4} for x in zip(*rows))
    transitions = collections.Counter((a, b) for x in rows for a, b in zip(x, x[1:]))
    assert len(transitions) == 20 and set(transitions.values()) == {4}
    return [dict(index=i, case=n, order=row) for i, (n, row) in enumerate(zip(names, rows, strict=True), 1)]


def hashes():
    return {
        str(p.relative_to(ROOT)): digest(p)
        for part in ("cases", "bench", "runner", "research", "tests")
        for p in sorted((ROOT / part).rglob("*"))
        if p.is_file()
        and "__pycache__" not in p.parts
        and p.suffix not in (".pyc", ".tmp")
        and not p.name.startswith(".")
    }


def identities():
    def version(*args):
        return subprocess.check_output(args, text=True).strip()
    release = Path(os.environ["TT_RELEASE"])
    files = {str(p.relative_to(BRIDGE)): digest(p) for p in sorted(BRIDGE.rglob("*")) if p.is_file()}
    assert "server.py" in files
    return {
        "platform": platform.mac_ver()[0],
        "architecture": platform.machine(),
        "python": platform.python_version(),
        "codex": version(CODEX, "--version"),
        "codex_sha256": digest(CODEX),
        "sky": {
            "version": "0.1.0-beta.5.0.10",
            "commit": (STOCK / "SOURCE_COMMIT").read_text().strip(),
            "archive_sha256": digest(Path(os.environ["TT_SKY_ARCHIVE"])),
            "binary_sha256": digest(STOCK / "sky-rs"),
        },
        "studio": {
            "version": "0.3.0",
            "commit": "7cfb83d73edaa6801e13b630b4e8680f5ffe6517",
            "archive_sha256": digest(release),
            "bridge_tree_sha256": sha(emit(files)),
            "engine": "0.1.0-beta.5.0.9",
            "binary_sha256": digest(SAAS / "bin/sky-rs"),
            "freehand": read(SAAS / "freehand/PINS.json")["version"],
        },
        "python_image": os.environ["TTIMAGE"],
        "podman": version("podman", "--version"),
        "browser": version(os.environ["SKY_CHROMIUM"], "--version"),
        "playwright": version(
            os.environ["UIPY"],
            "-IB",
            "-c",
            "import importlib.metadata;print(importlib.metadata.version('playwright'))",
        ),
        "context": {
            "cards": 125,
            "cards_sha256": sha(profile.CARDS),
            "rules_sha256": sha(profile.RULES),
            "bytes": len((profile.CARDS + profile.RULES).encode()),
        },
    }


def build():
    cases = {}
    for name in NAMES:
        fields = spec(name)
        task, tree, outputs = material(name)
        stages = [task] + ([fields["revision"]] if "revision" in fields else [])
        cases[name] = {
            "category": fields["category"],
            "outputs": outputs,
            "stages": len(stages),
            "base": {k: sha(v) for k, v in tree.items()},
            "prompts": [{a: sha(question(a, s, outputs)) for a in ARMS} for s in stages],
        }
    return dict(
        suite="TeoTaskBench v1",
        seed=SEED,
        arms=ARMS,
        primary=list(ARMS[:4]),
        diagnostic="project",
        schedule=sequence(),
        cases=cases,
        models={role: {"model": n, "effort": e} for role, (n, e, _) in wire.MODELS.items()},
        machines=identities(),
        files=hashes(),
        rates_usd_per_million=RATES,
        limits=LIMITS,
        protocol_sha256=digest(ROOT / "docs/protocol.md"),
    )


def check():
    if not __debug__:
        raise RuntimeError("do not run with assertions disabled")
    expected = read(REG)
    if emit(build()) != emit(expected):
        raise RuntimeError("material or installation differs from registration")
    return expected


if __name__ == "__main__":
    if "--freeze" in sys.argv:
        if REG.exists():
            raise FileExistsError("registration already exists")
        save(REG, build())
    plan = check()
    print(len(plan["cases"]), "tasks", len(plan["schedule"]) * len(ARMS), "workflows", digest(REG))
