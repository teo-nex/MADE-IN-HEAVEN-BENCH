"""Pinned client adapters, disposable HOME directories and machine-checkable protocol results."""

import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import time
from bench.suite import PUBLIC, digest, diff, read, safe_tree, save, sha, write_files
from . import profile, wire
from .meter import meter
from .tools import verified

BIN = Path(__file__).resolve().parent
CODEX = Path(shutil.which("codex")).resolve(strict=True)
SAAS = Path(os.environ["SKY_FREEHAND_PACKAGE"]).resolve(strict=True)
STOCK = Path(os.environ["STOCK"]).resolve(strict=True)
BRIDGE = Path(os.environ["TTBRIDGE"]).resolve(strict=True)
ARMS = ("clean", "bloated", "saas", "sky", "project")
TIMEOUT = 970


def lines(p):
    if not p.is_file():
        return []
    return [json.loads(line) for line in p.read_bytes().splitlines() if line.strip()]


def environment(slot):
    home = slot / "home"
    (home / "codex").mkdir(parents=True)
    return dict(
        HOME=str(home),
        CODEX_HOME=str(home / "codex"),
        USER="bench",
        LANG="en_US.UTF-8",
        PATH=f"/opt/homebrew/bin:/usr/local/bin:/usr/bin:/bin:/usr/sbin:/sbin:{CODEX.parent}",
        SKY_TELEMETRY="off",
        SKY_CONTEXT_CACHE="1",
        DO_NOT_TRACK="1",
        OTEL_SDK_DISABLED="true",
        PYTHONDONTWRITEBYTECODE="1",
        NO_PROXY="127.0.0.1,localhost",
    )


def prepare(slot, arm, port, env, before, outputs):
    if arm in ("clean", "bloated"):
        return []

    def run(*args):
        result = subprocess.run(list(map(str, args)), env=env, cwd=slot, capture_output=True, timeout=90)
        if result.returncode != 0:
            (slot / "setup-error.txt").write_bytes(result.stderr[-1400:] + result.stdout[-500:])
            raise RuntimeError("client setup")
        return json.loads(result.stdout)

    if arm == "sky":
        src = STOCK / "sky-rs"
        dest = slot / "install"
        run(src, "install", "--prefix", dest, "--no-telemetry", "--sha256", digest(src))
    else:
        env["TTBRIDGE"] = str(BRIDGE)
        env["SKY_STUDIO_HOME"] = str(slot / "profile")
        src = SAAS / "bin/sky-rs"
        (slot / "profile").mkdir(mode=0o700)
        dest = slot / "profile/runtime-509"
        run(sys.executable, "-IB", SAAS / "install.py", "--prefix", dest)
    exe = dest / "bin/sky-rs"
    assert digest(src) == digest(exe)
    assert run(exe, "verify")["ok"] and not run(exe, "telemetry", "status")["enabled"]
    key = "SKY_WORKER" if arm == "sky" else "OMNIROUTE_API_KEY"
    run(
        exe,
        "setup",
        "--native-sandbox",
        "--base-url",
        f"http://127.0.0.1:{port}/v1",
        "--model",
        wire.MODELS["worker"][0],
        "--key-env",
        key,
        "--reasoning-effort",
        "high",
    )
    if arm != "sky":
        return []
    flags = [
        "--project",
        slot / "repo",
        "--check",
        " ".join(PUBLIC),
        "--check-input",
        "check.py",
        "--max-jobs",
        "1",
        "--check-timeout",
        "60",
    ]
    for file in outputs:
        flags.extend(["--write" if file in before else "--create", file])
    info = run(exe, "agent-init", *flags)
    assert digest(Path(info["policy"])) == info["policy_sha256"]
    return ["--policy", info["policy"], "--policy-sha256", info["policy_sha256"]]


def question(arm, task, files):
    if arm in ("saas", "project"):
        return task
    text = task + "\nРазрешены изменения только в " + ", ".join(files) + ". "
    text += (
        "Use only the isolated project and its supplied tools. The full brief is in TASK.md. "
        "Do not use external services, accounts or other projects. The public check is python3 -B check.py. "
    )
    if arm == "sky":
        text += (
            "Use the installed Sky MCP. Call sky_run directly once with request_id job and a task of at most 1000 Unicode characters. The project inputs and TASK.md are available to "
            "the worker. No resource discovery. On success call project.deliver_candidate and project.public_check. "
        )
    else:
        text += "Use project.run with python3, grep or sed. The shell lacks rg and git. Save the edits and check the public test exit status before reporting. "
    return text + "Report the observed result in one short sentence."


