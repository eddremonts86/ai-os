"""verify.sh section 9 reaches the end of the script when the Node list is empty or nothing is installed."""

import os
import subprocess
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
VERIFY = (ROOT / "setup" / "verify.sh").read_text(encoding="utf-8")
BLOCK = VERIFY[VERIFY.index('section "9.'):VERIFY.index('section "10.')]


def run_9(npm_list, installed):
    """Run the real section-9 block under verify.sh's own `set -euo pipefail`; returns (output, reached_the_end)."""
    with tempfile.TemporaryDirectory() as tmp:
        pkgs = Path(tmp) / "dev-env" / "packages"
        pkgs.mkdir(parents=True)
        (pkgs / "npm-globals.txt").write_text(npm_list, encoding="utf-8")
        script = (
            "set -euo pipefail\n"
            'section(){ :; }; ok(){ echo "OK $*"; }; warn(){ echo "WARN $*"; }; PASS=0\n'
            'pnpm(){ printf "%s" "$PNPM_GLOBALS"; }\n'
            f'AI_OS_ROOT="{tmp}"\n' + BLOCK + '\necho REACHED_THE_END\n'
        )
        env = {**os.environ, "PNPM_GLOBALS": "".join(f"/g/node_modules/{n}\n" for n in installed)}
        out = subprocess.run(["bash", "-c", script], capture_output=True, text=True, env=env).stdout
        return out, "REACHED_THE_END" in out


@unittest.skipIf(os.name == "nt", "shell script: verify.sh is the POSIX verifier (Windows has verify-windows.ps1)")
class VerifyNodeGlobalsTests(unittest.TestCase):
    def test_an_empty_list_with_nothing_installed_does_not_end_the_script(self):
        out, reached = run_9("# nothing to install\n\n", [])
        self.assertTrue(reached, out)
        self.assertIn("All 0 global Node packages present (0 total installed)", out)

    def test_an_empty_list_with_other_globals_installed_passes(self):
        out, reached = run_9("# nothing to install\n", ["pnpm", "tsx"])
        self.assertTrue(reached, out)
        self.assertIn("All 0 global Node packages present (2 total installed)", out)

    def test_a_listed_package_that_is_present_passes(self):
        out, reached = run_9("# tools\n@google/gemini-cli\n", ["gemini-cli"])
        self.assertTrue(reached, out)
        self.assertIn("All 1 global Node packages present", out)

    def test_a_missing_package_is_reported_and_the_script_goes_on(self):
        out, reached = run_9("typescript\nprettier\n", ["typescript"])
        self.assertTrue(reached, out)
        self.assertIn("1 global Node packages missing: prettier", out)


if __name__ == "__main__":
    unittest.main()
