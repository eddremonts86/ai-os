"""The 18 vendored UI stress/review/craft skills keep their provenance, valid frontmatter and a place in the flow."""

import re
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
SKILLS = ROOT / "ai-config" / "skills"
NAMES = [
    "break-ui", "jk-break", "jk-state-machine", "animation-performance", "review-animations", "learn-taste",
    "gestures", "mobile-native", "better-accessibility", "better-colors", "better-typography", "better-layout",
    "better-writing", "better-ui", "better-motion", "better-interface", "interface-review", "landing-page-design",
]


def frontmatter(name):
    text = (SKILLS / name / "SKILL.md").read_text(encoding="utf-8")
    block = re.match(r"---\n(.*?)\n---\n", text, re.S).group(1)
    return dict(re.findall(r"^([\w-]+): (.*)$", block, re.M))


class VendoredUiSkillsTests(unittest.TestCase):
    def test_frontmatter_name_matches_the_folder_and_description_fits(self):
        for n in NAMES:
            fm = frontmatter(n)
            self.assertEqual(fm["name"], n)
            self.assertLessEqual(len(fm["description"]), 350, n)

    def test_each_has_pinned_provenance_and_the_mit_licence(self):
        for n in NAMES:
            self.assertRegex((SKILLS / n / "VENDORED_FROM.md").read_text(encoding="utf-8"), r"Commit \| `[0-9a-f]{40}`", n)
            self.assertIn("MIT License", (SKILLS / n / "LICENSE-UPSTREAM.md").read_text(encoding="utf-8"), n)

    def test_manual_only_skills_stay_manual(self):
        for n in ("learn-taste", "jk-break", "jk-state-machine", "interface-review", "review-animations"):
            self.assertEqual(frontmatter(n).get("disable-model-invocation"), "true", n)

    def test_the_rules_give_every_skill_a_slot(self):
        rules = (ROOT / "rules" / "always_do.md").read_text(encoding="utf-8")
        for n in NAMES:
            self.assertIn(f"`{n}`", rules, n)

    def test_the_landing_and_learn_taste_limits_are_kept(self):
        for n in ("landing-page-design", "learn-taste"):
            self.assertIn("AI-OS limits", (SKILLS / n / "SKILL.md").read_text(encoding="utf-8"), n)


if __name__ == "__main__":
    unittest.main()