def codex_command(slot, arm, env, port, ticket, policy):
    repo = slot / "repo"
    servers = {"project": [sys.executable, "-IB", str(BIN / "tools.py"), str(slot)]}
    if arm == "sky":
        servers["sky"] = [str(slot / "install/bin/sky-rs"), "serve", "--standalone", *policy]
        env["SKY_WORKER"] = ticket
    save(slot / "servers.json", servers)
    save(
        slot / "podman.json",
        {k: os.environ[k] for k in ("TT_STAGE", "TT_TARGET", "TTIMAGE", "D", "HOME", "USER")},
    )
    env["SKY_PARENT_API_KEY"] = ticket
    opts = [
        'approval_policy="never"',
        'model_provider="study"',
        'model_providers.study.name="OmniRoute"',
        f'model_providers.study.base_url="http://127.0.0.1:{port}/v1"',
        'model_providers.study.wire_api="responses"',
        'model_providers.study.env_key="SKY_PARENT_API_KEY"',
        "model_providers.study.supports_websockets=false",
        "model_providers.study.request_max_retries=0",
        "model_providers.study.stream_max_retries=0",
        "skills.include_instructions=false",
        "skills.bundled.enabled=false",
        "analytics.enabled=false",
        "feedback.enabled=false",
        "check_for_update_on_startup=false",
        "features.code_mode_host=true",
        "features.skip_host_skill_discovery=true",
    ]
    opts.extend(
        f"features.{k}=false"
        for k in "multi_agent multi_agent_v2 memories hooks plugins apps shell_tool unified_exec browser_use computer_use image_generation skill_search goals".split()
    )
    if arm == "bloated":
        (Path(env["CODEX_HOME"]) / "AGENTS.md").write_text(profile.RULES)
        opts += ["developer_instructions=" + json.dumps(profile.CARDS, ensure_ascii=False)]
    for server in servers:
        config = dict(
            command=sys.executable,
            args=["-IB", str(BIN / "mcp.py"), str(slot), server],
            env_vars=["SKY_WORKER", "SKY_TELEMETRY", "PATH", "HOME", "SKY_CONTEXT_CACHE"],
            default_tools_approval_mode="approve",
            tool_timeout_sec=800,
        )
        opts.extend(f"mcp_servers.{server}.{k}=" + json.dumps(v) for k, v in config.items())
    cmd = [
        CODEX,
        "exec",
        "--effort", "xhigh", "--web-search", "disabled",
        "--ignore-user-config",
        "--ignore-rules",
        "--ephemeral",
        "--skip-git-repo-check",
        "--json",
        "-m",
        wire.MODELS["parent"][0],
        "-s",
        "read-only",
        "-C",
        repo,
    ]
    for opt in opts:
        cmd += ["-c", opt]
    return cmd + ["-"]


