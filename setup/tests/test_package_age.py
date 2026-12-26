"""setup/package-age.py: sets the 7-day wait once, and never changes or breaks what the user already has."""

import importlib.util
import os
import tempfile
import unittest
from pathlib import Path
from unittest import mock

SCRIPT = Path(__file__).resolve().parents[1] / "package-age.py"
spec = importlib.util.spec_from_file_location("package_age", SCRIPT)
age = importlib.util.module_from_spec(spec)
spec.loader.exec_module(age)


class Case(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.home = Path(tmp.name)
        self.file = self.home / "conf" / "x.toml"
        for p in (mock.patch.object(age, "HOME", self.home), mock.patch.dict(os.environ, {"APPDATA": str(self.home / ".config")})):
            p.start()
            self.addCleanup(p.stop)
        for v in ("XDG_CONFIG_HOME", "UV_INDEX", "UV_DEFAULT_INDEX", "UV_INDEX_URL", "UV_EXTRA_INDEX_URL"):
            os.environ.pop(v, None)

    def write(self, data, path=None):
        path = path or self.file
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(data)

    def answers(self, table):
        """Fake the tools: the first key found in the command line gives the (exit code, output)."""
        def fake(*cmd):
            line = " ".join(cmd)
            return next((v for k, v in table.items() if k in line), (0, ""))
        p = mock.patch.object(age, "run", fake)
        p.start()
        self.addCleanup(p.stop)


class TomlTests(Case):
    def put(self, check=False):
        return age.toml(self.file, "install", "minimumReleaseAge", 604800, check)

    def test_creates_the_file_and_a_second_run_changes_nothing(self):
        self.assertTrue(self.put()[0])
        first = self.file.read_bytes()
        self.assertEqual(first, b"[install]\nminimumReleaseAge = 604800\n")
        self.assertTrue(self.put()[0])
        self.assertEqual(self.file.read_bytes(), first)

    def test_check_never_writes(self):
        self.assertFalse(self.put(check=True)[0])
        self.assertFalse(self.file.exists())

    def test_adds_one_line_and_keeps_every_other_byte(self):
        line = b"minimumReleaseAge = 604800"
        for before, after in [
            (b"smol = true\r\n\r\n[install] # mine\r\nexact = true\r\n", b"smol = true\r\n\r\n[install] # mine\r\n" + line + b"\r\nexact = true\r\n"),
            (b"[install]", b"[install]\n" + line),
            (b"smol = true", b"smol = true\n\n[install]\n" + line + b"\n"),
            (b'[install.scopes]\na = "b"\n', None),  # [install] after its own sub-table: left alone
        ]:
            with self.subTest(before):
                self.write(before)
                self.assertEqual(self.put()[0], after is not None)
                self.assertEqual(self.file.read_bytes(), after or before)

    def test_a_users_value_in_either_form_is_kept(self):
        for before in (b"[install]\nminimumReleaseAge = 100\n", b"install.minimumReleaseAge = 100\n"):
            self.write(before)
            self.assertEqual(self.put(), (True, "100"))
            self.assertEqual(self.file.read_bytes(), before)

    def test_a_file_it_cannot_extend_safely_is_left_alone_and_not_reported_as_set(self):
        for before in (b"install = { exact = true }\n", b"install.exact = true\n", b"[ install ]\nexact = true\n",
                       b"\xef\xbb\xbf[install]\nexact = true\n", "[install]\n".encode("utf-16"), b"# caf\xe9\n"):
            with self.subTest(before):
                self.write(before)
                self.assertFalse(self.put()[0])
                self.assertEqual(self.file.read_bytes(), before)
                self.assertFalse(self.put(check=True)[0])


class ToolTests(Case):
    def test_npm_line_is_appended_so_comments_survive(self):
        rc = self.home / ".npmrc"
        self.write(b"# mine\n//r/:_authToken=${T}", rc)
        self.answers({"--version": (0, "11.20.0"), "min-release-age": (0, "null"), "userconfig": (0, str(rc))})
        self.assertTrue(age.npm(False)[0])
        self.assertEqual(rc.read_bytes(), b"# mine\n//r/:_authToken=${T}\nmin-release-age=7\n")

    def test_versions_that_ignore_the_setting_are_not_reported_as_protected(self):
        for job, version in ((age.npm, "11.9.0"), (age.pnpm, "10.15.0"), (age.bun, "1.2.0")):
            self.answers({"--version": (0, version), "config get": (0, "7")})
            self.assertFalse(job(False)[0], version)
        self.assertEqual(list(self.home.iterdir()), [])

    def test_pnpm_keeps_the_users_value_and_a_missing_tool_is_fine(self):
        self.answers({"--version": (0, "12.21.0"), "config get": (0, "1440")})
        self.assertEqual(age.pnpm(False), (True, "1440"))
        self.answers({"": (None, "")})
        self.assertEqual((age.npm(False), age.pnpm(False)), ((True, "not installed"),) * 2)

    def test_uv_is_undone_byte_for_byte_when_it_rejects_the_setting(self):
        self.answers({"uv": (2, "error\nunknown field")})
        path = self.home / ".config" / "uv" / "uv.toml"
        self.assertFalse(age.uv_pip(False)[0])
        self.assertFalse(path.exists())
        for before in (b"", b"native-tls = true\r\n"):
            self.write(before, path)
            self.assertFalse(age.uv_pip(False)[0])
            self.assertEqual(path.read_bytes(), before)

    def test_uv_with_a_custom_index_is_skipped(self):
        path = self.home / ".config" / "uv" / "uv.toml"
        self.write(b'[[index]]\nurl = "https://x"\n', path)
        self.assertIn("skipped", age.uv_pip(False)[1])
        self.assertEqual(path.read_bytes(), b'[[index]]\nurl = "https://x"\n')


class WiringTests(unittest.TestCase):
    def test_both_installers_and_both_verifiers_run_it(self):
        for name in ("install-mac.sh", "install-windows.ps1", "verify.sh", "verify-windows.ps1"):
            self.assertIn("package-age.py", (SCRIPT.parent / name).read_text(encoding="utf-8-sig"), name)


if __name__ == "__main__":
    unittest.main()
