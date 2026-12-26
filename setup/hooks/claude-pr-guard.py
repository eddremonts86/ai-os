#!/usr/bin/env python3
"""Claude Code PreToolUse hook (Bash, PowerShell): no PR is filed without the aios-pr-create standard.

The file-pr skill existed for months and was skipped: nothing made an agent load it, and repo
templates or a one-paragraph body won. This hook sees the command that opens or rewrites a PR
(gh pr create/edit, gh api .../pulls, a POST/PUT to Bitbucket's .../pull-requests, or .../pullrequests on Cloud) and runs
ai-config/skills/aios-pr-create/scripts/check_pr_body.py on the body file the command sends.
A body that fails, or one passed inline where it cannot be checked, is denied with the reason.

Not covered: PRs opened through a browser or from inside another script. Promotion PRs
(--base main --head dev) and updates that do not touch the description pass.
Off switch for an emergency: AIOS_PR_GUARD=off in Claude Code's environment.
Never breaks a session: bad input or an internal error exits 0 with no output.
"""

import json
import os
import re
import shlex
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "ai-config" / "skills" / "aios-pr-create" / "scripts"))
from check_pr_body import body_of, problems  # noqa: E402

# Only a command at the start of a shell segment counts: `grep "gh pr create"` or a commit message
# that mentions it is not a PR being filed.
SEG = r"(?:^|&&|\|\||[;\n|(])\s*(?:\S+=\S*\s+)*"
GH_PR = re.compile(SEG + r"gh\s+pr\s+(create|edit)\b")
GH_API = re.compile(SEG + r"gh\s+api\b[^\n;|]*\brepos/[^\s]+/pulls(/\d+)?(?=[\s\"']|$)")
BB_PR = re.compile(SEG + r"(?:curl|wget|http|Invoke-RestMethod|Invoke-WebRequest|irm|iwr)\b[^\n;|]*?"
                   r"/pull-?requests(/\d+)?(?=[?\s\"']|$)", re.I)
WRITES = re.compile(r"(-X|--request|-Method)\s*['\"]?(POST|PUT|PATCH)\b|--data\b|\s-d\s|--data-binary\b|-Body\b", re.I)
SKILL = "ai-config/skills/aios-pr-create/SKILL.md"


def deny(reason):
    print(json.dumps({"hookSpecificOutput": {"hookEventName": "PreToolUse", "permissionDecision": "deny",
                                             "permissionDecisionReason": reason}}))
    return 0


def body_files(cmd):
    """Files the command sends as body: --body-file X, -F body=@X, --data @X, --input X, -InFile X."""
    try:
        tokens = shlex.split(cmd, posix=True)
    except ValueError:
        tokens = cmd.split()
    out = []
    for i, t in enumerate(tokens):
        nxt = tokens[i + 1] if i + 1 < len(tokens) else ""
        if t in ("--body-file", "-InFile", "--input") and nxt:
            out.append(nxt)
        elif t.startswith("--body-file="):
            out.append(t.split("=", 1)[1])
        elif "@" in t and re.match(r"^(body=)?@|^--data(-binary)?=@", t):
            out.append(t.split("@", 1)[1])
        elif t in ("--data", "-d", "--data-binary") and nxt.startswith("@"):
            out.append(nxt[1:])
    return out


CD = re.compile(r"(?:^|&&|\|\||;|\n)\s*(?:cd|pushd|Set-Location|sl)\s+(?:-Path\s+)?(\"[^\"]+\"|'[^']+'|[^\s;&|]+)\s*(?=&&|\|\||;|\n)", re.I)


def native(f):
    """Git Bash hands over /c/Users/... and ~; Windows Python needs C:/Users/... and the home folder."""
    f = os.path.expanduser(f)
    return re.sub(r"^/([a-zA-Z])/", r"\1:/", f) if os.name == "nt" else f


# Shell variables set earlier in the same command: B=/x, export B="/x" (bash), $B = "/x", $env:B = "/x" (PowerShell).
ASSIGN = re.compile(r"(?:^|[;&|\n(]|\s)\s*(?:export\s+)?(?:\$(?:env:)?)?([A-Za-z_]\w*)\s*=\s*(\"[^\"]*\"|'[^']*'|[^\s;&|]+)")
REF = re.compile(r"\$\{(\w+)\}|\$env:(\w+)|\$(\w+)")


