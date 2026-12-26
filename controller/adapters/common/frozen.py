import os
import re
def private_marker(text):
    aliases = os.environ.get("BENCH_PRIVATE_ALIASES", "").split(",")
    for alias in [os.environ.get("USER", ""), *aliases]:
        alias = alias.strip()
        if len(alias) >= 3 and alias.lower() not in {"root", "user", "runner"}:
            match = re.search(re.escape(alias), text, re.I)
            if match:
                return match
    return re.search(r"/Users/|/Volumes/|\b(?:10\.\d+\.\d+\.\d+|192\.168\.\d+\.\d+|172\.(?:1[6-9]|2\d|3[01])\.\d+\.\d+)\b|(?:sk-[A-Za-z0-9_-]{20,}|gh[pousr]_[A-Za-z0-9]{20,}|github_pat_[A-Za-z0-9_]{25,}|AKIA[A-Z0-9]{16}|eyJ[A-Za-z0-9_-]{15,}\.[A-Za-z0-9_-]{15,}|-----BEGIN [\w ]*PRIVATE KEY-----|MEMORY_SUMMARY BEGINS|<oai-mem-citation>)", text, re.I)

