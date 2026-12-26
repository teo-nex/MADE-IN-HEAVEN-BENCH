"""Check the frozen local evidence, without model or container access."""

from collections import Counter
import subprocess
import sys
from suite import NAMES, ARMS, ROOT, load, release, hashes, require
from campaign import schedule


def main():
    if not __debug__:
        raise SystemExit("use ordinary Python")
    subprocess.run([sys.executable, "-B", "-m", "unittest", "-q"], cwd=ROOT, check=True)
    subprocess.run([sys.executable, "-B", "stats/test_ci.py"], cwd=ROOT, check=True)
    controls = load((ROOT / "qa/controls.json").read_bytes())
    expected = {(n, j) for n in NAMES for j in range(1, 5)}
    require(
        len(controls) == len(expected)
        and {(x["task"], x["stage"]) for x in controls} == expected,
        "coverage",
    )
    caught = 0
    for row in controls:
        ok = row["reference"]
        bad = row["mutant"]
        require(
            all(v is True for v in ok.values()) and not all(bad.values()),
            "invalid control",
        )
        if row["task"] in NAMES[2:]:
            require(
                all(ok[f"hidden-{i}"] for i in range(1, row["stage"] + 1)),
                "missing regression group",
            )
        caught += int(bad["public"])
    smoke = load((ROOT / "qa/smoke.json").read_bytes())
    require([r["arm"] for r in smoke["receipts"]] == ARMS, "missing client")
    for row in smoke["receipts"]:
        require(
            row["mock"]
            and row["protocol"]
            and row["delivered"]
            and all(row["marks"].values()),
            "invalid smoke",
        )
        require(row["before"] == hashes(release("brief", 1, 37)[0]), "smoke drift")
    plan = list(schedule(NAMES, [37]))
    print(
        len(controls),
        "positive controls,",
        len(controls),
        "negative controls,",
        caught,
        "negative controls passed public check",
    )
    print(
        "Mock clients",
        len(smoke["receipts"]),
        "schedule",
        dict(Counter(r["arm"] for r in plan)),
    )


if __name__ == "__main__":
    main()
