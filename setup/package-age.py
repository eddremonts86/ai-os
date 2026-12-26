#!/usr/bin/env python3
"""Make this machine's package managers wait 7 days before they install a new release.

  python3 setup/package-age.py           # set what is missing (idempotent)
  python3 setup/package-age.py --check   # report only, never writes

Most hijacked releases are found and pulled within days. npm, pnpm, Bun and `uv pip` then pick the newest version
that is old enough. A value you already set, longer or shorter, is never changed.

uv gets the setting under [pip], not globally: a global `exclude-newer` is written into every project's uv.lock, so
`uv lock --check` fails in repos (and CI) that do not share it. Homebrew has no such setting.
One package right now: npm --min-release-age=0, pnpm --config.minimumReleaseAge=0, bun --minimum-release-age=0,
uv pip --exclude-newer <today>. Exit 0 = set, 1 = something is missing.
"""

import os
import re
import shutil
import subprocess
import sys
from pathlib import Path

DAYS = 7
HOME = Path.home()


def run(*cmd):
    exe = shutil.which(cmd[0])
    if not exe:
        return None, ""
    # From HOME, so a project's own .npmrc or pnpm-workspace.yaml does not answer for the machine.
    p = subprocess.run([exe, *cmd[1:]], cwd=HOME, stdin=subprocess.DEVNULL, capture_output=True, text=True,
                       encoding="utf-8", errors="replace", timeout=60)
    lines = (p.stdout if p.returncode == 0 else p.stderr).strip().splitlines()
    return p.returncode, lines[-1].strip() if lines else ""


def cli(name, get, put, check):
    """npm and pnpm own their config file (path and format differ per OS and version): ask them."""
    rc, value = run(*get)
    if rc is None:
        return True, f"{name}: not installed"
    if rc == 0 and value not in ("", "null", "undefined"):
        return True, f"{name}: {value}"
    if check:
        return False, f"{name}: not set"
    rc, text = run(*put)
    return rc == 0, f"{name}: set to {put[-1].split('=')[-1]}" if rc == 0 else f"{name}: could not set it ({text})"


def with_key(text, section, line):
    """`line` added under [section]: after its header when it is there, else in a new section at the end."""
    header = re.search(rf"^[ \t]*\[{re.escape(section)}\][ \t]*(#.*)?$", text, re.M)
    if header:
        return f"{text[:header.end()]}\n{line}{text[header.end():]}"
    return f"{text.rstrip()}\n\n[{section}]\n{line}\n".lstrip()


def toml(name, path, section, key, value, probe, check):
    text = path.read_text(encoding="utf-8") if path.exists() else ""
    found = re.search(rf"^[ \t]*{re.escape(key)}[ \t]*=[ \t]*(.+)$", text, re.M)
    if found:
        return True, f"{name}: {found.group(1).strip()}"
    if check:
        return False, f"{name}: not set"
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(with_key(text, section, f"{key} = {value}"), encoding="utf-8")
    rc, why = run(*probe) if probe else (0, "")
    if rc:  # an older version rejects the whole file: put back what was there
        path.write_text(text, encoding="utf-8") if text else path.unlink()
        return False, f"{name}: this version does not accept {key}, left as it was ({why})"
    return True, f"{name}: set to {value} in {path}"


def main():
    check = "--check" in sys.argv
    xdg = Path(os.environ.get("XDG_CONFIG_HOME") or HOME / ".config")
    uv = Path(os.environ.get("APPDATA") or HOME / "AppData/Roaming") if os.name == "nt" else xdg
    bun = Path(os.environ["XDG_CONFIG_HOME"]) if os.environ.get("XDG_CONFIG_HOME") else HOME
    results = [
        cli("npm (days)", ["npm", "config", "get", "min-release-age"],
            ["npm", "config", "set", "--location=user", f"min-release-age={DAYS}"], check),
        cli("pnpm (minutes)", ["pnpm", "config", "get", "--location=global", "minimumReleaseAge"],
            ["pnpm", "config", "set", "--location=global", "minimumReleaseAge", str(DAYS * 24 * 60)], check),
        toml("bun (seconds)", bun / ".bunfig.toml", "install", "minimumReleaseAge", DAYS * 86400, None, check),
        toml("uv pip", uv / "uv" / "uv.toml", "pip", "exclude-newer", f'"{DAYS} days"', ["uv", "python", "find"], check),
    ]
    print(f"package age gate ({DAYS} days): " + "; ".join(text for _, text in results))
    return 0 if all(ok for ok, _ in results) else 1


if __name__ == "__main__":
    sys.exit(main())
