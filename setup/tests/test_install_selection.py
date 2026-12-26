"""install-mac.sh honours what the selector writes to install.yaml: exclude: drops packages from the shared lists,
skip: turns default-on parts off, extras:/ui_indexer:/floorplan: turn opt-ins on, and --full / AIOS_FULL=1 ignores skip: and exclude: (floorplan stays opt-in).
The functions are taken from the script itself, so these tests break if the script stops doing it."""

import os
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
SCRIPT = ROOT / "setup/install-mac.sh"
ONE_LINERS = ("warn", "profile_flag")  # `name() { ...; }` on one line
FUNCS = ("profile_get", "load_profile_flags", "without_excluded", "claude_skill_off")


@unittest.skipIf(os.name == "nt" or not shutil.which("yq"), "macOS/Linux shell script; needs yq")
class InstallSelectionTests(unittest.TestCase):
    def setUp(self):
        self.dir = Path(tempfile.mkdtemp())
        self.profile = self.dir / "install.yaml"

    def sh(self, body, profile="", env=None):
        self.profile.write_text(profile, encoding="utf-8")
        extract = "; ".join([f"eval \"$(sed -n '/^{f}() {{/p' {SCRIPT})\"" for f in ONE_LINERS]
                            + [f"eval \"$(sed -n '/^{f}() {{/,/^}}/p' {SCRIPT})\"" for f in FUNCS])
        script = (f"LOG_PREFIX=t; {extract}; "
                  f"INSTALL_PROFILE='{self.profile}'; {body}")
        clean = {k: v for k, v in os.environ.items()
                 if not k.startswith(("SKIP_", "AIOS_")) and k not in ("EXTRAS", "UI_INDEXER", "FLOORPLAN")}
        return subprocess.run(["bash", "-c", script], capture_output=True, text=True, timeout=30,
                              env={**clean, **(env or {})}, check=True).stdout

    def write(self, name, text):
        p = self.dir / name
        p.write_text(text, encoding="utf-8")
        return p

    def test_exclude_drops_brew_and_cask_lines_by_name_and_keeps_taps_and_comments(self):
        brewfile = self.write("Brewfile", 'tap "a/b"\n# ─── Core ───\nbrew "git"\nbrew "trivy"  # scanner\ncask "docker-desktop"\nbrew "jq"\n')
        out = self.sh(f"without_excluded {brewfile}", "exclude: [trivy, docker-desktop]\n")
        self.assertEqual(out, 'tap "a/b"\n# ─── Core ───\nbrew "git"\nbrew "jq"\n')

    def test_exclude_on_a_plain_list_matches_the_entry_without_its_comment(self):
        pip = self.write("pip.txt", "mcp[cli]   # SDK\nruff\nmypy # types\n")
        self.assertEqual(self.sh(f"without_excluded {pip}", 'exclude: ["mcp[cli]", mypy]\n'), "ruff\n")

    def test_exclude_by_bare_name_drops_a_pinned_entry(self):
        pip = self.write("pip.txt", "ruff\nliteparse==2.21.4   # lit\n")
        for exclude in ("liteparse", '"liteparse==2.21.4"'):
            self.assertEqual(self.sh(f"without_excluded {pip}", f"exclude: [{exclude}]\n"), "ruff\n", exclude)

    def test_model_pull_follows_the_effective_list_not_the_venv(self):
        text = SCRIPT.read_text(encoding="utf-8")
        self.assertIn("if grep -q '^liteparse' \"$PIP_USE\" 2>/dev/null && [ -x \"$AIOS_VENV/bin/lit\" ]; then", text)

    def test_no_profile_or_no_exclude_keeps_everything(self):
        brewfile = self.write("Brewfile", 'brew "git"\nbrew "jq"\n')
        self.assertEqual(self.sh(f"without_excluded {brewfile}", "fonts: true\n"), 'brew "git"\nbrew "jq"\n')

    def test_full_ignores_exclude(self):
        brewfile = self.write("Brewfile", 'brew "git"\nbrew "jq"\n')
        out = self.sh(f"without_excluded {brewfile}", "exclude: [jq]\n", {"AIOS_FULL": "1"})
        self.assertEqual(out, 'brew "git"\nbrew "jq"\n')

    show = ('load_profile_flags; echo "C=${SKIP_CLAUDE_NATIVE:-} O=${SKIP_OPENCODE:-} M=${SKIP_MEMORY:-} '
            'P=${SKIP_MCP:-} Y=${SKIP_PONYTAIL:-} H=${SKIP_MEMORY_HOOK:-}${SKIP_COMPACT_HOOK:-} '
            'X=$EXTRAS U=$UI_INDEXER L=$FLOORPLAN S=$AIOS_SHELL_THEME F=$AIOS_FONTS T=$AIOS_TERMINAL_THEME"')

    def test_skip_maps_every_part_to_its_switch(self):
        out = self.sh(self.show, "skip: [claude, opencode, memory, mcp, ponytail, hooks]\nextras: true\nui_indexer: true\n")
        self.assertEqual(out.strip(), "C=1 O=1 M=1 P=1 Y=1 H=11 X=1 U=1 L=0 S=0 F=0 T=0")

    def test_without_skip_everything_default_on_stays_on(self):
        self.assertEqual(self.sh(self.show, "fonts: true\n").strip(), "C= O= M= P= Y= H= X=0 U=0 L=0 S=0 F=1 T=0")

    def test_an_env_var_wins_over_skip(self):
        out = self.sh(self.show, "skip: [memory]\n", {"SKIP_MEMORY": "0"})
        self.assertIn("M=0", out)

    def test_full_turns_extras_and_ui_indexer_on_ignores_skip_and_leaves_the_look_opt_in(self):
        out = self.sh(self.show, "skip: [memory, mcp]\n", {"AIOS_FULL": "1"})
        self.assertEqual(out.strip(), "C= O= M= P= Y= H= X=1 U=1 L=0 S=0 F=0 T=0")
        out = self.sh(self.show, "shell_theme: true\n", {"AIOS_FULL": "1"})
        self.assertIn("S=1", out)

    def test_floorplan_is_opt_in_even_under_full_and_an_env_var_or_profile_turns_it_on(self):
        self.assertIn("L=0", self.sh(self.show, "", {"AIOS_FULL": "1"}))
        self.assertIn("L=1", self.sh(self.show, "floorplan: true\n"))
        # the script records the environment's FLOORPLAN in _ENV_FLOORPLAN before the first profile read
        self.assertIn("L=1", self.sh("_ENV_FLOORPLAN=1; " + self.show, ""))
        self.assertIn("L=1", self.sh(self.show, "floorplan: true\n", {"AIOS_FULL": "1"}))

    def test_a_second_read_once_yq_is_there_applies_the_opt_ins(self):
        # first read on a new Mac: no yq on PATH, every flag reads as 0; then yq arrives and the script reads again
        body = "PATH=/nonexistent load_profile_flags; " + self.show
        out = self.sh(body, "extras: true\nui_indexer: true\nfloorplan: true\nshell_theme: true\nskip: [memory]\n")
        self.assertEqual(out.strip(), "C= O= M=1 P= Y= H= X=1 U=1 L=1 S=1 F=0 T=0")

    def test_claude_skills_off_drops_the_link_for_claude_only_and_full_ignores_it(self):
        link = self.dir / "pdf"
        own = self.dir / "own"
        own.mkdir()
        body = ("load_profile_flags; for c in claude codex; do for s in pdf spec; do "
                f"claude_skill_off $c $s '{link}' && echo $c-$s; done; done; claude_skill_off claude pdf '{own}'; true")
        profile = "claude_skills_off: [pdf]\n"
        link.symlink_to(own)
        self.assertEqual(self.sh(body, profile, {"AIOS_FULL": "1"}), "")
        self.assertEqual(self.sh(body, ""), "")
        self.assertTrue(link.is_symlink())
        self.assertEqual(self.sh(body, profile), "claude-pdf\n")
        self.assertFalse(link.is_symlink())
        self.assertTrue(own.is_dir(), "a real folder is the user's: never removed")

    def test_claude_skills_off_applies_on_the_second_read_once_yq_is_there(self):
        body = "PATH=/nonexistent load_profile_flags; load_profile_flags; echo $CLAUDE_SKILLS_OFF"
        self.assertEqual(self.sh(body, "claude_skills_off: [pdf]\n"), "pdf\n")

    def test_every_skill_link_step_honours_claude_skills_off(self):
        text = SCRIPT.read_text(encoding="utf-8")
        self.assertEqual(text.count('ln -sfn "$skill_dir" "$cli_dir/$name"'),
                         text.count('claude_skill_off "$client_id" "$name" "$cli_dir/$name" && continue'))

    def test_an_unknown_skip_entry_is_reported(self):
        out = self.sh(self.show + " 2>&1", "skip: [memroy]\n")
        self.assertIn("unknown entry 'memroy'", out)

    def test_full_and_yes_flags_parse_and_an_unknown_flag_fails(self):
        p = subprocess.run(["bash", str(SCRIPT), "--nope"], capture_output=True, text=True, timeout=30)
        self.assertEqual(p.returncode, 2)
        self.assertIn("unknown option --nope", p.stderr)
        p = subprocess.run(["bash", str(SCRIPT), "--help"], capture_output=True, text=True, timeout=30)
        self.assertEqual(p.returncode, 0)
        self.assertIn("--full", p.stdout)


