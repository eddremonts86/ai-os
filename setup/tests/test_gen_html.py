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

    def test_embed_inlines_a_figure(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "a.svg").write_text('<?xml version="1.0"?>\n<svg xmlns="http://www.w3.org/2000/svg" '
                                        'width="960" height="480" viewBox="0 0 960 480"><rect width="8"/></svg>',
                                        encoding="utf-8")
            page = root / "page.html"
            page.write_text(filled_template().replace("</main>", "<!-- figure: a.svg | A < B --></main>"),
                            encoding="utf-8")
            r = subprocess.run([sys.executable, str(SKILL / "scripts" / "embed.py"), str(page)],
                               capture_output=True, text=True)
            self.assertEqual(r.returncode, 0, r.stdout)
            out = page.read_text(encoding="utf-8")
            self.assertIn('viewBox="0 0 960 480"><rect width="8"/>', out)
            self.assertIn("src: url(data:font/woff2;base64,", out)
            self.assertNotIn('width="960"', out)
            self.assertIn("A &lt; B</figcaption>", out)
            self.assertEqual(check(out).returncode, 0)

    def test_embed_adds_the_dark_variant(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            for name in ("a.svg", "a-dark.svg"):
                (root / name).write_text('<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 8 8"/>',
                                         encoding="utf-8")
            page = root / "page.html"
            page.write_text("<!-- figure: a.svg -->", encoding="utf-8")
            r = subprocess.run([sys.executable, str(SKILL / "scripts" / "embed.py"), str(page)],
                               capture_output=True, text=True)
            self.assertEqual(r.returncode, 0, r.stdout)
            self.assertIn('class="on-light"', page.read_text(encoding="utf-8"))
            self.assertIn('class="on-dark"', page.read_text(encoding="utf-8"))


if __name__ == "__main__":
    unittest.main()
