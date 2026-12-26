"""Drive actual clients with synthetic responses for an in-suite control. No forwarding."""

import inspect
import os
import shlex
import tempfile
from pathlib import Path
from unittest.mock import patch
from suite import ROOT, ARMS, require, release, control, grade, adapter, hashes
from campaign import save, fingerprint


def main():
    adapter()
    from runner import clients, offline, wire

    before, outputs = release("brief", 1, 37)
    sample = control("brief", 1, 37)
    cmd = (
        " && ".join(
            "printf %s " + shlex.quote(b.decode()) + " >" + shlex.quote(n)
            for n, b in sample.items()
        )
        + " && python3 -B check.py"
    )
    # Change only the existing offline fixture data, keeping the upstream transport and client paths.
    src = inspect.getsource(offline.reply)
    src = (
        src[: src.index("    values =")]
        + "    values = sample_control\n"
        + src[src.index('    if role == "worker":') :]
    )
    src = src.replace(
        "\"printf 'OK\\\\n' > answer.md && python3 -B check.py\"", "command_control"
    ).replace("Create answer.md containing OK.", "Use the specified output files.")
    require("command_control" in src and "answer.md" not in src, "mock fixture changed")
    env = dict(vars(offline), command_control=cmd, sample_control=sample)
    exec(compile(src, "local_test_fixture", "exec"), env)
    testroot = Path(tempfile.mkdtemp(dir=os.environ["D"], prefix="smoke-"))
    receipts = []
    with (
        patch.object(offline, "reply", env["reply"]),
        patch.object(wire, "fetch", side_effect=AssertionError("network")),
        patch.object(wire, "key", side_effect=AssertionError("key")),
    ):
        for a in ARMS:
            slot = testroot / ("brief-" + a)
            result, after, calls = clients.execute(
                slot, a, before["TASK.md"].decode(), before, outputs, mock=True
            )
            row = dict(
                arm=a,
                protocol=result["protocol"],
                mock=result["mock"],
                calls=len(calls),
                route=result.get("route"),
                before=hashes(before),
                delivered=after == before | sample,
                marks=grade("brief", 1, 37, after, 502),
            )
            print(
                a,
                row["protocol"],
                row["delivered"],
                result.get("route"),
                slot,
                flush=True,
            )
            require(
                row["mock"]
                and row["delivered"]
                and row["protocol"]
                and all(row["marks"].values()),
                "failed protocol",
            )
            require(
                calls
                and all(c["mock"] and not c.get("exception") for c in calls)
                and not (slot / "forward.jsonl").exists(),
                "transport",
            )
            receipts.append(row)
    save(ROOT / "qa/smoke.json", dict(version=fingerprint(), receipts=receipts))


if __name__ == "__main__":
    main()
