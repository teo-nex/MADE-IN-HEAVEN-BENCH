"""An ephemeral, networkless Podman mount. Never mount any repository or home directory."""

import fcntl
import json
import os
from pathlib import Path
import re
import subprocess
import tempfile
import time
from .suite import safe_tree, write_files


class EngineError(RuntimeError):
    pass


def invoke(files, args, *, data=b"", writable=False, timeout=40):
    stage = Path(os.environ["TT_STAGE"]).resolve(strict=True)
    target = Path(os.environ["TT_TARGET"])
    image = os.environ["TTIMAGE"]
    if not target.is_absolute() or not re.fullmatch("[a-f0-9]{64}", image):
        raise ValueError("use an absolute VM path and a pinned image id")
    if type(data) is not bytes:
        data = json.dumps(data, ensure_ascii=False).encode()
    with tempfile.TemporaryDirectory(prefix="tt-task-", dir=stage) as scratch:
        p = Path(scratch)
        write_files(p, files)
        mount = f"{target / p.name}:/work:{'rw' if writable else 'ro'}"
        uid = "tt-" + p.name.removeprefix("tt-task-")
        cmd = [
            "podman",
            "run",
            "--rm",
            "--init",
            "--pull=never",
            "--name",
            uid,
            "--network",
            "none",
            "--cap-drop",
            "all",
            "--security-opt",
            "no-new-privileges",
            "--read-only",
            "--pids-limit",
            "80",
            "--memory",
            "384m",
            "--cpus",
            "1",
            "--ulimit",
            "fsize=524288:524288",
            "--tmpfs",
            "/tmp:rw,noexec,size=32m",
            "-e",
            "HOME=/tmp",
            "-e",
            "PYTHONDONTWRITEBYTECODE=1",
            "-e",
            "PYTHONHASHSEED=137",
            "-v",
            mount,
            "-w",
            "/work",
            "-i",
            "--entrypoint",
            args[0],
            image,
            *args[1:],
        ]
        with (Path(os.environ["D"]) / "containers.lock").open("a") as lock:
            fcntl.flock(lock, fcntl.LOCK_EX)
            for num in range(2):
                try:
                    with tempfile.TemporaryFile() as out, tempfile.TemporaryFile() as err:
                        rc = subprocess.run(
                            cmd, input=data, stdout=out, stderr=err, timeout=timeout
                        ).returncode
                        out.seek(0)
                        err.seek(0)
                        stdout, stderr = out.read(512 * 1024), err.read(64 * 1024)
                except subprocess.TimeoutExpired:
                    subprocess.run(["podman", "rm", "-f", uid], capture_output=True, timeout=15)
                    return 124, b"", b"wall limit", files
                startup = re.search(
                    rb"Error: preparing container [0-9a-f]{64} for attach: crun: (write to .uid_map.|mount .devpts.)",
                    stderr[:350],
                )
                if rc not in (125, 126) or not startup or num:
                    break
                time.sleep(0.4)  # only before a process was started
        if rc == 125 or (rc in (126, 127) and b"Error:" in stderr):
            raise EngineError(stderr[:300].decode(errors="replace"))
        return rc, stdout, stderr, safe_tree(p) if writable else files


def apply_edits(project, before, after):
    """The local copy was created by this attempt only. No symlinks are accepted."""
    if before != safe_tree(project):
        raise ValueError("working copy drift")
    for name in before.keys() - after.keys():
        (project / name).unlink()
    for name, value in after.items():
        p = project / name
        if before.get(name) != value:
            p.parent.mkdir(parents=True, exist_ok=True)
            p.write_bytes(value)
    if safe_tree(project) != after:
        raise ValueError("edit mismatch")