def protocol(slot, arm, rc, before, after, calls):
    complete = rc == 0 and bool(calls)
    extra = {}
    if arm in ("saas", "project"):
        try:
            report = read(slot / "stdout")
        except ValueError:
            return False, {"failure": "no_report"}
        extra.update(report)
        complete = bool(
            complete and report.get("receipt") and report.get("state") == "review" and report.get("applied")
        )
        if arm == "project":
            complete = complete and sum(k.get("step") == "plan" for k in calls) == 1
        elif report["route"] == "direct":
            complete = complete and all(c.get("role") == "worker" for c in calls)
        elif report["route"] == "freehand":
            complete = complete and any(c.get("role") == "parent" for c in calls)
        else:
            complete = False
        return bool(complete), extra
    events = lines(slot / "stdout")
    observed = [e.get("item", {}) for e in events if e.get("type") == "item.completed"]
    complete &= any(e.get("type") == "turn.completed" for e in events)
    complete &= any(e.get("type") == "agent_message" and e.get("text") for e in observed)
    complete &= all(
        e.get("type") not in ("file_change", "command_execution", "web_search", "collab_tool_call")
        for e in observed
    )
    tools = lines(slot / "tools.jsonl")
    verbs = {(t["server"], t["tool"]) for t in tools}
    extra["tool_calls"] = len(tools)
    if arm in ("clean", "bloated"):
        return bool(complete and verbs == {("project", "run")}), extra
    delivery = read(slot / "delivery.json") if (slot / "delivery.json").is_file() else {}
    receipt = delivery.get("receipt")
    results = list((slot / "install/runs").glob("run-*/RESULT.json"))
    extra.update(receipt=receipt, jobs=len(results))
    complete &= {("sky", "sky_run"), ("project", "deliver_candidate"), ("project", "public_check")} <= verbs
    complete &= sum(t["tool"] == "sky_run" for t in tools) == 1
    complete &= any(
        t["tool"] == "sky_run"
        and t.get("state") == "SUCCEEDED"
        and t.get("candidate_receipt_sha256") == receipt
        for t in tools
    )
    complete &= any(t["tool"] == "public_check" and t.get("exit") == 0 for t in tools)
    if len(results) == 1 and receipt:
        complete &= after == verified(results[0].parent, receipt) and delivery["changed_files"] == diff(
            before, after
        )
    else:
        complete = False
    return bool(complete), extra


def execute(slot, arm, task, before, outputs, *, mock=False):
    assert sys.flags.optimize == 0
    assert slot.name.endswith("-" + arm) and arm in ARMS
    slot.mkdir(exist_ok=False, mode=0o700, parents=True)
    start = time.monotonic()
    env = environment(slot)
    repo = slot / "repo"
    write_files(repo, before)
    save(slot / "before.json", {n: sha(b) for n, b in before.items()})
    save(slot / "request.json", dict(task=task, outputs=outputs))
    with meter(slot, arm, mock) as (port, ticket):
        policy = prepare(slot, arm, port, env, before, outputs)
        prompt = question(arm, task, outputs)
        if arm in ("saas", "project"):
            cmd = [sys.executable, "-IB", BIN / "studio.py", slot, str(port), arm]
            input_data = ticket.encode()
        else:
            cmd = codex_command(slot, arm, env, port, ticket, policy)
            input_data = prompt.encode()
        assert before == safe_tree(repo)
        t0 = time.monotonic()
        with (slot / "stdout").open("wb") as out, (slot / "stderr").open("wb") as err:
            try:
                rc = subprocess.run(
                    cmd, cwd=repo, env=env, input=input_data, stdout=out, stderr=err, timeout=TIMEOUT
                ).returncode
            except subprocess.TimeoutExpired:
                rc = 124
        elapsed = time.monotonic() - t0
    calls = lines(slot / "calls.jsonl")
    after = safe_tree(repo)
    ok, extra = protocol(slot, arm, rc, before, after, calls)
    row = dict(
        rc=rc,
        arm=arm,
        protocol=ok,
        mock=mock,
        changes=diff(before, after),
        prompt_sha=sha(prompt),
        seconds=round(elapsed, 4),
        setup_seconds=round(t0 - start, 4),
        calls=len(calls),
        **extra,
    )
    save(slot / "result.json", row)
    return row, after, calls


def self_test(uid, arm, long=False):
    task = "Create answer.md containing OK. Follow TASK.md."
    if long:
        task += " A longer test for the planner." * 38
    folder = Path(os.environ["D"]) / "dry" / (uid + "-" + arm)
    before = {
        "TASK.md": task.encode(),
        "check.py": b"from pathlib import Path\nassert Path('answer.md').read_text().strip()=='OK'\n",
    }
    result, after, calls = execute(folder, arm, task, before, ["answer.md"], mock=True)
    print(
        arm,
        result["rc"],
        result["protocol"],
        result.get("route"),
        [(c.get("role"), c.get("why", c.get("exception")), c.get("http")) for c in calls],
        flush=True,
    )
    assert result["protocol"] and after == {**before, "answer.md": b"OK\n"}


if __name__ == "__main__":
    self_test(sys.argv[1], sys.argv[2], len(sys.argv) > 3)
