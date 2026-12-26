"""Preserve provider-reported cache counters with their original nesting and units."""

import math
import re


def cache_metrics(usage):
    fields = {}

    def visit(value, path):
        if len(path) > 10:
            return
        if isinstance(value, dict):
            for k, v in value.items():
                if isinstance(k, str) and re.fullmatch(r"[A-Za-z][A-Za-z0-9_]{0,79}", k):
                    visit(v, (*path, k))
        elif (
            type(value) in (int, float)
            and value >= 0
            and math.isfinite(value)
            and any("cach" in k.lower() for k in path)
        ):
            fields[".".join(path)] = value

    visit(usage, ())
    writes = {}
    reads = {}
    totals = []
    buckets = {}
    for path, value in fields.items():
        low = path.lower()
        piece = low.rsplit(".", 1)[-1]
        if "attribution" in low.split("."):
            # Per-item and request-field allocations add up to the independently reported request total.
            continue
        write = any(
            label in low
            for label in (
                "cache_creation",
                "cache_write",
                "cachecreation",
                "cachewrite",
                "cache_store",
                "cachestore",
                "cache_creation_input",
            )
        )
        if type(value) is int and (
            piece
            in (
                "cached_tokens",
                "cache_read_input_tokens",
                "cache_read_tokens",
                "cachereadinputtokens",
                "cachereadtokens",
                "cachedcontenttokencount",
                "cached_content_token_count",
            )
            or (
                ("cache_read." in low or "cacheread." in low)
                and piece in ("input_tokens", "tokens", "total_tokens")
            )
        ):
            reads[path] = value
        if (
            not write
            or type(value) is not int
            or ("token" not in piece and piece not in ("cache_write", "cache_creation"))
        ):
            continue
        writes[path] = value
        if re.search(r"(?:ephemeral_|ttl_)?[0-9]+(?:s|m|h|d)(?:_|$)", low):
            bucket = re.search(r"(?:ephemeral_|ttl_)?([0-9]+(?:s|m|h|d))(?:_|$)", low)[1]
            buckets.setdefault(bucket, set()).add(value)
        elif piece in (
            "cache_creation_input_tokens",
            "cache_write_input_tokens",
            "cache_write_tokens",
            "cache_creation_tokens",
            "cache_store_tokens",
            "cache_creation",
            "cache_write",
            "input_tokens",
            "tokens",
            "total_tokens",
            "cachecreationinputtokens",
            "cachewriteinputtokens",
            "cachewritetokens",
        ):
            totals.append(value)
    total = None
    method = None
    if len(set(totals)) == 1:
        total = totals[0]
        method = "upstream-total"
    elif (
        not totals and buckets and all(len(v) == 1 for v in buckets.values()) and len(writes) == len(buckets)
    ):
        total = sum(next(iter(v)) for v in buckets.values())
        method = "disjoint-ttl-buckets"
    return dict(
        observed=fields,
        read_fields=reads,
        read_tokens=next(iter(reads.values())) if len(set(reads.values())) == 1 else None,
        write_fields=writes,
        write_tokens=total,
        write_method=method,
    )
