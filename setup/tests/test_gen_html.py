"""gen-html promises one self-contained file: the template and its checker have to keep that true."""
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

SKILL = Path(__file__).resolve().parents[2] / "ai-config" / "skills" / "gen-html"


def check(html):
    with tempfile.TemporaryDirectory() as tmp:
        page = Path(tmp) / "page.html"
        page.write_text(html, encoding="utf-8")
        return subprocess.run([sys.executable, str(SKILL / "scripts" / "check.py"), str(page)],
                              capture_output=True, text=True)


def filled_template():
    html = (SKILL / "assets" / "base.html").read_text(encoding="utf-8")
    for name in ("TITLE", "TYPE", "SUBTITLE", "DATE"):
        html = html.replace("{{%s}}" % name, "x")
    return html


class GenHtmlTest(unittest.TestCase):
    def test_filled_template_passes(self):
        r = check(filled_template())
        self.assertEqual(r.returncode, 0, r.stdout)

    def test_outside_resources_fail(self):
        for extra in ('<script src="https://cdn.example/a.js"></script>',
                      '<link rel="stylesheet" href="a.css">',
                      '<style>@import "https://fonts.example/a.css";</style>',
                      '<div style="background: url(a.png)"></div>',
                      '<img src="a.png">'):
            with self.subTest(extra=extra):
                r = check(filled_template().replace("</body>", extra + "</body>"))
                self.assertEqual(r.returncode, 1, r.stdout)

    def test_links_and_data_uris_pass(self):
        extra = '<a href="https://example.com">x</a><img src="data:image/gif;base64,R0lGOD">'
        r = check(filled_template().replace("</body>", extra + "</body>"))
        self.assertEqual(r.returncode, 0, r.stdout)

    def test_unfilled_template_fails(self):
        r = check((SKILL / "assets" / "base.html").read_text(encoding="utf-8"))
        self.assertEqual(r.returncode, 1)


if __name__ == "__main__":
    unittest.main()
