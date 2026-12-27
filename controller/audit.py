"""Offline diagnostic index. Only allow-listed categories leave the study directory."""
import csv
import io
import json
import re
from collections import Counter
from pathlib import Path

TOOLS = set("code_compute code_read code_write code_change code_verify code_search code_task code_run "
            "sky_run sky_result sky_status deliver_candidate public_check run lookup".split())
CODES = set("INVALID_ARGUMENTS INVALID_TURN FILE_NOT_FOUND STALE_READ DENIED OUTPUT_LIMIT CONTEXT_LIMIT "
            "MODEL_PROVIDER_UNAVAILABLE TURN_BUDGET_EXCEEDED TOOL_BUDGET_EXCEEDED TOOL_FAILED ROW_TIMEOUT "
            "TimeoutError IncompleteRead RuntimeError CHECK_BACKEND_FAILED DEADLINE_EXCEEDED "
            "INCOMPLETE_SUBMISSION COMMAND_FAILED NO_VERIFY_PROGRESS".split())
REASONS = CODES | set("no_submission manual grader no_worker protocol local_filter transport timeout "
                      "engine_outage awaiting_assessment".split())


def safe(value, choices):
    return value if isinstance(value, str) and value in choices else "other"


def records(path):
    if path.is_file():
        for line in path.read_bytes().splitlines():
            if line.strip():
                yield json.loads(line)


def diagnostic(slot):
    """Count distinct layers separately. A failed turn can also fail a worker."""
    counts = Counter()
    files = Counter()
    flags = Counter()
    def log(path):
        if path.is_file():
            files[path.name] += 1
        return records(path)

    if (slot / "engine-outage").exists():
        counts["sandbox.engine_outage"] += 1
    sent = []
    for row in log(slot / "calls.jsonl"):
        role = safe(row.get("role"), {"worker", "parent"})
        if row.get("sent") is True:
            sent.append(row["id"])
        if row.get("guard"):
            counts[role + ".guard." + safe(row["guard"], {"credential", "marker", "local_path", "mail"})] += 1
        elif row.get("exception"):
            counts[role + ".transport." + safe(row["exception"], CODES)] += 1
        elif row.get("error") or row.get("http") != 200 or row.get("state") != "completed":
            counts[role + ".response_error"] += 1
    forwards = [row["id"] for row in log(slot / "forward.jsonl")]
    if sorted(forwards) != sorted(sent):
        counts["meter.forward_mismatch"] += 1
    for row in log(slot / "tools.jsonl"):
        tool = safe(row.get("tool"), TOOLS)
        if row.get("error"):
            counts["mcp." + tool + ".error"] += 1
        elif row.get("exit"):
            code = row["exit"] if type(row["exit"]) is int and -256 <= row["exit"] <= 255 else "other"
            counts[f"project.{tool}.exit_{code}"] += 1
        elif row.get("state") in {"FAILED", "CANCELLED"}:
            counts["mcp." + tool + ".failed"] += 1
    for name in ("lookups.jsonl", "lookup-proof.jsonl"):
        for row in log(slot / name):
            if row.get("ok") is False:
                counts["lookup.failed"] += 1
    for row in log(slot / "stdout"):
        item = row.get("item", {})
        if row.get("type") in ("error", "turn.failed"):
            counts["client." + row["type"]] += 1
        if row.get("type") != "item.completed":
            continue
        if item.get("type") == "error":
            if item.get("message", "").startswith("Under-development features enabled"):
                flags["experimental_config"] += 1
            else:
                counts["client.item_error"] += 1
        if item.get("type") != "mcp_tool_call":
            continue
        args = item.get("arguments") or {}
        if item.get("tool") == "sky_run" and isinstance(args, dict):
            if len(args.get("task", "")) > 1000:
                counts["mcp.task_too_long"] += 1
            if re.fullmatch(r"task-[a-zA-Z0-9_-]{20,}", args.get("request_id") or ""):
                flags["request_id_pattern"] += 1
        if item.get("tool") == "run":
            for chunk in (item.get("result") or {}).get("content", []):
                try:
                    parsed = json.loads(chunk.get("text", ""))
                except ValueError:
                    continue
                if isinstance(parsed, dict) and parsed.get("exit") == 127:
                    for command in ("rg", "git"):
                        if command + ": not found" in parsed.get("output", ""):
                            counts["shell.missing_" + command] += 1
    for folder in slot.glob("install/runs/run-*"):
        for row in log(folder / "events.jsonl"):
            event = row.get("event")
            if event == "model_response":
                u = row.get("usage") or {}
                if u.get("output_tokens") and u.get("reasoning_tokens") == u["output_tokens"]:
                    flags["all_output_reasoning"] += 1
            elif event == "check_done":
                if row.get("exit_code") != 0:
                    counts["worker.check_failed"] += 1
                for field in ("timed_out", "output_truncated"):
                    if row.get(field):
                        counts["worker.check_" + field] += 1
                for field in ("integrity_ok", "backend_ok"):
                    if row.get(field) is False:
                        counts["worker.check_" + field + "_false"] += 1
            elif event == "verification_repeated":
                counts["worker.repeated_check"] += 1
            elif row.get("ok") is False:
                if event == "tool_done":
                    key = "tool." + safe(row.get("tool"), TOOLS)
                else:
                    key = safe(event, {"check_preflight_done", "check_done", "run_done", "turn_done"})
                code = safe(row["error_code"], CODES) if row.get("error_code") else "failed"
                counts["worker." + key + "." + code] += 1
        if (folder / "RESULT.json").is_file():
            result = json.loads((folder / "RESULT.json").read_bytes())
            if result.get("error"):
                counts["receipt." + safe(result["error"], CODES)] += 1
        elif (folder / "events.jsonl").exists():
            counts["receipt.missing"] += 1
    # Resumed Codex sessions mirror the client stream. Index only the
    # presence of a session-level abort. Never copy transcript contents.
    for path in slot.glob("home/codex/sessions/**/rollout-*.jsonl"):
        files["session"] += 1
        for row in records(path):
            if row.get("type") == "event_msg" and row.get("payload", {}).get("type") in ("error", "turn_aborted"):
                counts["session.abort"] += 1
    paths = [slot / n for n in ("project.log", "sky.log", "stderr", "relay.err", "click-grade.log")]
    paths.extend(slot.glob("install/runs/*/**/stderr.log"))
    for path in paths:
        if not path.is_file():
            continue
        files[path.name] += 1
        for line in path.read_text(errors="replace").splitlines():
            if line.startswith("Traceback (most recent call last)"):
                counts["relay.traceback" if path.name == "relay.err" else "runtime.traceback"] += 1
            if "is deprecated" in line:
                flags["deprecated_option"] += 1
            if not line.startswith("{"):
                continue
            try:
                entry = json.loads(line)
            except ValueError:
                counts["runtime.invalid_log_line"] += 1
                continue
            if entry.get("event") == "turn_done" and entry.get("error"):
                counts["turn." + safe(entry["error"], CODES)] += 1
            if entry.get("event") == "context_limit":
                counts["history.append_limit"] += 1
    return counts, files, flags


