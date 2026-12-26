"""gen-html promises one self-contained file: the template and its checker have to keep that true."""
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

SKILL = Path(__file__).resolve().parents[2] / "ai-config" / "skills" / "gen-html"
sys.path.insert(0, str(SKILL / "scripts"))
import figures  # noqa: E402


def texts(svg, css):
    return re.findall(rf'<text class="{css}[^"]*" x="([\d.]+)"[^>]*>([^<]*)</text>', svg)


def check(html):
    with tempfile.TemporaryDirectory() as tmp:
        page = Path(tmp) / "page.html"
        page.write_text(html, encoding="utf-8")
        return subprocess.run([sys.executable, str(SKILL / "scripts" / "check.py"), str(page)],
                              capture_output=True, text=True)


def embed(files, body):
    """Run embed.py on a page with `body`; returns (process, page text afterwards)."""
    with tempfile.TemporaryDirectory() as tmp:
        root = Path(tmp)
        for name, text in files.items():
            (root / name).write_text(text if isinstance(text, str) else json.dumps(text), encoding="utf-8")
        page = root / "page.html"
        page.write_text(filled_template().replace("</main>", body + "</main>"), encoding="utf-8")
        r = subprocess.run([sys.executable, str(SKILL / "scripts" / "embed.py"), str(page)], capture_output=True,
                           text=True, encoding="utf-8", env={**os.environ, "PYTHONIOENCODING": "utf-8"})
        return r, page.read_text(encoding="utf-8")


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
                      '<img src="a.png">',
                      '<script type="module">import "https://cdn.example/a.js"</script>',
                      '<script type="module">import"./a.js"</script>',
                      '<script>new Worker("w.js")</script>',
                      '<script>new EventSource("/events")</script>',
                      '<script>x.open("GET", "data.json")</script>',
                      '<svg><filter><feImage href="a.png"/></filter></svg>'):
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
                                        'width="960" height="480" viewBox="0 0 960 480"><rect width="8"/></svg>')
            page = root / "page.html"
            page.write_text(filled_template().replace("</main>", "<!-- figure: a.svg | A < B --></main>"), encoding="utf-8")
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
                (root / name).write_text('<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 8 8"/>')
            page = root / "page.html"
            page.write_text("<!-- figure: a.svg -->")
            r = subprocess.run([sys.executable, str(SKILL / "scripts" / "embed.py"), str(page)],
                               capture_output=True, text=True)
            self.assertEqual(r.returncode, 0, r.stdout)
            self.assertIn('class="on-light"', page.read_text(encoding="utf-8"))
            self.assertIn('class="on-dark"', page.read_text(encoding="utf-8"))

    def test_charts_are_drawn_without_colours(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "v.json").write_text('{"type": "bar", "labels": ["<a>", "b"], "values": [3, 5]}')
            (root / "f.json").write_text('{"type": "flow", "columns": [[{"id": "a", "title": "A"}], '
                                         '[{"id": "b", "title": "B"}]], "edges": [["a", "b", "x"]]}')
            page = root / "page.html"
            page.write_text(filled_template().replace("</main>", "<!-- chart: v.json --><!-- chart: f.json --></main>"), encoding="utf-8")
            r = subprocess.run([sys.executable, str(SKILL / "scripts" / "embed.py"), str(page)],
                               capture_output=True, text=True)
            self.assertEqual(r.returncode, 0, r.stdout)
            out = page.read_text(encoding="utf-8")
            self.assertEqual(out.count('<figure class="plot">'), 2)
            self.assertIn("&lt;a&gt;", out)
            drawn = out[out.index('<figure class="plot">'):out.rindex("</figure>")]
            self.assertNotRegex(drawn, r'(fill|stroke)="#')
            self.assertEqual(check(out).returncode, 0)

    def test_bad_chart_specs_fail(self):
        for spec in ('{"type": "pie"}', '{"type": "bar", "labels": ["a"], "values": [1, 2]}',
                     '{"type": "bar", "labels": ["a"], "values": [1], "highlight": 3}',
                     '{"type": "flow", "columns": [[{"id": "a"}]], "edges": [["a", "z"]]}'):
            with self.subTest(spec=spec), tempfile.TemporaryDirectory() as tmp:
                root = Path(tmp)
                (root / "v.json").write_text(spec)
                page = root / "page.html"
                page.write_text("<!-- chart: v.json -->")
                r = subprocess.run([sys.executable, str(SKILL / "scripts" / "embed.py"), str(page)],
                                   capture_output=True, text=True)
                self.assertEqual(r.returncode, 1, r.stdout + r.stderr)

    def test_chart_numbers_are_not_rounded(self):
        svg = figures.draw({"type": "bar", "labels": ["a", "b", "c"], "values": [0.04, 0.25, 0.1 + 0.2], "average": True}, "n")
        self.assertIn('data-tip="a: 0.04"', svg)
        self.assertIn('data-tip="b: 0.25"', svg)
        self.assertEqual(texts(svg, "value")[0][1], "0.3")
        self.assertIn("Average 0.197<", svg)
        small = figures.draw({"type": "line", "labels": ["a"], "values": [1]}, "n")
        self.assertEqual([t for _, t in texts(small, "tick")][:5], ["0", "0.25", "0.5", "0.75", "1"])

    def test_long_numbers_stay_inside_the_drawing(self):
        n = 60
        svg = figures.draw({"type": "line", "labels": [f"day {i}" for i in range(n)], "values": [12_500_000] * n}, "n")
        for x, label in re.findall(r'x="([\d.]+)" y="[\d.]+" text-anchor="end">([^<]*)', svg):
            self.assertGreaterEqual(float(x) - 7 * len(label), 0, label)
        for x, label in texts(svg, "value") + texts(svg, "tick")[-12:]:
            self.assertLessEqual(float(x) + 3.5 * len(label), figures.W, label)

    def test_every_bar_keeps_its_label_or_the_spec_fails(self):
        labels = [f"S{i}" for i in range(16)]
        svg = figures.draw({"type": "bar", "labels": labels, "values": [1] * 16}, "n")
        shown = [t for _, t in texts(svg, "tick")]
        self.assertTrue(set(labels) <= set(shown), shown)
        with self.assertRaisesRegex(ValueError, "characters"):
            figures.draw({"type": "bar", "labels": ["September 2026"] * 16, "values": [1] * 16}, "n")

    def test_an_edge_that_skips_a_column_goes_round_the_node(self):
        column = lambda i: [{"id": i, "title": i}]
        spec = {"type": "flow", "columns": [column("a"), column("b"), column("c")], "edges": [["a", "b"], ["b", "c"], ["a", "c", "skip"]]}
        svg = figures.draw(spec, "n")
        node_bottom = max(float(y) + 72 for y in re.findall(r'<rect x="\d+[\d.]*" y="([\d.]+)" width="148"', svg))
        lane = float(re.search(r'class="edge"[^>]*d="[^"]* ([\d.]+)H', svg).group(1))
        self.assertGreater(lane, node_bottom)
        self.assertLess(lane, float(re.search(r'viewBox="0 0 [\d.]+ ([\d.]+)"', svg).group(1)))
        # With nothing in the way it stays a direct curve.
        spec["columns"][1] = [{"id": "b", "title": "b"}, {"id": "d", "title": "d"}, ]
        spec["edges"] = [["a", "c"]]
        self.assertNotRegex(figures.draw(spec, "n"), r'class="edge"[^>]*H')

    def test_an_edge_label_fits_between_its_nodes_or_fails(self):
        spec = {"type": "flow", "columns": [[{"id": "a"}], [{"id": "b"}]], "edges": [["a", "b", "x" * 14]]}
        svg = figures.draw(spec, "n")
        nodes = [float(x) for x in re.findall(r'<rect x="([\d.]+)" y="[\d.]+" width="148"', svg)]
        x, width = map(float, re.search(r'edge-label"><rect x="([\d.]+)" y="[\d.]+" width="([\d.]+)"', svg).groups())
        self.assertGreater(x, nodes[0] + 148)
        self.assertLess(x + width, nodes[1])
        spec["edges"][0][2] += "x"
        with self.assertRaisesRegex(ValueError, "too long"):
            figures.draw(spec, "n")

    def test_a_marker_with_a_typo_is_reported_and_nothing_is_written(self):
        for marker in ("<!-- figure: a.png -->", "<!-- Figure: a.svg -->", "<!-- figrue: a.svg | x -->", "<!-- chart v.json -->",
                       "<!-- figure: diagrams/a -->"):
            with self.subTest(marker=marker):
                r, page = embed({"a.svg": "<svg/>"}, "<!-- figure: a.svg -->" + marker)
                self.assertEqual(r.returncode, 1, r.stdout + r.stderr)
                self.assertIn("<!-- figure: a.svg -->" + marker, page)
                self.assertIn("marker not embedded", check(filled_template().replace("</main>", marker + "</main>")).stdout)
        for comment in ("<!-- source: data.json -->", "<!-- Chart of the year -->", "<svg><!-- chart: axes --></svg>"):
            self.assertEqual(check(filled_template().replace("</main>", comment + "</main>")).returncode, 0, comment)

    def test_ids_shared_by_two_drawings_are_renamed(self):
        svg = ('<svg id="r" viewBox="0 0 8 8" aria-labelledby="t d"><title id="t">x</title><desc id="d">y</desc><style>#r .a { fill: '
               '#add }</style><marker id="arrow"/><path marker-end="url(#arrow)"/><use href="#arrow"/></svg>')
        r, page = embed({"a.svg": svg, "a-dark.svg": svg, "v.json": {"type": "line", "labels": ["a"], "values": [1]}},
                        "<!-- figure: a.svg --><!-- chart: v.json --><!-- chart: v.json -->")
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        found = re.findall(r'\sid="([^"]+)"', page)
        self.assertEqual(len(found), len(set(found)), found)
        dark = page[page.index('class="on-dark"'):]
        for part in ('aria-labelledby="t-2 d-2"', "#r-2 .a { fill: #add }", 'url(#arrow-2)', 'href="#arrow-2"'):
            self.assertIn(part, dark)
        self.assertEqual(page.count("url(#v-fill)"), 1)
        self.assertEqual(page.count("url(#v-fill-2)"), 1)

    @unittest.skipUnless(shutil.which("node"), "node not installed")
    def test_sortable_tables_order_numbers_by_value(self):
        html = (SKILL / "assets" / "base.html").read_text(encoding="utf-8")
        compare = re.search(r"const compareCells = .*?\n      };", html, re.S).group(0)
        cells = ["1.5", "n/a", "-5", "10", "1.25", "S10", "-10", "S2", ""]
        script = f"{compare}\nconsole.log(JSON.stringify({json.dumps(cells)}.sort(compareCells)))"
        r = subprocess.run(["node", "-e", script], capture_output=True, text=True)
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertEqual(json.loads(r.stdout), ["-10", "-5", "1.25", "1.5", "10", "", "n/a", "S2", "S10"])


if __name__ == "__main__":
    unittest.main()
