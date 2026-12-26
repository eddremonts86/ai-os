"""setup/ai-os-skills.py: the catalogue stays inside its budget and the routing bank stays valid."""

import contextlib
import importlib.util
import io
import json
import tempfile
import unittest
from unittest import mock
from pathlib import Path

SCRIPT = Path(__file__).resolve().parents[1] / "ai-os-skills.py"
spec = importlib.util.spec_from_file_location("ai_os_skills", SCRIPT)
sk = importlib.util.module_from_spec(spec)
spec.loader.exec_module(sk)


class SkillsTests(unittest.TestCase):
    def test_no_description_over_the_hard_cap(self):
        too_long = [(s["dir"], len(s["description"])) for s in sk.load() if len(s["description"]) > sk.HARD_MAX]
        self.assertEqual(too_long, [], "trim to <= 350 chars; keep the old text in the body")

    def test_every_skill_has_a_description(self):
        self.assertEqual([s["dir"] for s in sk.load() if not s["description"]], [])

    def test_bank_expects_only_linked_skills_and_stays_above_the_alarm(self):
        import json
        known = {s["dir"] for s in sk.load()}
        entries = json.loads(sk.BANK.read_text(encoding="utf-8"))
        self.assertGreaterEqual(len(entries), 30)
        self.assertEqual(sorted({e for x in entries for e in x["expect"]} - known), [])
        hits = sum(1 for x in entries if any(e in sk.route(x["prompt"]) for e in x["expect"]))
        self.assertGreaterEqual(hits / len(entries), 0.7)

    def test_route_finds_an_obvious_skill(self):
        self.assertIn("coolify-deploy", sk.route("deploy this docker compose app to Coolify and sync the env vars"))

    def test_words_drops_stopwords_and_short_tokens(self):
        self.assertEqual(sk.words("Use the API to be fast"), ["api", "fast"])


class TrimTests(unittest.TestCase):
    def test_name_only_spares_used_named_and_kept_skills(self):
        skills = [{"dir": d, "name": n} for d, n in [("a", "a"), ("b", "b"), ("c", "c"), ("d-dir", "d"), ("e", "e")]]
        self.assertEqual(sk.name_only(skills, {"a": {}}, "Load `b` first, then `/d`. The word e is not a reference.", ["c"]), ["e"])

    def run_trim(self, home, *args):
        out = io.StringIO()
        with mock.patch.object(sk.Path, "home", return_value=home), contextlib.redirect_stdout(out):
            return sk.trim(*args), out.getvalue()

    def test_trim_writes_once_backs_up_and_keeps_the_users_entries(self):
        with tempfile.TemporaryDirectory() as tmp:
            home = Path(tmp)
            (home / ".claude").mkdir()
            settings = home / ".claude" / "settings.json"
            mine = {"theme": "dark", "skillOverrides": {"golang-testing": "off", "x-api": "on"}}
            settings.write_text(json.dumps(mine), encoding="utf-8")
            self.assertEqual(self.run_trim(home, True, [])[0], 1)  # no usage recorded: refuse to guess
            (home / ".claude.json").write_text(json.dumps({"skillUsage": {"fastmcp": {"usageCount": 1}}}), encoding="utf-8")
            self.run_trim(home, False, [])
            self.assertEqual(json.loads(settings.read_text(encoding="utf-8")), mine)  # the preview writes nothing
            self.assertEqual(self.run_trim(home, True, ["wizard"])[0], 0)
            after = settings.read_text(encoding="utf-8")
            got = json.loads(after)
            self.assertEqual(got["theme"], "dark")
            self.assertEqual((got["skillOverrides"]["golang-testing"], got["skillOverrides"]["x-api"]), ("off", "on"))
            self.assertEqual(got["skillOverrides"]["antfu-pinia"], "name-only")
            for spared in ("fastmcp", "wizard", "using-superpowers", "aios-ui-design"):  # used, kept, named, hidden
                self.assertNotIn(spared, got["skillOverrides"])
            self.assertEqual(len(list((home / ".claude").glob("settings.json.bak-*"))), 1)
            self.run_trim(home, True, ["wizard"])
            self.assertEqual(settings.read_text(encoding="utf-8"), after)


if __name__ == "__main__":
    unittest.main()
