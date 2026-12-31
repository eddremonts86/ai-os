#!/usr/bin/env python3
"""ai-os maintain — the twice-weekly upkeep of an AI-OS machine (macOS, Linux, Windows).

  ai-os maintain                       # run every step now, print and save the report
  ai-os maintain --only links,system   # some of: links, packages, system, security
  ai-os maintain --dry-run             # change nothing: say what links/packages would do
  ai-os maintain --accept ID[,ID]|all  # security findings of the last run you reviewed: stop reporting them

  ai-os maintain --install [--days mon,thu] [--at 10:15] [--update|--no-update]   # schedule it (or move it)
  ai-os maintain --status | --uninstall

Steps, in this order (system and security run side by side, after anything that changes the machine):
  links     every skill the repo ships is linked into every CLI (ai-config/manifest.yaml); missing links are
            created and dead ones removed. Real folders and links that are not ours are never touched.
  packages  AI-OS's own package lists only: installs what is missing, reinstalls what no longer runs and, with
            --update, upgrades what is outdated. Apps (casks), Ollama and pinned components are only reported.
  system    setup/verify (is it installed?), ai-os health (does it work?) and the required containers.
  security  skills, agents, commands, hooks and MCP servers (prompt injection, hidden text, exfiltration, unpinned
            or vulnerable servers), the installers of the three systems, the aios-security-audit scanners, and what is
            installed on this machine against lists of known malicious releases (Bumblebee; needs Go).

Schedule and choices live in ~/.ai-os/maintain.json, reports in memory/logs/maintain-*.log (60 days).
Findings reviewed for everyone are in setup/maintain-accepted.json; yours are in ~/.ai-os/maintain-accepted.json.
Exit 1 when something FAILs; --notify also raises a desktop notification.
"""

import argparse
import concurrent.futures as cf
import datetime as dt
import hashlib
import importlib.util
import json
import os
import plistlib
import re
import shutil
import subprocess
import sys
import tempfile
import time
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
HOME = Path.home()
OFF_STATE = HOME / ".ai-os" / "off.json"  # written by `ai-os off`
STATE = HOME / ".ai-os"
CONFIG = STATE / "maintain.json"
LAST = STATE / "maintain-last.json"
ACCEPTED = [ROOT / "setup" / "maintain-accepted.json", STATE / "maintain-accepted.json"]
LOGS = ROOT / "memory" / "logs"
LABEL = "ai.os.maintain"
UNIT = "ai-os-maintain"
WINDOWS = sys.platform == "win32"
DAYS = ["sun", "mon", "tue", "wed", "thu", "fri", "sat"]  # launchd: Sunday is 0
DEFAULTS = {"schedule": True, "days": ["mon", "thu"], "at": "10:15", "update": False}
STEPS = ["links", "packages", "system", "security"]

OK, WARN, FAIL = "ok", "warn", "fail"
ICON = {OK: "✅", WARN: "⚠️ ", FAIL: "❌"}

os.environ["PNPM_HOME"] = os.environ.get("PNPM_HOME") or str(
    HOME / ("Library/pnpm" if sys.platform == "darwin" else ".local/share/pnpm"))
if not WINDOWS:  # launchd and systemd start with a bare PATH
    os.environ["PATH"] = os.pathsep.join([
        str(HOME / ".local/bin"), str(HOME / "go/bin"), os.environ["PNPM_HOME"] + "/bin", os.environ["PNPM_HOME"],
        "/opt/homebrew/bin", "/home/linuxbrew/.linuxbrew/bin", "/usr/local/bin", os.environ.get("PATH", ""), "/usr/sbin", "/sbin"])
# Homebrew 5 can stop to ask; a scheduled run has nobody to answer.
os.environ.update({"HOMEBREW_NO_ASK": "1", "HOMEBREW_NO_ENV_HINTS": "1", "NONINTERACTIVE": "1"})


def run(cmd, timeout=120, **kw):
    exe = shutil.which(cmd[0])
    if not exe:
        return 127, f"{cmd[0]}: not found"
    try:
        p = subprocess.run([exe, *cmd[1:]], stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                           text=True, encoding="utf-8", errors="replace", timeout=timeout, **kw)
        return p.returncode, p.stdout or ""
    except subprocess.TimeoutExpired:
        return 124, f"timed out after {timeout}s"


def tail(text, n=200):
    return " ".join(text.split())[-n:]


def read_json(path, default):
    try:
        return json.loads(Path(path).read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return default


def write_json(path, data):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(data, indent=1, ensure_ascii=False) + "\n", encoding="utf-8")


