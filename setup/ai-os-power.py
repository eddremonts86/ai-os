#!/usr/bin/env python3
"""ai-os off | on: stop everything that only serves AI work, and bring it back.

off  disables and unloads the background services (they stay off across logins), stops every running
     container and quits Docker Desktop, so its virtual machine gives the memory back.
on   restores exactly what off found running.

The state is ~/.ai-os/off.json. While it exists, health, maintain, backup and reindex skip what needs
the stopped services. Extra launchd labels to stop go in ~/.ai-os/off-extra.txt, one per line.
No volume, container or file is removed.
"""
import argparse
import json
import os
import shutil
import subprocess
import sys
from pathlib import Path

STATE = Path.home() / ".ai-os" / "off.json"
EXTRA = Path.home() / ".ai-os" / "off-extra.txt"
PLISTS = Path.home() / "Library" / "LaunchAgents"
# Background services of AI-OS. The scheduled jobs (health, maintain, backup, reindex) stay loaded: they hold
# no memory between runs and skip the stopped services. ui-indexador's daily refresh needs Ollama, so it stops.
AGENTS = ["ai.os.ollama", "ai.os.opencode", "ui-indexador.api", "ui-indexador.mcp", "ui-indexador.refresh"]
MAC = sys.platform == "darwin"


def run(*cmd, timeout=300):
    try:
        p = subprocess.run(cmd, capture_output=True, text=True, timeout=timeout)
    except (OSError, subprocess.TimeoutExpired) as e:
        return 1, str(e)
    return p.returncode, (p.stdout if p.returncode == 0 else p.stderr or p.stdout).strip()


def target(label=""):
    return f"gui/{os.getuid()}" + (f"/{label}" if label else "")


def loaded(label):
    return run("launchctl", "print", target(label))[0] == 0


def labels():
    try:
        extra = [line.split("#")[0].strip() for line in EXTRA.read_text(encoding="utf-8").splitlines()]
    except OSError:
        extra = []
    return list(dict.fromkeys(AGENTS + [x for x in extra if x]))


def running_containers():
    """Names of the running containers, or None when there is no Docker engine to ask."""
    if not shutil.which("docker"):
        return None
    rc, out = run("docker", "ps", "--format", "{{.Names}}", timeout=30)
    return out.split() if rc == 0 else None


def read_state():
    try:
        return json.loads(STATE.read_text(encoding="utf-8"))
    except FileNotFoundError:
        return None


def off():
    old = read_state() or {}
    containers = running_containers()
    agents = [x for x in labels() if loaded(x)] if MAC else []
    # A second `off` finds nothing running: keep what the first one recorded.
    state = {
        "agents": list(dict.fromkeys(old.get("agents", []) + agents)),
        "containers": list(dict.fromkeys(old.get("containers", []) + (containers or []))),
        "docker": old.get("docker", False) or containers is not None,
    }
    STATE.parent.mkdir(parents=True, exist_ok=True)
    STATE.write_text(json.dumps(state, indent=2) + "\n", encoding="utf-8")  # first: `on` can undo a partial off

    failed = []
    for label in agents:
        run("launchctl", "disable", target(label))
        rc, out = run("launchctl", "bootout", target(label))
        if rc and loaded(label):
            failed.append(f"{label}: {out}")
        else:
            print(f"stopped  {label}")
    if containers:
        rc, out = run("docker", "stop", *containers)
        if rc:
            failed.append(f"docker stop: {out}")
        else:
            print(f"stopped  containers: {', '.join(containers)}")
    if containers is not None:
        rc, out = run("docker", "desktop", "stop")
        if rc:
            failed.append(f"Docker Desktop is still running: {out}")
        else:
            print("stopped  Docker Desktop")

    for f in failed:
        print(f"FAILED   {f}", file=sys.stderr)
    print("AI-OS is off. Bring it back with: ai-os on")
    return 1 if failed else 0


def on():
    state = read_state()
    if state is None:
        print("AI-OS is not off: nothing to do")
        return 0
    failed = []
    for label in state["agents"]:
        run("launchctl", "enable", target(label))
        if not loaded(label):
            rc, out = run("launchctl", "bootstrap", target(), str(PLISTS / f"{label}.plist"))
            if rc:
                failed.append(f"{label}: {out}")
                continue
        print(f"started  {label}")
    if state["docker"]:
        if running_containers() is None:
            rc, out = run("docker", "desktop", "start")
            if rc:
                failed.append(f"Docker Desktop: {out}")
            else:
                print("started  Docker Desktop")
        if state["containers"]:
            rc, out = run("docker", "start", *state["containers"])
            if rc:
                failed.append(f"docker start: {out}")
            else:
                print(f"started  containers: {', '.join(state['containers'])}")

    for f in failed:
        print(f"FAILED   {f}", file=sys.stderr)
    if failed:
        print("Some services did not start; fix the cause and run `ai-os on` again.", file=sys.stderr)
        return 1
    STATE.unlink()
    print("AI-OS is on")
    return 0


def main(argv=None):
    ap = argparse.ArgumentParser(prog="ai-os", description=__doc__.splitlines()[0])
    ap.add_argument("action", choices=["off", "on"])
    return {"off": off, "on": on}[ap.parse_args(argv).action]()


if __name__ == "__main__":
    sys.exit(main())
