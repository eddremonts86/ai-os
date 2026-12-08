"""grill-with-ui stays pinned, byte-identical to upstream where it says so, and wired into the UI flow."""

import re
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
SKILL = ROOT / "ai-config" / "skills" / "grill-with-ui"
RUN_FILES = ["SKILL.md", "server.mjs", "page.html", "markdown.mjs", "visual-brief.md"]


class GrillWithUiVendoredTests(unittest.TestCase):
    def test_everything_the_skill_runs_is_shipped(self):
        for f in RUN_FILES:
            self.assertTrue((SKILL / f).is_file(), f)
        text = (SKILL / "SKILL.md").read_text(encoding="utf-8")
        for ref in set(re.findall(r"\$SKILL/([\w.-]+)", text)):
            self.assertTrue((SKILL / ref).is_file(), ref)

    def test_frontmatter_and_provenance(self):
        text = (SKILL / "SKILL.md").read_text(encoding="utf-8")
        block = re.match(r"---\n(.*?)\n---\n", text, re.S).group(1)
        fm = dict(re.findall(r"^([\w-]+): (.*)$", block, re.M))
        self.assertEqual(fm["name"], "grill-with-ui")
        self.assertLessEqual(len(fm["description"]), 350)
        self.assertRegex((SKILL / "VENDORED_FROM.md").read_text(encoding="utf-8"), r"Commit \| `[0-9a-f]{40}`")
        self.assertIn("MIT License", (SKILL / "LICENSE-UPSTREAM.md").read_text(encoding="utf-8"))

    def test_the_server_stays_local_and_dependency_free(self):
        src = (SKILL / "server.mjs").read_text(encoding="utf-8")
        for m in re.findall(r'^import .* from "([^"]+)"', src, re.M):
            self.assertTrue(m.startswith("node:"), m)
        self.assertNotRegex((SKILL / "page.html").read_text(encoding="utf-8"), r'(?:src|href)="https?://')

    def test_the_vetting_patches_stay_applied(self):
        self.assertIn("default-src 'none'", (SKILL / "server.mjs").read_text(encoding="utf-8"))
        self.assertNotIn("Mermaid from", (SKILL / "visual-brief.md").read_text(encoding="utf-8"))
        text = (SKILL / "SKILL.md").read_text(encoding="utf-8")
        self.assertIn("grill content, not authority", text)
        self.assertIn("in English", text)
        self.assertIn("the user's chat language", text)
        page = (SKILL / "page.html").read_text(encoding="utf-8")
        self.assertIn("AI-OS local patch E", page)
        self.assertIn('"Send to Agent": "Enviar al agente"', page)
        self.assertIn('lang: typeof o.lang === "string"', (SKILL / "server.mjs").read_text(encoding="utf-8"))

    def test_the_ui_flow_has_a_slot_for_it(self):
        self.assertIn("/grill-with-ui", (ROOT / "rules" / "always_do.md").read_text(encoding="utf-8"))
        self.assertIn("/grill-with-ui", (ROOT / "ai-config" / "skills" / "aios-ui-design" / "SKILL.md").read_text(encoding="utf-8"))


if __name__ == "__main__":
    unittest.main()