def expand(text, cmd, upto, depth=0):
    """Replace $VAR, ${VAR} and $env:VAR with the last value the command gave it before `upto`, else the
    environment's. An unknown variable stays as written."""
    def value(m):
        name = next(g for g in m.groups() if g)
        found = [a for a in ASSIGN.finditer(cmd[:upto]) if a.group(1) == name]
        if found:
            raw = found[-1].group(2)
            if raw.startswith("'"):
                return raw[1:-1]  # single quotes: literal
            return expand(raw.strip('"'), cmd, found[-1].start(), depth + 1) if depth < 5 else raw.strip('"')
        return os.environ.get(name, m.group(0))
    return REF.sub(value, text)


def workdir(cmd, cwd, upto):
    """The folder the PR command runs in: the session cwd, moved by each cd before it."""
    d = Path(cwd or ".")
    for m in CD.finditer(cmd[:upto]):
        target = Path(native(expand(m.group(1).strip("\"'"), cmd, m.start())))
        d = target if target.is_absolute() else d / target
    return d


# Heredoc and here-string bodies are data (a script, a file being written), not commands to inspect.
HEREDOC = re.compile(r"(<<-?\s*(['\"]?)([A-Za-z_]\w*)\2[^\n]*\n).*?^[ \t]*\3[ \t]*$", re.S | re.M)
HERESTRING = re.compile(r"@(['\"])\r?\n.*?\r?\n\1@", re.S)


def check(cmd, cwd):
    if os.environ.get("AIOS_PR_GUARD", "").lower() == "off":
        return None
    cmd = HERESTRING.sub("@''@", HEREDOC.sub(r"\1\3", cmd))
    gh = GH_PR.search(cmd)
    api = GH_API.search(cmd) and re.search(r"\s(-[fFX]|--method|--field|--raw-field|--input)\s", cmd)
    is_pr = gh or api or (BB_PR.search(cmd) and WRITES.search(cmd))
    if not is_pr:
        return None
    if re.search(r"--base\s+main\b", cmd) and re.search(r"--head\s+dev\b", cmd):
        return None  # promotion PR: lists the PRs it promotes
    if gh and gh.group(1) == "edit" and not re.search(r"--body(-file)?\b|-F\s+body=", cmd):
        return None  # reviewers, labels, base: no description change
    files = body_files(cmd)
    if not files:
        if not gh and not re.search(r"\b(description|body)\b", cmd) and "-X" in cmd and "PUT" in cmd.upper():
            return None  # Bitbucket PUT without a body change
        return (f"PR body not checkable: write the description to a file and send it with --body-file / "
                f"-F body=@file / --data @payload.json, after following {SKILL}.")
    pos = (gh or api or BB_PR.search(cmd)).start()  # body files are arguments of the PR command, not earlier text
    for f in files:
        # Each file is read from the folder its own command runs in: the cds before it, not before the first PR.
        pos = max(cmd.find(f, pos), pos)
        base = workdir(cmd, cwd, pos)
        pos += len(f)
        f = native(expand(f, cmd, pos))
        if REF.search(f):
            return (f"PR body path {f} uses a variable the guard cannot resolve: set it in the same command "
                    f"or write the literal path.")
        p = Path(f) if Path(f).is_absolute() else base / f
        if not p.is_file():
            return f"PR body file not found: {p}. Write it first, following {SKILL}."
        try:
            body = body_of(str(p))
        except (ValueError, OSError) as e:
            return f"PR body file {p} could not be read ({e})."
        if p.suffix.lower() == ".json" and not body and "PUT" in cmd.upper():
            continue  # update payload without a description: reviewers, target, title
        found = problems(body)
        if found:
            return (f"PR description does not meet {SKILL} (run scripts/check_pr_body.py on it):\n"
                    + "\n".join(f"- {x}" for x in found))
    return None


def main():
    try:
        event = json.loads(sys.stdin.read() or "{}")
        cmd = (event.get("tool_input") or {}).get("command") or ""
        reason = check(cmd, event.get("cwd"))
    except Exception:  # never break a session over the guard itself
        return 0
    return deny(reason) if reason else 0


if __name__ == "__main__":
    sys.exit(main())