class WindowsInstallerSelectionTests(unittest.TestCase):
    """install-windows.ps1 reads the same keys (no pwsh on every machine: check the source)."""

    def test_reads_skip_exclude_and_full(self):
        text = (ROOT / "setup/install-windows.ps1").read_text(encoding="utf-8-sig")
        for needle in ("'^(--full|-Full)$'", ".skip // [] | .[]", ".exclude // [] | .[]",
                       "Where-Object { $ExcludedPackages -notcontains $_ }", 'memory = @("SKIP_MEMORY")'):
            self.assertIn(needle, text)

    def test_both_skill_link_steps_honour_claude_skills_off(self):
        text = (ROOT / "setup/install-windows.ps1").read_text(encoding="utf-8-sig")
        self.assertIn(".claude_skills_off // [] | .[]", text)
        self.assertEqual(text.count("if (Test-ClaudeSkillOff $cliDir $skillDir.Name) { continue }"), 2)

    def test_liteparse_exclude_matches_bare_name_and_pin_and_never_aborts(self):
        text = (ROOT / "setup/install-windows.ps1").read_text(encoding="utf-8-sig")
        self.assertIn('$LiteparseExcluded = ($ExcludedPackages -contains "liteparse") -or ($ExcludedPackages -contains $LiteparsePin)', text)
        step = text[text.index("# ─── 7h. Local OCR"):text.index("# ─── 7f. Floorplan")]
        self.assertIn("$LiteparseExcluded", step)
        # native stderr under $ErrorActionPreference = "Stop" would abort the whole install
        self.assertIn('$ErrorActionPreference = "Continue"', step)
        self.assertIn("finally { $ErrorActionPreference = $prevEap }", step)

    def test_ui_indexer_is_wired_before_the_mcp_step(self):
        text = (ROOT / "setup/install-windows.ps1").read_text(encoding="utf-8-sig")
        for needle in ('"UI_INDEXER", "ui_indexer"', '$env:UI_INDEXER = "1" }', "6b. ui-indexador", 'run ui-start'):
            self.assertIn(needle, text)
        # the MCP generators only register ui-indexador while its service answers, so it must be up first
        self.assertLess(text.index("6b. ui-indexador ("), text.index("Log \"7. Configuring MCP servers"))


