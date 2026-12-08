#!/usr/bin/env python3
"""Check a PR description against the aios-pr-create standard.

  python check_pr_body.py <body.md | payload.json>   # exit 0 = passes, 1 = prints what is missing

A .json file is read as an API payload: its `description` (Bitbucket) or `body` (GitHub) is checked.
Used by the skill before filing and by setup/hooks/claude-pr-guard.py. Stdlib only.
"""

import json
import re
import sys
from pathlib import Path

# (what is missing, pattern that proves it is there). Headings or bold labels, any level, case-insensitive.
REQUIRED = [
    ("a problem statement ('**Problem:**' or a Problem / Why / Context heading)",
     r"^\s*(#{1,6}\s+|\*\*)[^\n]*\b(problem|why|context|background|motivation)\b"),
    ("a 'Not in this PR' section (or 'Out of scope' / 'Known limitations'; 'Nothing left out.' is fine)",
     r"^\s*#{1,6}\s+[^\n]*\b(not (fixed|done|included|in this (pr|pull request))|out of scope|left out|known limitations)\b"),
    ("a 'How it was tested' section (or Testing / Verification / Evidence)",
     r"^\s*#{1,6}\s+[^\n]*\b(test(ed|ing|s)?|verif(y|ied|ication)|evidence|proven)\b"),
]
PLACEHOLDER = re.compile(r"<[a-z][^<>\n]{1,60}>|\bTBD\b|\bTODO\b", re.I)
HTML_TAG = re.compile(r"</?(br|img|details|summary|sub|sup|kbd|p|b|i|a)\b[^>]*>", re.I)
MIN_CHARS = 300


def body_of(path):
    text = Path(path).read_text(encoding="utf-8-sig")
    if path.lower().endswith(".json"):
        data = json.loads(text)
        return data.get("description") or data.get("body") or ""
    return text


def problems(body):
    prose = re.sub(r"```.*?```|`[^`\n]*`", "", body, flags=re.S)  # code is allowed to contain <T>, TODO
    out = [f"missing {what}" for what, pat in REQUIRED if not re.search(pat, body, re.I | re.M)]
    if len(body.strip()) < MIN_CHARS:
        out.append(f"too short ({len(body.strip())} chars): a reviewer cannot act on it")
    left = PLACEHOLDER.findall(HTML_TAG.sub("", prose))
    if left:
        out.append(f"unfilled placeholders: {', '.join(sorted(set(left))[:5])}")
    return out


def main(argv):
    if len(argv) != 2:
        print(__doc__.strip().splitlines()[2].strip())
        return 2
    found = problems(body_of(argv[1]))
    for p in found:
        print(f"- {p}")
    return 1 if found else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
