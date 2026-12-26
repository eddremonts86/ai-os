"""setup/hooks/claude-pr-guard.py refuses a PR whose body misses the aios-pr-create standard, and nothing else."""

import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
HOOK = ROOT / "setup" / "hooks" / "claude-pr-guard.py"
CHECK = ROOT / "ai-config" / "skills" / "aios-pr-create" / "scripts" / "check_pr_body.py"

GOOD = """Test feedback on the ticket raised four points; this PR fixes two and lists the rest below.

## Fixed

### 1. The title field had the wrong label

**Problem:** the field that edits the short title was labelled "Original title", so testers edited the wrong thing.
**Fix:** the label is now "Title". Saving is unchanged.

## Not in this PR

| Point | Status | Why / where it belongs |
| --- | --- | --- |
| Title mandatory | Not done | Business rule, belongs in backend validation |

## How it was tested

- Unit: 60 tests pass, including `Array<string>` handling.
- Manual against the test backend with record 123; nothing saved.
"""
THIN = "## Summary\n\nFixed the label.\n\n## Testing Done\n\n- [x] tests pass\n"


class PrGuardTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.dir = Path(self.tmp.name)
        (self.dir / "good.md").write_text(GOOD, encoding="utf-8")
        (self.dir / "thin.md").write_text(THIN, encoding="utf-8")
        (self.dir / "payload.json").write_text(json.dumps({"title": "t", "description": THIN}), encoding="utf-8")
        (self.dir / "good.json").write_text(json.dumps({"title": "t", "description": GOOD}), encoding="utf-8")
        (self.dir / "retarget.json").write_text(json.dumps({"version": 3, "toRef": {"id": "refs/heads/main"}}))

    def tearDown(self):
        self.tmp.cleanup()

    def run_hook(self, command, tool="Bash", **env):
        event = {"tool_name": tool, "tool_input": {"command": command}, "cwd": str(self.dir)}
        p = subprocess.run([sys.executable, str(HOOK)], input=json.dumps(event), capture_output=True, text=True,
                           timeout=30, env={**os.environ, **env})
        self.assertEqual(p.returncode, 0, p.stderr)
        return json.loads(p.stdout)["hookSpecificOutput"] if p.stdout.strip() else None

    def assertDenied(self, command, needle, tool="Bash"):
        out = self.run_hook(command, tool)
        self.assertIsNotNone(out, command)
        self.assertEqual(out["permissionDecision"], "deny")
        self.assertIn(needle, out["permissionDecisionReason"])

    def test_checker_passes_the_standard_and_names_what_a_thin_body_misses(self):
        ok = subprocess.run([sys.executable, str(CHECK), str(self.dir / "good.md")], capture_output=True, text=True)
        self.assertEqual(ok.returncode, 0, ok.stdout)
        bad = subprocess.run([sys.executable, str(CHECK), str(self.dir / "thin.md")], capture_output=True, text=True)
        self.assertEqual(bad.returncode, 1)
        self.assertIn("problem statement", bad.stdout)
        self.assertIn("Not in this PR", bad.stdout)

    def test_gh_pr_create(self):
        self.assertIsNone(self.run_hook('gh pr create --base dev --title "x" --body-file good.md'))
        self.assertDenied('gh pr create --base dev --title "x" --body-file thin.md', "problem statement")
        self.assertDenied('gh pr create --title "x" --body "Fixed it"', "not checkable")
        self.assertDenied('gh pr create --title "x" --body-file missing.md', "not found")
        self.assertDenied('git push && GH_TOKEN=t gh pr create --title "x" --body-file thin.md', "problem statement")

    @unittest.skipUnless(os.name == "nt", "Git Bash paths only exist on Windows")
    def test_git_bash_paths_resolve_on_windows(self):
        drive, rest = str(self.dir / "good.md").replace("\\", "/").split(":", 1)
        self.assertIsNone(self.run_hook(f'gh pr create --title "x" --body-file /{drive.lower()}{rest}'))

    def test_variables_in_body_paths_are_resolved(self):
        good, thin = (self.dir / "good.md").as_posix(), (self.dir / "thin.md").as_posix()
        self.assertIsNone(self.run_hook(f'B="{good}" && gh pr create --title x --body-file "$B"'))
        self.assertIsNone(self.run_hook(f'export B="{good}"; gh pr create --title x --body-file ${{B}}'))
        self.assertIsNone(self.run_hook(f'$B = "{good}"; gh pr create --title x --body-file $B', tool="PowerShell"))
        self.assertIsNone(self.run_hook("gh pr create --title x --body-file $AIOS_T_BODY", AIOS_T_BODY=good))
        self.assertIsNone(self.run_hook(f'D="{self.dir.as_posix()}" && cd "$D" && gh pr create --title x --body-file good.md'))
        self.assertDenied(f'B="{good}"; B="{thin}"; gh pr create --title x --body-file $B', "problem statement")
        self.assertDenied(f'B="{thin}" && gh pr create --title x --body-file "$B"', "problem statement")
        self.assertDenied("gh pr create --title x --body-file $AIOS_T_UNSET_VAR", "cannot resolve")

    def test_heredoc_content_is_data_not_a_command(self):
        cmd = "python - <<'EOF'\nprint('x && gh pr create --title y --body \"z\"')\nEOF\necho done"
        self.assertIsNone(self.run_hook(cmd))
        self.assertDenied("cat > b.md <<'EOF'\nhi\nEOF\ngh pr create --title x --body-file thin.md", "problem statement")

    def test_a_leading_cd_moves_where_relative_body_files_are_read(self):
        sub = self.dir / "sub dir"
        sub.mkdir()
        (sub / "body.md").write_text(GOOD, encoding="utf-8")
        (self.dir / "body.md").write_text(THIN, encoding="utf-8")  # what the session folder holds
        self.assertIsNone(self.run_hook('cd "sub dir" && gh pr create --title "x" --body-file body.md'))
        self.assertIsNone(self.run_hook(f'cd "{sub}" && gh pr create --title "x" --body-file body.md'))
        self.assertIsNone(self.run_hook('Set-Location "sub dir"; gh pr create --title "x" --body-file body.md', tool="PowerShell"))
        self.assertDenied('gh pr create --title "x" --body-file body.md && cd "sub dir"', "problem statement")
        # Two PRs in one line: each body file is read from its own command's folder.
        self.assertIsNone(self.run_hook('gh pr create --title a --body-file good.md && cd "sub dir" && '
                                        'gh pr create --title b --body-file body.md'))
        self.assertDenied('cd "sub dir" && gh pr create --title a --body-file body.md && cd .. && '
                          'gh pr create --title b --body-file body.md', "problem statement")

    def test_bitbucket_rest_create_and_update(self):
        url = "https://git.example.test/rest/api/1.0/projects/K/repos/r/pull-requests"
        self.assertDenied(f'curl -s -X POST -H "Content-Type: application/json" --data @payload.json "{url}"', "Not in this PR")
        self.assertIsNone(self.run_hook(f'curl -s -X POST --data @good.json "{url}"'))
        self.assertIsNone(self.run_hook(f'curl -s -X PUT --data @retarget.json "{url}/7"'))
        self.assertDenied(f"Invoke-RestMethod -Method Post -Uri {url} -InFile thin.md", "problem statement", tool="PowerShell")

    def test_bitbucket_cloud_create_and_update(self):
        url = "https://api.bitbucket.org/2.0/repositories/w/r/pullrequests"
        self.assertDenied(f'curl -s -X POST --data @payload.json "{url}"', "Not in this PR")
        self.assertDenied(f'curl -s -X PUT --data @payload.json "{url}/7"', "Not in this PR")
        self.assertIsNone(self.run_hook(f'curl -s -X POST --data @good.json "{url}"'))
        self.assertIsNone(self.run_hook(f'curl -s "{url}?state=OPEN"'))
        self.assertIsNone(self.run_hook(f'curl -s -X POST --data @c.json "{url}/7/comments"'))

    def test_leaves_other_commands_alone(self):
        url = "https://git.example.test/rest/api/1.0/projects/K/repos/r/pull-requests"
        for cmd in (f'curl -s "{url}?state=OPEN"', f'curl -s -X POST --data @c.json "{url}/7/comments"',
                    "gh pr view 12", "gh pr edit 12 --add-reviewer someone", "gh api repos/o/r/pulls",
                    "gh pr create --base main --head dev --title promote --body 'Promotes #1, #2'", "git push",
                    'grep -rn "gh pr create" docs', 'git commit -m "docs: say gh pr create --body-file"',
                    f'echo "curl -X POST --data @x.json {url}"'):
            self.assertIsNone(self.run_hook(cmd), cmd)

    def test_wiring_registers_the_guard_on_shell_tools(self):
        src = (ROOT / "setup" / "wire-memory-hook.py").read_text(encoding="utf-8")
        self.assertIn('"claude-pr-guard.py", 10, "Bash|PowerShell"', src)


if __name__ == "__main__":
    unittest.main()
