"""The vendored diagram-design skill wears the AI-OS brand, everywhere, and stays readable."""
import importlib.util
import re
import subprocess
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
SKILL = ROOT / "ai-config/skills/diagram-design"
spec = importlib.util.spec_from_file_location("refresh", ROOT / "setup/refresh-diagram-design.py")
refresh = importlib.util.module_from_spec(spec)
spec.loader.exec_module(refresh)


def luminance(colour):
    channels = [int(colour[i:i + 2], 16) / 255 for i in (1, 3, 5)]
    r, g, b = (c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4 for c in channels)
    return 0.2126 * r + 0.7152 * g + 0.0722 * b


def contrast(a, b):
    low, high = sorted((luminance(a), luminance(b)))
    return (high + 0.05) / (low + 0.05)


class SkinTest(unittest.TestCase):
    def test_no_upstream_colour_or_font_is_left(self):
        old = re.compile("|".join(re.escape(c) for c in [*refresh.COLOURS, refresh.SILVER]) + r"|\bGeist\b", re.I)
        left = []
        for path in SKILL.rglob("*"):
            name = path.relative_to(SKILL).as_posix()
            if not path.is_file() or name.startswith("references/presets/") or "terminal" in name:
                continue
            if path.suffix in {".md", ".html", ".py"} and name not in refresh.LICENCES.values():
                text = path.read_text(encoding="utf-8")
                left += [f"{name}: {m[0]}" for m in old.finditer(text) if not self.allowed(name, text, m)]
        self.assertEqual(left, [])

    @staticmethod
    def allowed(name, text, match):
        line = text[text.rfind("\n", 0, match.start()) + 1:text.find("\n", match.end())]
        # The terminal variant and the presets are skins of their own, and are described in these files.
        return "terminal-" in line or "`blueprint`" in line

    def test_text_colours_are_readable_in_both_registers(self):
        guide = (SKILL / "references/style-guide.md").read_text(encoding="utf-8")
        rows = {m[1]: (m[2], m[3]) for m in re.finditer(
            r"^\| `([a-z0-9-]+)` \|(?:[^|#]*\|)? `(#[0-9a-f]{6})`[^|]*\| `(#[0-9a-f]{6})`", guide, re.M)}
        for role in ("ink", "muted", "soft", "accent", "link", *(f"series-{n}" for n in range(1, 6))):
            for register in (0, 1):
                with self.subTest(role=role, register=("light", "dark")[register]):
                    least = 3 if role.startswith("series") else 4.5
                    self.assertGreaterEqual(contrast(rows[role][register], rows["paper"][register]), least)

    def test_brand_gate_never_asks_or_writes_into_the_shared_copy(self):
        text = (SKILL / "SKILL.md").read_text(encoding="utf-8")
        self.assertIn("## 0. Brand resolution (AI-OS)", text)
        self.assertNotIn("pause and ask the user", text)
        self.assertFalse(any((SKILL / name).exists() for name in refresh.DROPPED))

    def test_templates_pass_the_skills_own_checks(self):
        for template in ("template.html", "template-dark.html", "example-architecture-dark.html", "example-heatmap.html"):
            for script in ("self_check.py", "verify_geometry.py"):
                with self.subTest(template=template, script=script):
                    run = subprocess.run([sys.executable, "-B", str(SKILL / "scripts" / script),
                                          str(SKILL / "assets" / template)], capture_output=True, text=True)
                    self.assertEqual(run.returncode, 0, run.stdout + run.stderr)


if __name__ == "__main__":
    unittest.main()
