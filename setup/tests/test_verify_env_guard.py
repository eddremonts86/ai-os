"""verify.sh section 2b finds the env.sh guard where the repo keeps it: aios.zsh, sourced by the .zshrc."""

import os
import subprocess
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
VERIFY = (ROOT / "setup" / "verify.sh").read_text(encoding="utf-8")
BLOCK = VERIFY[VERIFY.index('section "2b.'):VERIFY.index('section "3.')]
GOOD_ZSHRC = 'source "${${(%):-%x}:A:h}/aios.zsh"\n'
GOOD_AIOS = '[ -f "$HOME/.ai-os/env.sh" ] && source "$HOME/.ai-os/env.sh"\n'


def run_2b(zshrc, aios):
    with tempfile.TemporaryDirectory() as tmp:
        zsh = Path(tmp) / "dev-env" / "dotfiles" / "zsh"
        zsh.mkdir(parents=True)
        (zsh / ".zshrc").write_text(zshrc, encoding="utf-8")
        if aios is not None:
            (zsh / "aios.zsh").write_text(aios, encoding="utf-8")
        script = (
            'section(){ :; }; req_ok(){ echo "REQ_OK $*"; }; req_fail(){ echo "REQ_FAIL $*"; }\n'
            'opt_ok(){ echo "OPT_OK $*"; }; opt_miss(){ echo "OPT_MISS $*"; }; warn(){ echo "WARN $*"; }\n'
            f'AI_OS_ROOT="{tmp}"; HOME_DIR="{tmp}/home"\n' + BLOCK
        )
        return subprocess.run(["bash", "-c", script], capture_output=True, text=True, check=True).stdout


@unittest.skipIf(os.name == "nt", "shell script: verify.sh is the POSIX verifier (Windows has verify-windows.ps1)")
class VerifyEnvGuardTests(unittest.TestCase):
    def test_the_guard_in_aios_zsh_passes(self):
        out = run_2b(GOOD_ZSHRC, GOOD_AIOS)
        self.assertIn("REQ_OK   tracked .zshrc sources aios.zsh", out)
        self.assertNotIn("REQ_FAIL", out)

    def test_an_aios_zsh_without_the_guard_fails(self):
        self.assertIn("REQ_FAIL", run_2b(GOOD_ZSHRC, "# nothing here\n"))

    def test_a_missing_aios_zsh_fails(self):
        self.assertIn("REQ_FAIL", run_2b(GOOD_ZSHRC, None))

    def test_a_zshrc_that_does_not_source_aios_zsh_fails(self):
        self.assertIn("REQ_FAIL", run_2b("# empty\n", GOOD_AIOS))

    def test_a_machine_path_in_either_file_is_reported(self):
        for zshrc, aios in ((GOOD_ZSHRC + "export PATH=/Users/someone/bin:$PATH\n", GOOD_AIOS),
                            (GOOD_ZSHRC, GOOD_AIOS + "export X=/home/someone/x\n")):
            self.assertRegex(run_2b(zshrc, aios), r"OPT_MISS hardcoded home paths")

    def test_the_repo_files_satisfy_it(self):
        zsh = ROOT / "dev-env" / "dotfiles" / "zsh"
        self.assertIn("$HOME/.ai-os/env.sh", (zsh / "aios.zsh").read_text(encoding="utf-8"))
        self.assertIn("aios.zsh", (zsh / ".zshrc").read_text(encoding="utf-8"))


if __name__ == "__main__":
    unittest.main()
