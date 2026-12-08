"""memory/cron-reindex.sh indexes your repos, not whatever sits in the home folder."""

import os
import re
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path

SCRIPT = Path(__file__).resolve().parents[2] / "memory" / "cron-reindex.sh"


def find_bash():
    if os.name != "nt":
        return shutil.which("bash")
    git = shutil.which("git")  # `bash` on PATH is often WSL's; Git Bash sits next to git.exe
    for parent in (Path(git).parents[:4] if git else []):
        if (parent / "bin" / "bash.exe").exists():
            return str(parent / "bin" / "bash.exe")


BASH = find_bash()


@unittest.skipUnless(BASH, "needs bash")
class ReindexDiscoveryTests(unittest.TestCase):
    def run_reindex(self):
        home = Path(tempfile.mkdtemp())
        (home / "ai-os" / "memory").mkdir(parents=True)
        shutil.copy(SCRIPT, home / "ai-os" / "memory" / "cron-reindex.sh")
        (home / "ai-os" / ".git").mkdir()
        for repo in ("Projects/work/app", "Projects/own", ".nvm/versions/x", ".codex/.tmp/plugins", "Documents/Playground"):
            (home / repo / ".git").mkdir(parents=True)
        (home / "Projects" / ".git").mkdir()  # a meta repo around everything: depth 1, not a project
        stub = home / ".local" / "bin"
        stub.mkdir(parents=True)
        fake = '#!/usr/bin/env bash\necho \'{"status":"indexed","nodes":1}\'\n'
        (stub / "codebase-memory-mcp").write_text(fake, encoding="utf-8", newline="\n")
        (stub / "codebase-memory-mcp").chmod(0o755)  # POSIX `command -v` skips a file without the execute bit
        env = {k: v for k, v in os.environ.items() if k != "AI_OS_PROJECTS_DIR"}
        subprocess.run([BASH, (home / "ai-os/memory/cron-reindex.sh").as_posix()], env={**env, "HOME": home.as_posix()},
                       timeout=120, check=True, capture_output=True)
        log = next((home / "ai-os/memory/logs").glob("cron-reindex-*.log")).read_text(encoding="utf-8", errors="replace")
        return re.findall(r"✓ (\S+)", log)

    def test_a_clone_in_home_indexes_projects_and_ai_os_only(self):
        got = self.run_reindex()
        self.assertEqual(sorted(g for g in got if not g.endswith("ai-os")), ["own", "work/app"], got)
        self.assertEqual(len([g for g in got if g.endswith("ai-os")]), 1, got)  # ai-os itself, once


if __name__ == "__main__":
    unittest.main()