@unittest.skipIf(os.name == "nt" or not shutil.which("yq"), "macOS/Linux shell script; needs yq")
class VerifyClaudeSkillsOffTests(unittest.TestCase):
    """verify.sh in a throwaway HOME, up to and including section 4 (the later ones do not read this key)."""

    def verify(self, profile=None, plugin=False):
        home = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, home, True)
        skills = home / ".claude/skills"
        skills.mkdir(parents=True)
        for src in (ROOT / "ai-config/skills").iterdir():
            if (src / "SKILL.md").is_file() and src.name != "brainstorming":
                (skills / src.name).symlink_to(src)
        if plugin:
            d = home / ".claude/plugins/cache/market/superpowers/5.0.0/skills/brainstorming"
            d.mkdir(parents=True)
            (d / "SKILL.md").write_text("x", encoding="utf-8")
        # verify.sh asks each CLI for its plugins; the real Hermes installs 400 MB into a new HOME and outlives the cleanup
        fake = home / "bin"
        fake.mkdir()
        for cli in ("claude", "codex", "gemini", "hermes"):
            (fake / cli).write_text("#!/bin/sh\n", encoding="utf-8")
            (fake / cli).chmod(0o755)
        path = home / "install.yaml"
        if profile is not None:
            path.write_text(profile, encoding="utf-8")
        text = (ROOT / "setup/verify.sh").read_text(encoding="utf-8")
        here = '$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)'
        self.assertIn(here, text)
        part = text[:text.index("# ─── 5. MCP servers")].replace(here, str(ROOT / "setup"))
        # failed checks go to stderr
        out = subprocess.run(["bash", "-c", part], stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, timeout=120,
                             env={**os.environ, "HOME": str(home), "PATH": f"{fake}{os.pathsep}{os.environ['PATH']}",
                                  "AIOS_INSTALL_PROFILE": str(path)}).stdout
        self.assertFalse((home / ".hermes").exists(), "a real CLI ran in the throwaway HOME")
        return out

    def claude_line(self, out):
        return next(line for line in out.splitlines() if "[claude] ~/.claude/skills" in line)

    def test_without_a_profile_the_run_reaches_the_end_and_reports_the_missing_skill(self):
        out = self.verify()
        self.assertIn(" brainstorming ", self.claude_line(out).replace(":", " ") + " ")
        self.assertIn("Only 13/14 superpowers", out)

    def test_an_off_skill_a_plugin_ships_is_neither_missing_nor_a_lost_superpower(self):
        out = self.verify("claude_skills_off: [brainstorming]\n", plugin=True)
        self.assertNotIn("brainstorming", self.claude_line(out))
        self.assertIn("14/14 superpowers skills OK", out)


if __name__ == "__main__":
    unittest.main()
