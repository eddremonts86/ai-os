"""setup/hooks/claude-ui-sdk-guard.py reminds when a widget is typed by hand, and stays quiet otherwise."""

import json
import os
import subprocess
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
HOOK = ROOT / "setup" / "hooks" / "claude-ui-sdk-guard.py"


def run(tool_input, raw=None, **env):
    stdin = raw if raw is not None else json.dumps({"tool_input": tool_input})
    p = subprocess.run([sys.executable, str(HOOK)], input=stdin, capture_output=True, text=True, timeout=30,
                       env={**os.environ, "AIOS_UI_SDK_GUARD": "", **env})
    assert p.returncode == 0, p.stderr
    return json.loads(p.stdout)["hookSpecificOutput"] if p.stdout.strip() else None


class UiSdkGuardTests(unittest.TestCase):
    MENU = {"file_path": "/x/src/Menu.tsx", "content": '<div role="menu" />'}

    def test_a_new_widget_gets_the_reminder(self):
        out = run(self.MENU)
        self.assertEqual(out["hookEventName"], "PostToolUse")
        self.assertIn("role=menu", out["additionalContext"])
        self.assertIn("ui-sdk", out["additionalContext"])

    def test_edit_and_multiedit_report_only_what_they_add(self):
        path = "/x/src/A.vue"
        self.assertIsNone(run({"file_path": path, "old_string": '<div role="menu">', "new_string": '<div role="menu" id="m">'}))
        out = run({"file_path": path, "edits": [{"old_string": "a", "new_string": '<ul role="listbox">'}]})
        self.assertIn("role=listbox", out["additionalContext"])

    def test_quiet_for_other_files_exceptions_and_bad_input(self):
        self.assertIsNone(run({"file_path": "/x/README.md", "content": '<div role="menu">'}))
        self.assertIsNone(run({"file_path": "/x/node_modules/a/B.tsx", "content": '<div role="menu">'}))
        self.assertIsNone(run({"file_path": "/x/A.tsx", "content": '<div role="menu"> {/* sdk-allow: demo */}'}))
        self.assertIsNone(run({"file_path": "/x/A.tsx", "content": 'import "@ui-sdk/core"\n<div role="menu">'}))
        self.assertIsNone(run(None, raw="not json"))
        self.assertIsNone(run(self.MENU, AIOS_UI_SDK_GUARD="off"))

    def test_it_is_wired(self):
        src = (ROOT / "setup" / "wire-memory-hook.py").read_text(encoding="utf-8")
        self.assertIn('"claude-ui-sdk-guard.py", 10, "Write|Edit|MultiEdit"', src)


if __name__ == "__main__":
    unittest.main()
