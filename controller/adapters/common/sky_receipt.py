"""Model-facing projection for Skybench's verified local delivery adapter."""

import json
from pathlib import Path


def project_receipt(raw: bytes, install: Path) -> bytes:
    """Hide only host paths owned by this slot. Never edit the local record."""
    if not raw.strip():
        return raw
    envelope = json.loads(raw)
    result = envelope.get("result")
    if not isinstance(result, dict):
        return raw
    changed = False
    runs = install.absolute() / "runs"
    for item in result.get("content", []):
        if item.get("type") != "text":
            continue
        try:
            receipt = json.loads(item["text"])
        except (KeyError, ValueError, TypeError):
            continue
        if not isinstance(receipt, dict) or "state" not in receipt:
            continue
        removed = drop_paths(receipt, runs, ("candidate", "evidence_directory"))
        final = receipt.get("final")
        nested = final.get("result") if isinstance(final, dict) else None
        if isinstance(nested, dict):
            removed |= drop_paths(nested, runs, ("candidate", "artifacts", "telemetry_file"))
        if removed:
            item["text"] = json.dumps(receipt, ensure_ascii=False, separators=(",", ":"))
            changed = True
    return json.dumps(envelope, ensure_ascii=False).encode() if changed else raw


def drop_paths(record, runs, keys):
    removed = False
    for key in keys:
        value = record.get(key)
        if value is None or (key == "telemetry_file" and value == "events.jsonl"):
            continue
        if not isinstance(value, str) or ".." in Path(value).parts or not Path(value).is_relative_to(runs):
            raise ValueError("unexpected path in Sky receipt")
        del record[key]
        removed = True
    return removed


def study_schema(raw: bytes) -> bytes:
    """One Sky job per fresh slot. Constrain its ID before the model chooses one."""
    envelope = json.loads(raw)
    tools = envelope.get("result", {}).get("tools", [])
    for tool in tools:
        if tool.get("name") != "sky_run":
            continue
        props = tool["inputSchema"]["properties"]
        props["request_id"].update(enum=["job"], description="Use job for this isolated request.")
        props["task"]["maxLength"] = min(1000, props["task"].get("maxLength", 1000))
    return json.dumps(envelope, ensure_ascii=False).encode()