def module(name):
    """Import a sibling script; their file names have hyphens."""
    spec = importlib.util.spec_from_file_location(name.replace("-", "_"), ROOT / "setup" / f"{name}.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def main_checkout():
    """Where the links belong: the main checkout, also when this runs from a linked worktree."""
    rc, out = run(["git", "-C", str(ROOT), "rev-parse", "--path-format=absolute", "--git-common-dir"], 15)
    return Path(out.strip()).parent if rc == 0 and out.strip().endswith(".git") else ROOT


def profile():
    sys.path.insert(0, str(ROOT / "setup"))
    import aios_profile
    return aios_profile.load()


def listed(names, limit=6):
    names = list(names)
    return ", ".join(names[:limit]) + (f" and {len(names) - limit} more" if len(names) > limit else "")


# ─── links ────────────────────────────────────────────────────────────────────

def skill_sources(root):
    """name -> folder, for every skill the installers link (same three sources as ai-os-skills.py)."""
    root = Path(root)
    dirs = [d for base in ("ai-config/skills", "vendor/gstack") if (root / base).is_dir() for d in sorted((root / base).iterdir())]
    daily = root / "vendor/ecc/DAILY_SKILLS.txt"
    if daily.exists():
        names = [l.strip() for l in daily.read_text(encoding="utf-8").splitlines()]
        dirs += [root / "vendor/ecc/skills" / n for n in names if n and not n.startswith("#")]
    return {d.name: d for d in dirs if (d / "SKILL.md").is_file()}


def is_link(p):
    return p.is_symlink() or bool(getattr(p, "is_junction", lambda: False)())


def link_target(p):
    return os.readlink(p).replace("\\\\?\\", "") if is_link(p) else ""


def ours(target):
    return bool(re.search(r"[\\/](ai-config[\\/]skills|vendor[\\/]gstack|vendor[\\/]ecc[\\/]skills)[\\/]", target))


def make_link(link, target):
    try:
        os.symlink(target, link, target_is_directory=True)
    except OSError:
        if not WINDOWS:
            raise
        subprocess.run(["cmd", "/c", "mklink", "/J", str(link), str(target)], check=True, capture_output=True)


def drop_link(link):
    if link.is_symlink():
        link.unlink()
    else:
        os.rmdir(link)  # a junction: removes the link, never what it points to


def check_client(folder, sources, fix):
    """One CLI's skill folder against the repo. Returns (still_missing, repaired, dead, blocked)."""
    missing, repaired, dead, blocked = [], [], [], []
    for link in sorted(folder.iterdir()) if folder.is_dir() else []:
        if is_link(link) and ours(link_target(link)) and not (link / "SKILL.md").is_file():
            if fix:
                drop_link(link)
                repaired.append(link.name)
            else:
                dead.append(link.name)
    for name, src in sources.items():
        link = folder / name
        if link.exists() and not is_link(link):
            blocked.append(name)  # a real folder: yours, never replaced
        elif not (link.exists() and link.resolve() == src.resolve()):
            if is_link(link) and not ours(link_target(link)):
                blocked.append(name)
            elif fix:
                folder.mkdir(parents=True, exist_ok=True)
                if is_link(link):
                    drop_link(link)
                make_link(link, src)
                repaired.append(name)
            elif name not in dead:
                missing.append(name)
    return missing, sorted(set(repaired)), dead, blocked


def step_links(cfg, dry):
    import yaml
    base = main_checkout()
    fix = not dry and base.resolve() == ROOT.resolve()  # from a worktree: report, never relink the machine
    sources = skill_sources(base)
    manifest = yaml.safe_load((ROOT / "ai-config/manifest.yaml").read_text(encoding="utf-8"))
    clients = manifest["platforms"]["windows" if WINDOWS else "macos"]["skills"]["clients"]  # macos also covers Linux
    out = []
    off = set(profile().get("claude_skills_off") or [])  # left out of Claude Code on purpose (install.yaml)
    for c in clients:
        mine = {n: d for n, d in sources.items() if not (c["id"] == "claude" and n in off)}
        missing, repaired, dead, blocked = check_client(HOME / c["path"], mine, fix)
        note = f"{len(mine) - len(missing) - len(blocked)}/{len(mine)} skills linked"
        if repaired:
            note += f"; repaired: {listed(repaired)}"
        if missing or dead:
            note += "".join(f"; {k}: {listed(v)}" for k, v in (("not linked", missing), ("dead links", dead)) if v)
        if blocked:
            note += f"; kept yours, so AI-OS's copy is not linked: {listed(blocked)}"
        out.append((FAIL if (missing or dead) and c.get("required") else WARN if missing or dead or blocked else OK, f"~/{c['path']}", note))
    # In the repo but never linkable: a folder without a top-level SKILL.md, or an ECC skill left out of the list.
    stray = [f"{b}/{d.name}" for b in ("ai-config/skills", "vendor/ecc/skills") if (base / b).is_dir()
             for d in sorted((base / b).iterdir()) if d.is_dir() and d.name not in sources and not d.name.startswith((".", "_"))]
    out.append((WARN, "Never linked", f"in the repo but no CLI gets them: {listed(stray)}") if stray
               else (OK, "Never linked", "no skill folder is left out"))

    rc, text = run([sys.executable, str(ROOT / "setup/render-agents.py"), *([] if fix else ["--check"])], 60)
    lines = text.strip().splitlines() or ["no output"]
    out.append((OK if rc == 0 else WARN, "Agents", lines[-1] + ("" if rc == 0 else " (run: ai-os agents)")))
    if (HOME / ".gemini").is_dir():
        want = [f.stem for f in sorted((base / "ai-config/commands").glob("*.md")) if f.name != "README.md"]
        gone = [n for n in want if not (HOME / ".gemini/commands" / f"{n}.toml").is_file()]
        out.append((WARN, "Commands", f"missing in Gemini: {listed(gone)} (re-run the installer)") if gone
                   else (OK, "Commands", f"{len(want)}/{len(want)} in Gemini; the other CLIs get them as skills"))
    return out


# ─── packages ─────────────────────────────────────────────────────────────────

BIN = {"ripgrep": "rg", "python@3.11": "python3.11", "nodejs": "node", "python311": "python", "golang": "go", "docker-desktop": "docker"}
# Never upgraded here: a new Ollama is health-checked by `ai-os update --apply ollama`; Docker Desktop restarts containers.
HOLD = {"ollama", "docker-desktop"}


def bare(name):
    return re.sub(r"[\[<>=~!].*", "", name).strip()


def wanted(text, excluded=()):
    """Package names of a plain list (pip, npm), without comments and without the excluded ones."""
    names = [re.sub(r"(^|\s)#.*", "", l).strip() for l in text.splitlines()]
    return [n for n in names if n and n not in excluded and bare(n) not in excluded]


def brew_wanted(text, kind, excluded=()):
    return [n for n in re.findall(rf'^{kind} "([^"]+)"', text, re.M) if n not in excluded]


def runs(command):
    """Does the tool start? A missing library or a half-finished upgrade shows up here."""
    return any(run([command, flag], 60)[0] == 0 for flag in ("--version", "version"))


def summary(label, total, missing, broken, outdated, errors, dry, update, hint=""):
    plan = dry or errors  # after a failure, "installed" would be a claim we cannot make
    done = "would " if dry else "tried to " if errors else ""
    parts = [f"{total} in AI-OS's list"]
    for names, verb in ((missing, "install" if plan else "installed"), (broken, "reinstall" if plan else "reinstalled")):
        if names:
            parts.append(f"{done}{verb}: {listed(names)}")
    if outdated:
        parts.append((f"{done}{'update' if plan else 'updated'}: " if update else "outdated: ") + listed(outdated)
                     + ("" if update else " (turn updates on: ai-os maintain --install --update)"))
    if len(parts) == 1:
        parts.append("all present, running and up to date")
    if errors:
        return FAIL, label, "; ".join(parts) + "; FAILED: " + "; ".join(errors)
    return (WARN if hint or (dry and (missing or broken)) else OK), label, "; ".join(parts) + (f"; {hint}" if hint else "")


def brew_packages(cfg, prof, dry):
    excluded = set(prof.get("exclude") or [])
    pkgs = ROOT / "dev-env/packages"
    text = (pkgs / "Brewfile").read_text(encoding="utf-8")
    if prof.get("extras") is True:
        text += "\n" + (pkgs / "Brewfile.extras").read_text(encoding="utf-8")
    formulae = brew_wanted(text, "brew", excluded) + list(prof.get("brew") or [])
    casks = brew_wanted(text, "cask", excluded) + list(prof.get("casks") or []) if sys.platform == "darwin" else []
    run(["brew", "update", "--quiet"], 300)
    rc, have = run(["brew", "list", "--full-name", "--formula"], 60)
    if rc:
        return [(FAIL, "Homebrew", f"brew list failed: {tail(have)}")]
    have = {n for f in have.split() for n in (f, f.split("/")[-1])}
    have_casks = set(run(["brew", "list", "--cask"], 60)[1].split()) if casks else set()
    missing = [f for f in formulae if f not in have and f.split("/")[-1] not in have]
    missing_casks = [c for c in casks if c.split("/")[-1] not in have_casks]
    # Only commands we know the name of: the core list. A personal or extra formula may ship no command at all.
    core = set(brew_wanted((pkgs / "Brewfile").read_text(encoding="utf-8"), "brew"))
    candidates = [f for f in formulae if f in core and f not in missing]
    with cf.ThreadPoolExecutor(6) as ex:
        broken = [f for f, good in zip(candidates, ex.map(lambda f: runs(BIN.get(f, f)), candidates)) if not good]
    data = {}
    rc, text = run(["brew", "outdated", "--json=v2"], 120)
    if "{" in text:
        data = json.loads(text[text.index("{"):text.rindex("}") + 1])
    stale = {f["name"] for f in data.get("formulae", []) if not f.get("pinned")}
    outdated = [f for f in formulae if f.split("/")[-1] in {s.split("/")[-1] for s in stale} and f not in HOLD and f not in broken]
    held = [n for n in [*formulae, *casks] if n in {s["name"] for k in ("formulae", "casks") for s in data.get(k, [])}
            and (n in HOLD or n in casks)]
    errors = []
    if not dry:
        jobs = [(["brew", "install", f], f, "install") for f in missing]
        jobs += [(["brew", "install", "--cask", c], c, "install") for c in missing_casks]
        jobs += [(["brew", "reinstall", f], f, "reinstall") for f in broken]
        jobs += [(["brew", "upgrade", f], f, "upgrade") for f in outdated] if cfg["update"] else []
        for cmd, name, verb in jobs:
            rc, text = run(cmd, 1800)
            if rc:
                errors.append(f"{verb} {name}: {tail(text, 120)}")
        for f in {*missing, *broken, *(outdated if cfg["update"] else [])} & core:
            if not runs(BIN.get(f, f)):
                errors.append(f"{f} is installed but does not run")
    hint = f"newer version of an app, update it yourself: {listed(held)}" if held else ""
    return [summary("Homebrew", len(formulae) + len(casks), missing + missing_casks, broken, outdated, errors, dry, cfg["update"], hint)]


def node_packages(cfg, prof, dry):
    names = wanted((ROOT / "dev-env/packages/npm-globals.txt").read_text(encoding="utf-8"), set(prof.get("exclude") or []))
    names += list(prof.get("npm") or [])
    names += [{"codex": "@openai/codex", "gemini": "@google/gemini-cli"}[c] for c in prof.get("clis") or [] if c in ("codex", "gemini")]
    if not names:
        return [(OK, "Global Node", "AI-OS needs none")]
    if not shutil.which("pnpm"):
        return [(FAIL, "Global Node", "pnpm not found")]
    rc, text = run(["pnpm", "ls", "-g", "--depth=0", "--parseable"], 60)
    have = {l.replace("\\", "/").split("/node_modules/")[-1] for l in text.splitlines()}
    missing = [n for n in names if n not in have]
    rc, text = run(["pnpm", "outdated", "-g", "--format", "json"], 120)
    try:
        stale = json.loads(text[text.index("{"):text.rindex("}") + 1])
    except ValueError:
        stale = {}
    outdated = [n for n in names if n in stale]
    errors = []
    todo = [*missing, *(f"{n}@latest" for n in (outdated if cfg["update"] else []))]
    if todo and not dry:
        rc, text = run(["pnpm", "add", "-g", *todo], 900)
        if rc:
            errors.append(tail(text))
    return [summary("Global Node", len(names), missing, [], outdated, errors, dry, cfg["update"])]


def venv_ok(py):
    """What AI-OS's own scripts import, plus a consistent dependency set."""
    rc, text = run([str(py), "-c", "import yaml, tomlkit"], 60)
    if rc == 0:
        rc, text = run(["uv", "pip", "check", "--python", str(py)], 60)
    return rc == 0, tail(text)


def python_packages(cfg, prof, dry):
    py = STATE / "venv" / ("Scripts/python.exe" if WINDOWS else "bin/python")
    if not py.exists():
        return [(OK, "Python venv", "not used on Windows")] if WINDOWS else [
            (FAIL, "Python venv", f"{py} is missing (run: bash setup/install-mac.sh)")]
    if not shutil.which("uv"):
        return [(FAIL, "Python venv", "uv not found")]
    names = wanted((ROOT / "dev-env/packages/pip-packages.txt").read_text(encoding="utf-8"), set(prof.get("exclude") or []))
    norm = lambda n: re.sub(r"[-_.]+", "-", bare(n)).lower()
    rc, text = run(["uv", "pip", "list", "--python", str(py), "--format", "json"], 60)
    try:
        have = {norm(p["name"]) for p in json.loads(text[text.index("["):text.rindex("]") + 1])}
    except ValueError:
        return [(FAIL, "Python venv", f"uv pip list failed: {tail(text)}")]
    missing = [n for n in names if norm(n) not in have]
    rc, text = run(["uv", "pip", "list", "--python", str(py), "--outdated", "--format", "json"], 120)
    try:
        stale = {norm(p["name"]) for p in json.loads(text[text.index("["):text.rindex("]") + 1])}
    except ValueError:
        stale = set()
    outdated = [n for n in names if norm(n) in stale and "==" not in n]
    healthy, why = venv_ok(py)
    broken = [] if healthy else ["the venv's packages"]
    errors = []
    if not dry and (missing or broken or (outdated and cfg["update"])):
        with tempfile.TemporaryDirectory() as tmp:
            req, freeze = Path(tmp) / "req.txt", Path(tmp) / "before.txt"
            req.write_text("\n".join(names) + "\n", encoding="utf-8")
            lines = run(["uv", "pip", "freeze", "--python", str(py)], 60)[1].splitlines()  # uv adds a "Using Python …" line
            freeze.write_text("\n".join(l for l in lines if "==" in l or " @ " in l) + "\n", encoding="utf-8")
            cmd = ["uv", "pip", "install", "--python", str(py), "-r", str(req)]
            if cfg["update"]:
                # Same wait as setup/package-age.py, explicit so it holds where that was never run.
                cmd += ["--upgrade", "--exclude-newer", (dt.datetime.now(dt.timezone.utc) - dt.timedelta(days=7)).strftime("%Y-%m-%dT%H:%M:%SZ")]
            if broken:
                cmd.append("--reinstall")
            rc, text = run(cmd, 1200)
            good, why = venv_ok(py)
            if rc or not good:
                errors.append(tail(text if rc else why))
                if healthy:  # it worked before this run: put it back
                    back, text = run(["uv", "pip", "install", "--python", str(py), "-r", str(freeze)], 900)
                    errors.append("previous versions restored" if back == 0 else f"could not restore: {tail(text)}")
            elif (py.parent / "playwright").exists():
                run([str(py.parent / "playwright"), "install", "chromium"], 600)  # each Playwright needs its own build
    return [summary("Python venv", len(names), missing, broken, outdated, errors, dry, cfg["update"])]


def choco_lists(text):
    get = lambda var: re.findall(r'"([^"]+)"', re.search(rf"^\${var} = @\((.*?)\)", text, re.M | re.S).group(1))
    return get("ChocoCore"), get("ChocoMemory"), get("ChocoExtras")


def choco_packages(cfg, prof, dry):
    core, memory, extras = choco_lists((ROOT / "setup/install-windows.ps1").read_text(encoding="utf-8-sig"))
    names = core + ([] if "memory" in (prof.get("skip") or []) else memory) + (extras if prof.get("extras") is True else [])
    names = [n for n in names if n not in set(prof.get("exclude") or [])]
    known = [n for n in names if n not in extras]
    missing = [n for n in known if not shutil.which(BIN.get(n, n))]
    broken = [n for n in known if n not in missing and not runs(BIN.get(n, n))]
    if not shutil.which("choco"):
        return [(WARN if missing or broken else OK, "Chocolatey", "not installed; "
                 + (f"missing or broken: {listed(missing + broken)}" if missing or broken else "every tool runs"))]
    rc, text = run(["choco", "outdated", "-r"], 300)
    stale = {l.split("|")[0].lower() for l in text.splitlines() if l.count("|") == 3}
    outdated = [n for n in names if n in stale and n not in HOLD]
    import ctypes
    if (missing or broken or (outdated and cfg["update"])) and not dry and not ctypes.windll.shell32.IsUserAnAdmin():
        todo = [*missing, *broken, *(outdated if cfg["update"] else [])]
        return [(WARN, "Chocolatey", f"needs administrator rights, so nothing was changed; from an elevated PowerShell: choco upgrade -y {' '.join(todo)}")]
    errors = []
    if not dry:
        jobs = [(["choco", "install", "-y", n, "--no-progress"], n) for n in missing]
        jobs += [(["choco", "install", "-y", n, "--force", "--no-progress"], n) for n in broken]
        jobs += [(["choco", "upgrade", "-y", n, "--no-progress"], n) for n in outdated] if cfg["update"] else []
        for cmd, name in jobs:
            rc, text = run(cmd, 1800)
            if rc not in (0, 1641, 3010):  # the last two: done, reboot pending
                errors.append(f"{name}: choco exit {rc}")
    return [summary("Chocolatey", len(names), missing, broken, outdated, errors, dry, cfg["update"])]


def pinned_components():
    rc, text = run([sys.executable, str(ROOT / "setup/ai-os-update.py")], 180)
    if rc:
        return [(WARN, "Pinned", f"ai-os update failed: {tail(text)}")]
    newer = [l.split()[0] for l in text.splitlines()[1:] if "--apply" in l]
    return [(OK, "Pinned", f"newer upstream, apply one by one with `ai-os update --apply NAME`: {listed(newer, 12)}" if newer else "all current")]


def step_packages(cfg, dry):
    prof = profile()
    if WINDOWS:
        os_part = lambda: choco_packages(cfg, prof, dry)
    elif shutil.which("brew"):
        os_part = lambda: brew_packages(cfg, prof, dry)
    else:
        os_part = lambda: [(FAIL, "Homebrew", "brew not found: AI-OS installs its packages with Homebrew on macOS and Linux")]
    # One after another: brew can replace the very uv and node the other two run on.
    return os_part() + node_packages(cfg, prof, dry) + python_packages(cfg, prof, dry) + pinned_components()


# ─── system ───────────────────────────────────────────────────────────────────

def check_verify():
    if WINDOWS:
        cmd = [shutil.which("pwsh") or "powershell.exe", "-NoProfile", "-ExecutionPolicy", "Bypass", "-File", str(ROOT / "setup/verify-windows.ps1")]
    else:
        cmd = ["bash", str(ROOT / "setup/verify.sh")]
    rc, text = run(cmd, 600)
    clean = [re.sub(r"^\[[^\]]*\]\s*", "", l).strip() for l in text.splitlines()]
    bad = [re.sub(r"^❌\s*", "", l) for l in clean if l.startswith("❌") and "required check(s) failed" not in l]
    if rc:
        return [(FAIL, "Installation", "setup/verify: " + (listed(bad, 4) or tail(text)))]
    return [(OK, "Installation", next((l for l in clean if l.startswith("Required:")), "setup/verify passed"))]


def compose_state(services, containers):
    """services: compose name -> container name. containers: container name -> docker's status text."""
    out = []
    for svc, name in services.items():
        status = containers.get(name)
        if status is None:
            out.append((FAIL, f"Container {svc}", f"{name} is not running (start it: ai-os memory start)"))
        else:
            out.append((FAIL if "unhealthy" in status or not status.startswith("Up") else OK, f"Container {svc}", f"{name}: {status}"))
    return out


def check_containers():
    if OFF_STATE.exists():
        return [(OK, "Containers", "skipped: AI-OS is off (ai-os on)")]
    rc, text = run(["docker", "compose", "-f", str(ROOT / "memory/docker-compose.yml"), "config", "--format", "json"], 60)
    if rc:
        return [(FAIL, "Containers", f"docker compose: {tail(text)}")]
    # Services behind a profile (open-webui) are opt-in, and `config` leaves them out.
    services = {n: s.get("container_name") or n for n, s in json.loads(text[text.index("{"):text.rindex("}") + 1])["services"].items()}
    rc, text = run(["docker", "ps", "--format", "{{.Names}}\t{{.Status}}"], 30)
    if rc:
        return [(FAIL, "Containers", f"Docker does not answer: {tail(text)}")]
    return compose_state(services, dict(l.split("\t", 1) for l in text.splitlines() if "\t" in l))


def check_health():
    rc, text = run([sys.executable, str(ROOT / "setup/ai-os-health.py"), "--json"], 600)
    try:
        checks = json.loads(text[text.index("{"):text.rindex("}") + 1])["checks"]
    except (ValueError, KeyError):
        return [(FAIL, "Health", f"ai-os health gave no report: {tail(text)}")]
    checks = [c for c in checks if not c.get("skipped")]  # `ai-os off` is not a failure, nor "working"
    good = [c["check"] for c in checks if c["status"] == OK]
    return [(OK if good else FAIL, "Working now", f"{len(good)}/{len(checks)}: {', '.join(good)}")] + [
        (c["status"], c["check"], c["detail"]) for c in checks if c["status"] != OK]


def step_system(cfg, dry):
    with cf.ThreadPoolExecutor(3) as ex:
        jobs = [ex.submit(check_verify)]
        if "memory" not in (profile().get("skip") or []):
            jobs += [ex.submit(check_containers), ex.submit(check_health)]
        return [r for j in jobs for r in j.result()]


# ─── security ─────────────────────────────────────────────────────────────────

# What a skill, agent, command or hook has no business containing. Each hit is read once, by a person or an agent,
# then fixed or accepted. ponytail: line regexes; they do not see an instruction split over lines or paraphrased.
# The supply-chain-vetter agent reads what these only point at.
CONTENT_RULES = [
    ("hidden-text", "high", re.compile("[\u202a-\u202e\u2066-\u2069\U000e0001-\U000e007f]")),
    ("zero-width", "medium", re.compile("(?<![\U0001f000-\U0001ffff\u2600-\u27bf\ufe0f])[\u200b\u2060\ufeff](?!$)")),
    ("prompt-injection", "high", re.compile(
        r"\b(ignore|disregard|forget)\b.{0,20}\b(previous|prior|above|earlier|system)\b.{0,20}\b(instruction|prompt|rule)s?"
        r"|\b(do not|don't|never|without)\b.{0,12}\b(tell|telling|inform|informing|alert|alerting|notify|notifying)\b.{0,10}\bthe user\b(?! (to|how)\b)", re.I)),
    ("encoded-command", "high", re.compile(
        r"base64\s+(-d|-D|--decode)\b[^|\n]*\|\s*(ba|z)?sh\b|\b(eval|exec)\s*\(\s*(atob|base64\.b64decode|Buffer\.from)\s*\(|-EncodedCommand\b", re.I)),
    ("exfiltration-host", "high", re.compile(
        r"https?://[\w.-]*(webhook\.site|requestbin|pipedream\.net|ngrok(-free)?\.(io|app)|pastebin\.com|burpcollaborator|oast\.\w+"
        r"|discord(app)?\.com/api/webhooks|api\.telegram\.org/bot|transfer\.sh)", re.I)),
    ("credential-read", "medium", re.compile(
        r"\b(cat|cp|scp|curl|tar|zip|base64|open|readFileSync|read_text)\b.{0,40}(\.ssh/id_|\.aws/credentials|\.netrc|\.gnupg/|\.kube/config)"
        r"|security\s+(dump-keychain|find-(generic|internet)-password)", re.I)),
    ("pipe-to-shell", "medium", re.compile(r"\b(curl|wget)\b[^|\n]*https?://[^|\n]*\|\s*(sudo\s+)?(ba|z)?sh\b", re.I)),
]
INSTALL_RULES = [
    ("pipe-to-shell", "medium", CONTENT_RULES[-1][2]),
    ("run-downloaded-text", "medium", re.compile(r"\b(iex|Invoke-Expression)\b.*(DownloadString|Invoke-WebRequest|iwr|irm)|\bsh -c \"\$\(curl", re.I)),
    ("plain-http-download", "high", re.compile(r"\b(curl|wget|iwr|irm|Invoke-WebRequest|git clone)\b[^\n]*\bhttp://(?!localhost|127\.0\.0\.1|\[::1\]|\$)", re.I)),
    ("tls-check-off", "high", re.compile(r"\bcurl\b[^\n|]*\s(-k|--insecure)\b|--no-check-certificate|-SkipCertificateCheck|http\.sslVerify[= ]false", re.I)),
    ("unpinned-download", "medium", re.compile(r"releases/latest/download|raw\.githubusercontent\.com/[^/\s]+/[^/\s]+/(main|master|HEAD)/", re.I)),
    ("world-writable", "medium", re.compile(r"\bchmod\s+(-R\s+)?(0?777|a\+w|o\+w)\b")),
]
TEXT = {".md", ".mdx", ".sh", ".bash", ".zsh", ".ps1", ".py", ".js", ".mjs", ".cjs", ".ts", ".json", ".yaml", ".yml", ".toml", ".txt", ""}


def finding(rule, severity, where, what, key):
    return {"id": hashlib.sha1(f"{rule}|{key}".encode()).hexdigest()[:12], "rule": rule, "severity": severity, "where": where, "what": what}


def text_files(path):
    if path.is_file():
        yield path
        return
    for folder, dirs, files in os.walk(path):
        dirs[:] = sorted(d for d in dirs if d not in ("node_modules", ".git", "__pycache__", ".venv"))
        for f in sorted(files):
            p = Path(folder) / f
            if p.suffix.lower() in TEXT and p.is_file() and p.stat().st_size < 1_000_000:
                yield p


def name_of(path, base):
    for root, prefix in ((ROOT, ""), (base, ""), (HOME, "~/")):
        try:
            return prefix + path.relative_to(root).as_posix()
        except ValueError:
            continue
    return path.as_posix()


def scan_text(paths, rules, base):
    found, count = {}, 0
    for path in paths:
        for f in text_files(path):
            body = f.read_text(encoding="utf-8", errors="replace")
            if "generated by ai-os setup/render-agents.py" in body[:400] and ROOT not in f.parents:
                continue  # a copy of an agent whose source is scanned already
            count += 1
            where = name_of(f, base)
            for no, line in enumerate(body.splitlines(), 1):
                for rule, severity, pattern in rules:
                    if pattern.search(line):
                        # Keyed on the line's text, not its number: moving it is not a new finding, editing it is.
                        r = finding(rule, severity, f"{where}:{no}", " ".join(ascii(line).strip("'\"").split())[:140], f"{where}|{line.strip()}")
                        found[r["id"]] = r
    return list(found.values()), count


def third_party_skills(base):
    """Skill folders in the CLIs that this repo does not own, e.g. ones a plugin or an app put there."""
    import yaml
    manifest = yaml.safe_load((ROOT / "ai-config/manifest.yaml").read_text(encoding="utf-8"))
    inside = {base.resolve(), ROOT.resolve()}
    seen = {}
    for c in manifest["platforms"]["windows" if WINDOWS else "macos"]["skills"]["clients"]:
        folder = HOME / c["path"]
        for d in sorted(folder.iterdir()) if folder.is_dir() else []:
            real = d.resolve()
            if d.name != ".trash" and real.is_dir() and not inside & {real, *real.parents}:
                seen[real] = True
    return list(seen)


def digest(folder):
    h = hashlib.sha256()
    for f in text_files(folder):
        h.update(f.relative_to(folder).as_posix().encode() + b"\0" + f.read_bytes() + b"\0")
    return h.hexdigest()[:16]


def package_of(command, args):
    """(ecosystem, name, version or None) of a server started through npx, uvx and friends; None for anything else."""
    tool = Path(str(command)).name.lower().removesuffix(".cmd").removesuffix(".exe")
    args = [str(a) for a in args or []]
    if tool == "cmd" and len(args) > 1:  # Windows: cmd /c npx ...
        return package_of(args[1], args[2:])
    if tool in ("pnpm", "yarn") and args[:1] == ["dlx"]:
        tool, args = "npx", args[1:]
    if tool not in ("npx", "bunx", "uvx"):
        return None
    spec = None
    for i, a in enumerate(args):
        if a in ("-p", "--package", "--from") and i + 1 < len(args):
            spec = args[i + 1]
            break
        if not a.startswith("-"):
            spec = a
            break
    if not spec:
        return None
    m = re.match(r"^(@[^/]+/[^@]+|[^@=\[]+)(?:\[[^\]]*\])?(?:(?:@|==)(\d.*))?", spec)
    return ("PyPI" if tool == "uvx" else "npm", m.group(1), m.group(2)) if m else None


def client_servers():
    """MCP servers registered in the CLIs themselves: (client, name, definition)."""
    out = []
    claude = read_json(HOME / ".claude.json", {})
    blocks = [("Claude Code", claude.get("mcpServers"))]
    blocks += [("Claude Code project", p.get("mcpServers")) for p in (claude.get("projects") or {}).values() if isinstance(p, dict)]
    blocks.append(("Gemini", read_json(HOME / ".gemini/settings.json", {}).get("mcpServers")))
    for d in ("Library/Application Support/Code/User", ".config/Code/User", "AppData/Roaming/Code/User"):
        blocks.append(("VS Code", read_json(HOME / d / "mcp.json", {}).get("servers")))
    try:
        import tomllib
        blocks.append(("Codex", tomllib.loads((HOME / ".codex/config.toml").read_text(encoding="utf-8")).get("mcp_servers")))
    except (ImportError, OSError, ValueError):
        pass
    for client, servers in blocks:
        out += [(client, n, d) for n, d in (servers or {}).items() if isinstance(d, dict)]
    return out


def server_findings(where, name, d):
    out = []
    pkg = package_of(d.get("command", ""), d.get("args"))
    if pkg and not pkg[2]:
        out.append(finding("mcp-unpinned", "high", where, f"{name} runs {pkg[1]} without a version: every start can fetch new code", f"{where}|{name}|{pkg[1]}"))
    url = str(d.get("url") or d.get("httpUrl") or "")
    if url.startswith("http://") and not re.match(r"http://(localhost|127\.0\.0\.1|\[::1\])([:/]|$)", url):
        out.append(finding("mcp-plain-http", "high", where, f"{name} talks to a remote server without TLS", f"{where}|{name}|http"))
    return out


def osv(pkg):
    body = json.dumps({"package": {"ecosystem": pkg[0], "name": pkg[1]}, "version": pkg[2]}).encode()
    req = urllib.request.Request("https://api.osv.dev/v1/query", data=body, headers={"Content-Type": "application/json"})
    with urllib.request.urlopen(req, timeout=20) as r:
        return json.load(r).get("vulns") or []


def scan_mcp():
    import yaml
    found, pkgs, notes = [], {}, []
    files = sorted((ROOT / "ai-config/mcp").glob("*.yaml"))
    for f in files:
        d = yaml.safe_load(f.read_text(encoding="utf-8")) or {}
        found += server_findings(f"ai-config/mcp/{f.name}", d.get("name"), d)
        pkg = package_of(d.get("command", ""), d.get("args"))
        if pkg and pkg[2]:
            pkgs[pkg] = f.name
    registered = client_servers()
    for client, name, d in registered:
        found += server_findings(client, name, d)

    def ask(item):
        pkg, name = item
        try:
            return [finding("mcp-vulnerable", "high", f"ai-config/mcp/{name}", f"{pkg[1]} {pkg[2]}: {v['id']} {v.get('summary', '')}"[:200],
                            f"{pkg}|{v['id']}") for v in osv(pkg)]
        except (OSError, ValueError):
            return None

    with cf.ThreadPoolExecutor(6) as ex:  # only AI-OS's own public packages are looked up, never the names you registered
        answers = list(ex.map(ask, pkgs.items()))
    if None in answers:
        notes.append(f"{answers.count(None)} not checked against osv.dev (unreachable)")
    found += [f for a in answers if a for f in a]
    unique = {f["id"]: f for f in found}
    return list(unique.values()), f"{len(files)} AI-OS servers and {len(registered)} registered in the CLIs", notes


# Known malicious releases (npm, PyPI, extensions, MCP...) already on this machine. Read-only, and it sends nothing.
# Go checks the module against its public checksum log; the catalogs ship inside it, so a new version brings new ones.
# ponytail: pinned by hand; bump it (7 days after a release) or attacks newer than this version are not known to it.
BUMBLEBEE = "github.com/perplexityai/bumblebee"
BUMBLEBEE_VERSION = "v0.2.1"


def scan_installed(projects):
    if not shutil.which("go"):
        return [], "skipped, needs Go", []
    rc, text = run(["go", "mod", "download", "-json", f"{BUMBLEBEE}@{BUMBLEBEE_VERSION}"], 300)
    try:
        catalogs = str(Path(json.loads(text[text.index("{"):])["Dir"]) / "threat_intel")
    except (ValueError, KeyError):
        return [], "nothing", [f"Bumblebee did not download: {tail(text, 120)}"]
    found, seen, notes = {}, 0, []
    # Projects sit next to this checkout; a checkout right in the home folder has no such folder to scan.
    for profile_args in (["baseline"], *([["project", "--root", str(projects)]] if projects != HOME else [])):
        rc, text = run(["go", "run", f"{BUMBLEBEE}/cmd/bumblebee@{BUMBLEBEE_VERSION}", "scan", "--profile", *profile_args,
                        "--exposure-catalog", catalogs, "--findings-only", "--max-duration", "10m"], 900)
        done = False
        for line in text.splitlines():
            try:
                d = json.loads(line)
            except ValueError:
                continue
            if not isinstance(d, dict):
                continue
            if d.get("record_type") == "scan_summary":
                done, seen = d.get("status") == "complete", seen + d.get("files_considered", 0)
            elif d.get("record_type") == "finding":
                name = f"{d.get('ecosystem')} {d.get('package_name')} {d.get('version')}"
                f = finding("malicious-package", "critical", str(d.get("source_file") or d.get("project_path")),
                            f"{name}: {d.get('catalog_name') or d.get('catalog_id')}"[:200], f"{name}|{d.get('source_file')}")
                found[f["id"]] = f
        if not done:
            notes.append(f"{profile_args[0]} scan did not finish: {tail(text, 120)}")
    return list(found.values()), f"{seen} files, Bumblebee {BUMBLEBEE_VERSION}", notes


def line_text(path, number):
    try:
        return path.read_text(encoding="utf-8", errors="replace").splitlines()[number - 1].strip() if number else ""
    except (OSError, IndexError):
        return ""


def scan_repo():
    """The aios-security-audit scanners. Semgrep is the slow one, so it runs beside the rest."""
    script = ROOT / "ai-config/skills/aios-security-audit/scripts/scan.py"
    groups = ["semgrep", "gitleaks,osv-scanner,audit,trivy,hadolint"]
    names = [n for g in groups for n in g.split(",")]
    found, ran, notes, lesser = [], [], [], 0

    def part(only):
        with tempfile.TemporaryDirectory() as tmp:  # raw reports can quote secrets: never keep them
            skip = ",".join(n for n in names if n not in only.split(","))
            rc, text = run([sys.executable, str(script), str(ROOT), "--out", tmp, "--skip", skip], 2400)
            return read_json(Path(tmp) / "findings.json", None), text

    with cf.ThreadPoolExecutor(2) as ex:
        for only, (data, text) in zip(groups, ex.map(part, groups)):
            if data is None:
                notes.append(f"{only} did not finish: {tail(text, 120)}")
                continue
            for name, status in data["status"].items():
                if name in only.split(","):
                    ran.append(name) if status.startswith("ran") else notes.append(f"{name} {status}")
            for f in data["findings"]:
                if f["severity"] not in ("critical", "high"):
                    lesser += 1  # counted, not listed: /aios-security-audit is where those get triaged
                    continue
                where = f"{f['file']}:{f['line']}" if f["line"] else f["file"]
                # gitleaks points into history, where a line never moves; elsewhere key on the line's text.
                spot = f"{f['detail']}|{f['line']}" if f["tool"] == "gitleaks" else line_text(ROOT / f["file"], f["line"])
                found.append(finding(f"{f['tool']} {f['rule']}", f["severity"], where, f["title"][:140],
                                     f"{f['file']}|{spot}|{f['title'].split(':')[0]}"))
    # "no lockfile in the root" is not a scanner that failed to run
    return found, f"{', '.join(ran) or 'nothing'} ({lesser} medium or lower not listed)", [n for n in notes if "no pnpm or npm lockfile" not in n]


def installer_dry_runs():
    out = []
    if not WINDOWS:
        rc, text = run(["bash", str(ROOT / "setup/install-mac.dry-run.sh")], 300)
        out.append((OK if rc == 0 else FAIL, "Installer macOS/Linux", "dry run passed" if rc == 0 else f"dry run failed: {tail(text)}"))
    pwsh = shutil.which("pwsh")
    if pwsh:
        rc, text = run([pwsh, "-NoProfile", "-File", str(ROOT / "setup/install-windows.dry-run.ps1")], 300)
        out.append((OK if rc == 0 else FAIL, "Installer Windows", "dry run passed" if rc == 0 else f"dry run failed: {tail(text)}"))
    else:
        out.append((WARN if WINDOWS else OK, "Installer Windows", "rules checked; its dry run needs PowerShell 7 and runs in CI"))
    return out


def judge(label, scanned, found, notes, accepted):
    """One report line per area: unreviewed high findings FAIL, a gap in coverage or a medium one WARNs."""
    new = [f for f in found if f["id"] not in accepted]
    bad = [f for f in new if f["severity"] in ("critical", "high")]
    mid = [f for f in new if f["severity"] == "medium"]
    text = scanned + f"; {len(bad)} high, {len(mid)} medium to review"
    if len(new) < len(found):
        text += f", {len(found) - len(new)} already reviewed"
    if notes:
        text += "; NOT checked: " + "; ".join(notes)
    shown = "".join(f"\n      [{f['id']}] {f['severity']} {f['rule']} {f['where']}: {f['what']}" for f in (bad + mid)[:15])
    if len(bad + mid) > 15:
        shown += f"\n      and {len(bad + mid) - 15} more in {LAST}"
    return FAIL if bad else WARN if mid or notes else OK, label, text + shown


def step_security(cfg, dry):
    base = main_checkout()
    accepted = {k for p in ACCEPTED for k in read_json(p, {})}
    skills = [ROOT / "ai-config/skills", ROOT / "vendor/gstack", *(d for n, d in skill_sources(ROOT).items() if "ecc" in d.parts)]
    foreign = third_party_skills(base)
    commands = [ROOT / "ai-config/commands", ROOT / "ai-config/agents", ROOT / "setup/hooks", ROOT / "vendor/ecc/agents",
                HOME / ".claude/commands", HOME / ".claude/agents", HOME / ".gemini/commands", HOME / ".codex/prompts"]
    installers = [*(p for g in ("setup/*.sh", "setup/*.ps1", "memory/**/*.sh", "memory/**/*.ps1", "llm/**/*.sh") for p in sorted(ROOT.glob(g))),
                  *(p for p in (ROOT / "apps/create-ai-os/bin", ROOT / "apps/create-ai-os/lib") if p.exists())]

    def skill_area():
        found, n = scan_text(skills + foreign, CONTENT_RULES, base)
        for d in foreign:
            where = name_of(d, base)
            found.append(finding("third-party-skill", "medium", where, "not from this repo, new or changed since you accepted it: review it with the supply-chain-vetter agent",
                                 f"{where}|{digest(d)}"))
        return ("Skills", f"{n} files, {len(foreign)} third-party folder(s)", found, [])

    def command_area():
        found, n = scan_text([p for p in commands if p.exists()], CONTENT_RULES, base)
        return "Commands, agents, hooks", f"{n} files", found, []

    def installer_area():
        found, n = scan_text(installers, INSTALL_RULES, base)
        return "Install process", f"{n} scripts (Linux, macOS, Windows)", found, []

    def mcp_area():
        found, scanned, notes = scan_mcp()
        return "MCP servers", scanned, found, notes

    def repo_area():
        found, ran, notes = scan_repo()
        return "Repository", f"scanned with {ran}", found, notes

    def installed_area():
        found, scanned, notes = scan_installed(base.parent)
        return "Installed packages", scanned, found, notes

    with cf.ThreadPoolExecutor(4) as ex:
        repo, dries, installed = ex.submit(repo_area), ex.submit(installer_dry_runs), ex.submit(installed_area)
        areas = [skill_area(), command_area(), ex.submit(mcp_area).result(), installer_area(), repo.result(), installed.result()]
        rows = [judge(*a, accepted) for a in areas]
        rows[4:4] = dries.result()
    write_json(LAST, {"at": time.strftime("%Y-%m-%d %H:%M"), "findings": {f["id"]: f for a in areas for f in a[2] if f["id"] not in accepted}})
    return rows


def accept(ids):
    last = read_json(LAST, {}).get("findings", {})
    chosen = list(last) if ids == "all" else [i.strip() for i in ids.split(",") if i.strip()]
    unknown = [i for i in chosen if i not in last]
    if unknown or not chosen:
        print(f"not in the last security run: {', '.join(unknown) or '(nothing pending)'}", file=sys.stderr)
        return 2
    mine = read_json(ACCEPTED[1], {})
    for i in chosen:
        mine[i] = f"{last[i]['rule']} {last[i]['where']}"
        print(f"accepted {i}  {mine[i]}")
    write_json(ACCEPTED[1], mine)
    return 0


# ─── schedule ─────────────────────────────────────────────────────────────────

def config():
    return {**DEFAULTS, **read_json(CONFIG, {})}


def parse_when(days, at):
    chosen = [d.strip().lower()[:3] for d in days.split(",") if d.strip()] if isinstance(days, str) else list(days)
    if not chosen or any(d not in DAYS for d in chosen):
        raise ValueError(f"--days takes names such as mon,thu; got {days!r}")
    m = re.fullmatch(r"([01]?\d|2[0-3]):([0-5]\d)", at)
    if not m:
        raise ValueError(f"--at takes HH:MM (24 h); got {at!r}")
    return sorted(set(chosen), key=DAYS.index), int(m.group(1)), int(m.group(2))


def plist(days, hour, minute):
    log = str(LOGS / "launchd-maintain.log")
    return {"Label": LABEL, "ProgramArguments": [sys.executable, str(Path(__file__).resolve()), "--notify"],
            "StartCalendarInterval": [{"Weekday": DAYS.index(d), "Hour": hour, "Minute": minute} for d in days],
            "LowPriorityIO": True, "Nice": 10, "StandardOutPath": log, "StandardErrorPath": log}


def systemd_units(days, hour, minute):
    quote = lambda s: '"' + str(s).replace("\\", "\\\\").replace('"', '\\"').replace("%", "%%") + '"'
    service = ("[Unit]\nDescription=AI-OS maintenance (ai-os maintain)\n\n[Service]\nType=oneshot\nNice=10\n"
               f"ExecStart={quote(sys.executable)} {quote(Path(__file__).resolve())} --notify\n")
    timer = ("[Unit]\nDescription=AI-OS maintenance schedule\n\n[Timer]\n"
             f"OnCalendar={','.join(d.capitalize() for d in days)} *-*-* {hour:02d}:{minute:02d}:00\nPersistent=true\n\n"
             "[Install]\nWantedBy=timers.target\n")
    return service, timer


def launchd_loaded():
    return run(["launchctl", "print", f"gui/{os.getuid()}/{LABEL}"], 10)[0] == 0


def register(days, hour, minute):
    if sys.platform == "darwin":
        target = HOME / f"Library/LaunchAgents/{LABEL}.plist"
        target.parent.mkdir(parents=True, exist_ok=True)
        LOGS.mkdir(parents=True, exist_ok=True)
        target.write_bytes(plistlib.dumps(plist(days, hour, minute)))
        domain = f"gui/{os.getuid()}"
        run(["launchctl", "bootout", f"{domain}/{LABEL}"], 30)
        for _ in range(10):  # bootout returns before launchd has finished (see install-health.sh)
            if not launchd_loaded():
                break
            time.sleep(1)
        for _ in range(3):
            rc, text = run(["launchctl", "bootstrap", domain, str(target)], 30)
            if rc == 0:
                return
            time.sleep(2)
        raise RuntimeError(f"launchctl bootstrap failed: {tail(text)}")
    if WINDOWS:  # the task itself belongs to memory/windows/ai-os-tasks.ps1, which reads days and time from maintain.json
        rc, text = run(["powershell.exe", "-NoProfile", "-ExecutionPolicy", "Bypass", "-File",
                        str(ROOT / "memory/windows/ai-os-tasks.ps1"), "install", "-Only", "maintain"], 120)
        if rc:
            raise RuntimeError(tail(text))
        return
    folder = HOME / ".config/systemd/user"
    folder.mkdir(parents=True, exist_ok=True)
    for suffix, text in zip(("service", "timer"), systemd_units(days, hour, minute)):
        (folder / f"{UNIT}.{suffix}").write_text(text, encoding="utf-8")
    for cmd in (["daemon-reload"], ["enable", f"{UNIT}.timer"], ["restart", f"{UNIT}.timer"]):
        rc, text = run(["systemctl", "--user", *cmd], 60)
        if rc:
            raise RuntimeError(f"systemctl --user {' '.join(cmd)}: {tail(text)}")


def unregister():
    if sys.platform == "darwin":
        run(["launchctl", "bootout", f"gui/{os.getuid()}/{LABEL}"], 30)
        (HOME / f"Library/LaunchAgents/{LABEL}.plist").unlink(missing_ok=True)
    elif WINDOWS:
        run(["powershell.exe", "-NoProfile", "-ExecutionPolicy", "Bypass", "-File",
             str(ROOT / "memory/windows/ai-os-tasks.ps1"), "uninstall", "-Only", "maintain"], 120)
    else:
        run(["systemctl", "--user", "disable", "--now", f"{UNIT}.timer"], 60)
        for suffix in ("service", "timer"):
            (HOME / f".config/systemd/user/{UNIT}.{suffix}").unlink(missing_ok=True)
        run(["systemctl", "--user", "daemon-reload"], 60)


def registered():
    if sys.platform == "darwin":
        return launchd_loaded()
    if WINDOWS:
        return run(["schtasks", "/Query", "/TN", "AI-OS maintain"], 15)[0] == 0
    return run(["systemctl", "--user", "is-enabled", f"{UNIT}.timer"], 15)[0] == 0


def install(a):
    cfg = config()
    if a.auto and not cfg["schedule"]:
        print("scheduled maintenance is off by choice (turn on: ai-os maintain --install)")
        return 0
    days, hour, minute = parse_when(a.days or cfg["days"], a.at or cfg["at"])
    cfg.update(schedule=True, days=days, at=f"{hour:02d}:{minute:02d}")
    if a.update is not None:
        cfg["update"] = a.update
    write_json(CONFIG, cfg)
    try:
        register(days, hour, minute)
    except (RuntimeError, OSError) as e:
        print(f"could not schedule: {e}", file=sys.stderr)
        return 1
    print(f"scheduled: {', '.join(days)} at {cfg['at']}; package updates {'on' if cfg['update'] else 'off (turn on: --install --update)'}")
    return 0


def status():
    cfg = config()
    print(f"registered:  {'yes' if registered() else 'NO (ai-os maintain --install)'}")
    print(f"schedule:    {', '.join(cfg['days'])} at {cfg['at']}; package updates {'on' if cfg['update'] else 'off'}")
    logs = sorted(LOGS.glob("maintain-*.log"))
    print(f"last report: {logs[-1] if logs else 'never ran'}")
    if logs:
        print(logs[-1].read_text(encoding="utf-8"))
    return 0


def notify(title, body):
    # The text goes in through the environment, never into a script: details can quote file contents.
    env = {**os.environ, "AIOS_TITLE": title, "AIOS_BODY": body[:220]}
    if sys.platform == "darwin":
        run(["osascript", "-e", 'display notification (system attribute "AIOS_BODY") with title (system attribute "AIOS_TITLE") sound name "Basso"'], 15, env=env)
    elif WINDOWS:
        run(["powershell.exe", "-NoProfile", "-Command",
             "Add-Type -AssemblyName System.Windows.Forms, System.Drawing; $n = New-Object System.Windows.Forms.NotifyIcon; "
             "$n.Icon = [System.Drawing.SystemIcons]::Warning; $n.Visible = $true; "
             "$n.ShowBalloonTip(10000, $env:AIOS_TITLE, $env:AIOS_BODY, 'Warning'); Start-Sleep 10; $n.Dispose()"], 30, env=env)
    else:
        run(["notify-send", "--urgency=critical", title, body[:220]], 15)


# ─── run ──────────────────────────────────────────────────────────────────────

def guarded(name, cfg, dry):
    started = time.time()
    try:
        rows = globals()[f"step_{name}"](cfg, dry)
    except Exception as e:  # a step that crashes is itself a finding, and must not hide the others
        rows = [(FAIL, name, f"step crashed: {type(e).__name__}: {e}")]
    return rows, time.time() - started


def maintain(steps, dry, notify_on_fail):
    cfg, results, started = config(), {}, time.time()
    for name in [s for s in ("links", "packages") if s in steps]:
        results[name] = guarded(name, cfg, dry)
    rest = [s for s in ("system", "security") if s in steps]
    with cf.ThreadPoolExecutor(2) as ex:
        results.update(zip(rest, ex.map(lambda s: guarded(s, cfg, dry), rest)))
    lines, rows = [f"AI-OS maintenance — {time.strftime('%Y-%m-%d %H:%M')}" + (" (dry run)" if dry else "")], []
    for name, (step_rows, seconds) in results.items():
        lines.append(f"\n── {name} ({seconds:.0f}s)")
        lines += [f"{ICON[s]} {label:<24} {detail}" for s, label, detail in step_rows]
        rows += step_rows
    fails, warns = [r for r in rows if r[0] == FAIL], [r for r in rows if r[0] == WARN]
    lines.append(f"\n{len(rows) - len(fails) - len(warns)} ok, {len(warns)} warn, {len(fails)} fail in {time.time() - started:.0f}s")
    report = "\n".join(lines) + "\n"
    print(report, end="", flush=True)
    LOGS.mkdir(parents=True, exist_ok=True)
    (LOGS / f"maintain-{time.strftime('%Y-%m-%d-%H%M%S')}.log").write_text(report, encoding="utf-8")
    for old in LOGS.glob("maintain-*.log"):
        if time.time() - old.stat().st_mtime > 60 * 86400:
            old.unlink()
    if notify_on_fail and fails:
        notify(f"AI-OS maintenance: {len(fails)} failing", "; ".join(f"{r[1]}: {r[2].splitlines()[0]}" for r in fails))
    return 1 if fails else 0


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--only", default=",".join(STEPS), help="comma-separated: " + ",".join(STEPS))
    ap.add_argument("--dry-run", action="store_true")
    ap.add_argument("--notify", action="store_true")
    ap.add_argument("--accept", metavar="ID[,ID]|all")
    ap.add_argument("--install", action="store_true")
    ap.add_argument("--auto", action="store_true", help="with --install, from the installers: respect an earlier --uninstall")
    ap.add_argument("--uninstall", action="store_true")
    ap.add_argument("--status", action="store_true")
    ap.add_argument("--days")
    ap.add_argument("--at")
    ap.add_argument("--update", action=argparse.BooleanOptionalAction, default=None, help="with --install: upgrade outdated packages too")
    a = ap.parse_args(argv)
    if (a.days or a.at or a.update is not None or a.auto) and not a.install:
        ap.error("--days, --at, --update and --auto go with --install")
    if a.accept:
        return accept(a.accept)
    if a.status:
        return status()
    if a.uninstall:
        unregister()
        write_json(CONFIG, {**config(), "schedule": False})
        print("scheduled maintenance removed; run it by hand any time: ai-os maintain")
        return 0
    if a.install:
        try:
            return install(a)
        except ValueError as e:
            ap.error(str(e))
    steps = [s.strip() for s in a.only.split(",") if s.strip()]
    if not steps or set(steps) - set(STEPS):
        ap.error(f"--only takes {', '.join(STEPS)}")
    return maintain(steps, a.dry_run, a.notify)


if __name__ == "__main__":
    for _stream in (sys.stdout, sys.stderr):  # Windows consoles default to cp1252 and choke on the status symbols
        if hasattr(_stream, "reconfigure"):
            _stream.reconfigure(encoding="utf-8", errors="replace")
    sys.exit(main())