def audit(h, out):
    h.require(h.ROOT.is_dir(), "study directory missing")
    rows, seen = [], set()
    totals, files, diagnostics, controls = Counter(), Counter(), Counter(), Counter()
    states, causes = Counter(), Counter()
    for task in h.inventory():
        if task["needs"]:
            continue
        for arm in h.ARMS:
            observed = h.observed(task, arm)
            state = observed["state"]
            states[state] += 1
            if state == "queued":
                continue
            folder = h.location(task, arm)
            seen.add(folder)
            parts = [folder]
            if task["lane"] == "workflows" and task["task"] == "chapters":
                parts = [folder.with_name(pre + folder.name) for pre in ("first-", "second-")]
            events, warnings = Counter(), Counter()
            for part in parts:
                seen.add(part)
                counts, inventory, flags = diagnostic(part)
                events.update(counts)
                warnings.update(flags)
                files.update(inventory)
            reason = safe(observed["reason"], REASONS) if observed.get("reason") else ""
            if state == "fail":
                causes[reason or "unknown"] += 1
            totals.update(events)
            diagnostics.update(warnings)
            seconds = observed.get("seconds")
            if seconds is None and (folder / "result.json").is_file():
                seconds = h.read(folder / "result.json").get("seconds")
            h.require(seconds is None or type(seconds) in (float, int), "bad elapsed time")
            rows.append(dict(task=task["id"], arm=arm, state=state, reason=reason,
                             seconds=seconds, events=events, warnings=warnings))
    for folder in [*h.ROOT.glob("core/*/run/slots/*"), *h.ROOT.glob("long/slots/*")]:
        if not folder.is_dir() or folder in seen:
            continue
        h.require(folder.name.startswith(("probe-", "control-")), "unclassified slot")
        events, inventory, flags = diagnostic(folder)
        controls["slots"] += 1
        controls.update(events)
        files.update(inventory)
    system = Counter()
    for p in [*h.ROOT.glob("*.log"), *h.ROOT.glob("*.err")]:
        files["controller"] += 1
        for line in p.read_text(errors="replace").splitlines():
            for match, category in (("Operation not permitted", "permission_denied"),
                                    ("bench.isolation.EngineError:", "engine_unavailable"),
                                    ("KeyboardInterrupt", "operator_interrupt"),
                                    ("AssertionError", "assertion"),
                                    ("Traceback (most recent call last)", "traceback")):
                if match in line:
                    system[category] += 1
    result = dict(states=states, failures=causes, events=totals, warnings=diagnostics, controls=controls,
                  controller=system, files=files, attempts=rows)
    out = Path(out)
    h.write(out / "audit.json", h.dump(result))
    stream = io.StringIO()
    table = csv.writer(stream, lineterminator="\n")
    table.writerow(["task", "arm", "state", "reason", "seconds", "layer", "event", "count"])
    for row in rows:
        base = [row[k] for k in ("task", "arm", "state", "reason", "seconds")]
        table.writerow([*base, "outcome", row["state"], 1])
        for layer in ("events", "warnings"):
            for name, count in sorted(row[layer].items()):
                table.writerow([*base, layer, name, count])
    h.write(out / "events.csv", stream.getvalue())
    print(h.dump({k:v for k,v in result.items() if k != "attempts"}))
    return result
