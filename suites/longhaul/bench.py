#!/usr/bin/env python3
"""Longhaul controller. No model traffic without the explicit measure command."""

import argparse
import sys
import os
from pathlib import Path
from suite import NAMES, case, tree, release, extract, put, grade, dump, require
import campaign


def main():
    if not __debug__:
        sys.exit("Do not use -O")
    os.umask(0o077)
    parser = argparse.ArgumentParser()
    sub = parser.add_subparsers(dest="action", required=True)
    sub.add_parser("list")
    for name in ("export", "grade"):
        p = sub.add_parser(name)
        p.add_argument("task", choices=NAMES)
        p.add_argument("stage", type=int, choices=range(1, 5))
        p.add_argument("folder", type=Path)
        p.add_argument("--seed", type=int, default=37)
        if name == "export":
            p.add_argument("--previous", type=Path)
        else:
            p.add_argument("--holdout", type=int, default=502)
    for name in ("register", "measure", "blind", "report", "regrade"):
        p = sub.add_parser(name)
        p.add_argument("run", type=Path)
        if name == "register":
            p.add_argument("--tasks", nargs="+", choices=NAMES, default=NAMES)
            p.add_argument("--seeds", type=int, nargs="+", default=[37])
            p.add_argument("--budget", type=float, required=True)
        if name == "measure":
            p.add_argument("--max-attempts", type=int, required=True)
            p.add_argument("--ack-unknown")
        if name == "blind":
            p.add_argument("destination", type=Path)
    a = parser.parse_args()
    if a.action == "list":
        for n in NAMES:
            print(f"{n:10}", case(n).TITLE)
    elif a.action == "export":
        previous = None
        if a.previous:
            require(a.stage > 1, "no previous stage")
            previous = extract(a.task, a.stage - 1, a.seed, tree(a.previous))
        files, outputs = release(a.task, a.stage, a.seed, previous)
        put(a.folder, files)
        print("outputs", ", ".join(outputs))
    elif a.action == "grade":
        result = grade(a.task, a.stage, a.seed, tree(a.folder), a.holdout)
        print(dump(result))
        sys.exit(0 if all(result.values()) else 1)
    else:
        root = a.run.resolve()
        if a.action == "register":
            print("Scheduled", campaign.register(root, a.tasks, a.seeds, a.budget))
        if a.action == "measure":
            campaign.measure(root, a.max_attempts, a.ack_unknown)
        if a.action == "blind":
            campaign.packet(root, a.destination)
        if a.action == "report":
            campaign.report(root)
        if a.action == "regrade":
            campaign.regrade(root)


if __name__ == "__main__":
    main()
