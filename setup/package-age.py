#!/usr/bin/env python3
"""Make this machine's package managers wait 7 days before they install a new release.

  python3 setup/package-age.py           # set what is missing (idempotent)
  python3 setup/package-age.py --check   # report only, never writes

Most hijacked releases are found and pulled within days. npm, pnpm, Bun and `uv pip` then pick the newest version
that is old enough. A value you already set, longer or shorter, is never changed, and a config file this script
cannot extend safely is left alone with a message.

uv gets the setting under [pip], not globally: a global `exclude-newer` is written into every project's uv.lock, so
`uv lock --check` fails in repos (and CI) that do not share it. It is skipped when uv uses a custom index, because an
index without upload dates (PyTorch's, many private ones) then resolves nothing. Homebrew has no such setting.
One command without the wait: npm --min-release-age=0, pnpm --config.minimumReleaseAge=0, bun --minimum-release-age=0,
uv pip --no-config. Exit 0 = set, 1 = something is missing.
"""

import os
import re
import shutil
import subprocess
import sys
from pathlib import Path

DAYS = 7
HOME = Path.home()
# First version that honours the setting; an older one ignores it silently, which must not read as protected.
MINIMUM = {"npm": (11, 10), "pnpm": (10, 16), "bun": (1, 3)}


def run(*cmd):
    """(exit code, output); (None, "") when the tool is not installed."""
    exe = shutil.which(cmd[0])
    if not exe:
        return None, ""
    # From HOME, so a project's own .npmrc or pnpm-workspace.yaml does not answer for the machine.
    p = subprocess.run([exe, *cmd[1:]], cwd=HOME, stdin=subprocess.DEVNULL, capture_output=True, text=True,
                       encoding="utf-8", errors="replace", timeout=60)
    return p.returncode, (p.stdout if p.returncode == 0 else p.stderr).strip()


def too_old(tool):
    rc, text = run(tool, "--version")
    found = re.search(r"(\d+)\.(\d+)", text)
    if rc is None or not found or tuple(map(int, found.groups())) >= MINIMUM[tool]:
        return ""
    return f"{found.group(0)} ignores it, needs {'.'.join(map(str, MINIMUM[tool]))} or newer"


def is_set(value):
    return value.strip() not in ("", "null", "undefined")


def add_line(path, line, section=None):
    """Add `line` (under [section]) to a config file, keeping every other byte. Returns why not, or ""."""
    old = path.read_bytes() if path.exists() else b""
    if old.startswith((b"\xef\xbb\xbf", b"\xff\xfe", b"\xfe\xff")):
        return "the file starts with a byte-order mark"
    try:
        text = old.decode("utf-8")
    except UnicodeDecodeError:
        return "the file is not UTF-8"
    nl = "\r\n" if "\r\n" in text else "\n"
    gap = "" if not text or text.endswith("\n") else nl
    header = section and re.search(rf"^[ \t]*\[{re.escape(section)}\][ \t]*(#[^\r\n]*)?(?=\r?$)", text, re.M)
    if header:
        text = f"{text[:header.end()]}{nl}{line}{text[header.end():]}"
    elif section and re.search(rf"^[ \t]*(\[[ \t]*)?[\"']?{re.escape(section)}[\"']?[ \t]*[.=\]]", text, re.M):
        return f"`{section}` is written in a form this script does not edit"  # inline table, dotted key, [ spaced ]
    elif section:
        text = f"{text}{gap}{nl if text else ''}[{section}]{nl}{line}{nl}"
    else:
        text = f"{text}{gap}{line}{nl}"
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(text.encode("utf-8"))
    return ""


def npm(check):
    # `npm config set` drops the comments of ~/.npmrc, so the line is appended instead.
    rc, value = run("npm", "config", "get", "min-release-age")
    if rc is None:
        return True, "not installed"
    if old := too_old("npm"):
        return False, old
    if rc == 0 and is_set(value):
        return True, value
    if check:
        return False, "not set"
    rc, where = run("npm", "config", "get", "userconfig")
    if rc or not is_set(where):
        return False, "could not find its user config"
    why = add_line(Path(where), f"min-release-age={DAYS}")
    return (False, why) if why else (True, f"set to {DAYS} in {where}")


def pnpm(check):
    # pnpm knows which file and format its version uses, and keeps the comments.
    rc, value = run("pnpm", "config", "get", "--location=global", "minimumReleaseAge")
    if rc is None:
        return True, "not installed"
    if old := too_old("pnpm"):
        return False, old
    if rc == 0 and is_set(value):
        return True, value
    if check:
        return False, "not set"
    minutes = str(DAYS * 24 * 60)
    rc, text = run("pnpm", "config", "set", "--location=global", "minimumReleaseAge", minutes)
    return (False, f"could not set it ({text[-200:]})") if rc else (True, f"set to {minutes}")


def toml(path, section, key, value, check):
    text = path.read_bytes().decode("utf-8", "replace") if path.exists() else ""
    found = re.search(rf"^[ \t]*(?:{re.escape(section)}[ \t]*\.[ \t]*)?{re.escape(key)}[ \t]*=[ \t]*([^\r\n]+)", text, re.M)
    if found:
        return True, found.group(1).strip()
    if check:
        return False, "not set"
    why = add_line(path, f"{key} = {value}", section)
    return (False, f"{why}; add {key} = {value} under [{section}] in {path} yourself") if why else (True, f"set to {value} in {path}")


def bun(check):
    if old := too_old("bun"):
        return False, old
    # Written without Bun too: it is harmless, and covers the day Bun is installed.
    return toml(Path(os.environ.get("XDG_CONFIG_HOME") or HOME) / ".bunfig.toml", "install", "minimumReleaseAge", DAYS * 86400, check)


def uv_pip(check):
    base = os.environ.get("APPDATA") or HOME / "AppData/Roaming" if os.name == "nt" else os.environ.get("XDG_CONFIG_HOME") or HOME / ".config"
    path = Path(base) / "uv" / "uv.toml"
    before = path.read_bytes() if path.exists() else None
    custom = re.search(rb"^[ \t]*(\[\[index\]\]|index\b|index-url|extra-index-url|find-links)", before or b"", re.M)
    if custom or any(os.environ.get(v) for v in ("UV_INDEX", "UV_DEFAULT_INDEX", "UV_INDEX_URL", "UV_EXTRA_INDEX_URL")):
        return True, "skipped, uv uses a custom index that may publish no upload dates"
    ok, text = toml(path, "pip", "exclude-newer", f'"{DAYS} days"', check)
    if ok and not check and (path.read_bytes() if path.exists() else None) != before:
        rc, why = run("uv", "cache", "dir")  # only loads the config; an older uv rejects the whole file
        if rc:
            path.unlink() if before is None else path.write_bytes(before)
            return False, f"this uv does not accept it, file left as it was ({why.splitlines()[-1] if why else rc})"
    return ok, text


def main():
    check = "--check" in sys.argv
    results = []
    for name, job in (("npm (days)", npm), ("pnpm (minutes)", pnpm), ("bun (seconds)", bun), ("uv pip", uv_pip)):
        try:
            ok, text = job(check)
        except (OSError, subprocess.SubprocessError) as e:  # one tool failing must not stop the others
            ok, text = False, f"{type(e).__name__}: {e}"
        results.append(ok)
        print(f"{'package age gate: ' if len(results) == 1 else ''}{name}: {text}", end="; " if len(results) < 4 else "\n")
    return 0 if all(results) else 1


if __name__ == "__main__":
    sys.exit(main())
