"""setup/package-age.py: sets the 7-day wait once, and never changes a value or a line the user already has."""

import importlib.util
import tempfile
import unittest
from pathlib import Path

SCRIPT = Path(__file__).resolve().parents[1] / "package-age.py"
spec = importlib.util.spec_from_file_location("package_age", SCRIPT)
age = importlib.util.module_from_spec(spec)
spec.loader.exec_module(age)

ROOT = SCRIPT.parent.parent


class TomlTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.file = Path(tmp.name) / "conf" / "x.toml"

    def put(self, check=False, probe=None):
        return age.toml("uv", self.file, "pip", "exclude-newer", '"7 days"', probe, check)

    def text(self):
        return self.file.read_text(encoding="utf-8")

    def write(self, text):
        self.file.parent.mkdir(parents=True, exist_ok=True)
        self.file.write_text(text, encoding="utf-8")

    def test_creates_the_file_and_a_second_run_changes_nothing(self):
        self.assertTrue(self.put()[0])
        first = self.text()
        self.assertEqual(first, '[pip]\nexclude-newer = "7 days"\n')
        self.assertTrue(self.put()[0])
        self.assertEqual(self.text(), first)

    def test_check_never_writes(self):
        self.assertFalse(self.put(check=True)[0])
        self.assertFalse(self.file.exists())

    def test_keeps_a_value_the_user_set(self):
        self.write('[pip]\nexclude-newer = "1 day"\n')
        self.assertTrue(self.put()[0])
        self.assertEqual(self.text(), '[pip]\nexclude-newer = "1 day"\n')

    def test_joins_an_existing_section_and_keeps_the_rest(self):
        self.write('native-tls = true\n\n[pip]\nstrict = true\n\n[[index]]\nurl = "https://x"\n')
        self.put()
        self.assertEqual(self.text(), 'native-tls = true\n\n[pip]\nexclude-newer = "7 days"\nstrict = true\n\n[[index]]\nurl = "https://x"\n')

    def test_a_new_section_goes_after_the_users_lines(self):
        self.write("native-tls = true\n")
        self.put()
        self.assertEqual(self.text(), 'native-tls = true\n\n[pip]\nexclude-newer = "7 days"\n')

    def test_a_rejected_setting_is_undone(self):
        real, age.run = age.run, lambda *cmd: (2, "could not parse")
        self.addCleanup(setattr, age, "run", real)
        self.write("native-tls = true\n")
        self.assertFalse(self.put(probe=["uv"])[0])
        self.assertEqual(self.text(), "native-tls = true\n")


class CliTests(unittest.TestCase):
    def answer(self, *replies):
        calls, replies = [], list(replies)
        real, age.run = age.run, lambda *cmd: (calls.append(cmd), replies.pop(0))[1]
        self.addCleanup(setattr, age, "run", real)
        return calls

    def test_sets_only_what_is_unset(self):
        calls = self.answer((0, "undefined"), (0, ""))
        self.assertTrue(age.cli("pnpm", ["pnpm", "get"], ["pnpm", "set", "10080"], False)[0])
        self.assertEqual(calls, [("pnpm", "get"), ("pnpm", "set", "10080")])

    def test_keeps_the_users_value_and_skips_a_missing_tool(self):
        calls = self.answer((0, "1440"), (None, ""))
        self.assertEqual(age.cli("pnpm", ["get"], ["set"], False), (True, "pnpm: 1440"))
        self.assertEqual(age.cli("npm", ["get"], ["set"], False), (True, "npm: not installed"))
        self.assertEqual(calls, [("get",), ("get",)])


class WiringTests(unittest.TestCase):
    def test_both_installers_and_both_verifiers_run_it(self):
        for name in ("install-mac.sh", "install-windows.ps1", "verify.sh", "verify-windows.ps1"):
            self.assertIn("package-age.py", (ROOT / "setup" / name).read_text(encoding="utf-8-sig"), name)


if __name__ == "__main__":
    unittest.main()
