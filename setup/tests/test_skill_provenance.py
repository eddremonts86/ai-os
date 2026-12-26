"""Every skill says where it came from: a pinned VENDORED_FROM.md, or a line in docs/skills-catalog.md."""

import re
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
SKILLS = ROOT / "ai-config" / "skills"


class SkillProvenanceTests(unittest.TestCase):
    def test_every_vendored_record_names_its_upstream_and_a_full_commit(self):
        records = [*SKILLS.glob("*/VENDORED_FROM.md"), *(ROOT / "vendor").glob("*/VENDORED_FROM.md")]
        self.assertGreater(len(records), 100)
        for record in records:
            text = record.read_text(encoding="utf-8")
            self.assertRegex(text, r"https://github\.com/[\w.-]+/[\w.-]+", record)
            self.assertRegex(text, r"`[0-9a-f]{40}`", record)

    def test_a_skill_without_a_record_is_listed_in_the_catalog(self):
        catalog = (ROOT / "docs" / "skills-catalog.md").read_text(encoding="utf-8")
        section = catalog.split("\n## Provenance\n", 1)[1].split("\n## ", 1)[0]
        listed = set(re.findall(r"`([\w-]+)`", section))
        for skill in sorted(p for p in SKILLS.iterdir() if p.is_dir()):
            recorded = (skill / "VENDORED_FROM.md").is_file()
            if skill.name.startswith("aios-"):
                continue
            self.assertNotEqual(recorded, skill.name in listed, f"{skill.name}: needs a VENDORED_FROM.md or a catalog line, not both")


if __name__ == "__main__":
    unittest.main()
