"""aios-pdf's script on real files: round trips for every command, and the inputs it must refuse."""

import json
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
SCRIPT = ROOT / "ai-config" / "skills" / "aios-pdf" / "scripts" / "aios_pdf.py"
FIXTURES = """
import sys
from reportlab.pdfgen.canvas import Canvas
from pypdf import PdfReader, PdfWriter
d = sys.argv[1]
c = Canvas(d + "/doc.pdf", pagesize=(400, 300))
for n in (1, 2, 3):
    c.drawString(40, 250, f"Page number {n}")
    if n == 1:
        c.grid([40, 140, 240], [100, 130, 160])
        for x, y, t in ((50, 140, "Item"), (150, 140, "Total"), (50, 110, "Tea"), (150, 110, "42")):
            c.drawString(x, y, t)
    c.showPage()
c.save()
c = Canvas(d + "/form.pdf", pagesize=(400, 300))
c.acroForm.textfield(name="name", x=40, y=200, width=200, height=20)
c.acroForm.checkbox(name="agree", x=40, y=150, buttonStyle="check")
c.showPage(); c.save()
w = PdfWriter(clone_from=d + "/doc.pdf"); w.encrypt("secret", algorithm="AES-256"); w.write(d + "/locked.pdf")
w = PdfWriter(clone_from=d + "/doc.pdf"); [p.rotate(90) for p in w.pages]; w.write(d + "/rotated.pdf")
c = Canvas(d + "/blank.pdf"); c.showPage(); c.save()
"""


def uv(*args):
    return subprocess.run(["uv", "run", "--quiet", *map(str, args)], capture_output=True, text=True, encoding="utf-8")


@unittest.skipUnless(shutil.which("uv"), "uv is not installed")
class AiosPdfTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.TemporaryDirectory()
        cls.addClassCleanup(cls.tmp.cleanup)
        cls.dir = Path(cls.tmp.name)
        made = uv("--with", "pypdf[crypto]==7.4.2", "--with", "reportlab==5.2.0", "python", "-c", FIXTURES, cls.dir)
        if made.returncode:
            if any(word in made.stderr.lower() for word in ("dns", "connect", "fetch", "network")):
                raise unittest.SkipTest("the PDF libraries could not be downloaded")
            raise AssertionError(made.stderr)

    def run_ok(self, *args):
        result = uv(SCRIPT, *args)
        self.assertEqual(result.returncode, 0, result.stderr)
        return result.stdout

    def run_refused(self, message, *args):
        result = uv(SCRIPT, *args)
        self.assertNotEqual(result.returncode, 0)
        self.assertIn(message, result.stderr)
        self.assertNotIn("Traceback", result.stderr)

    def write(self, name, data):
        path = self.dir / name
        path.write_text(json.dumps(data), encoding="utf-8")
        return path

    def test_info_tells_text_scans_forms_and_encryption_apart(self):
        info = json.loads(self.run_ok("info", self.dir / "doc.pdf"))
        self.assertEqual((info["pages"], info["text"], info["encrypted"], info["form_fields"]), (3, "yes", False, 0))
        self.assertEqual(json.loads(self.run_ok("info", self.dir / "blank.pdf"))["text"], "no")
        self.assertEqual(json.loads(self.run_ok("info", self.dir / "form.pdf"))["form_fields"], 2)
        self.assertTrue(json.loads(self.run_ok("info", self.dir / "locked.pdf", "--password", "secret"))["encrypted"])
        self.run_refused("pass the right --password", "text", self.dir / "locked.pdf", "--password", "wrong")

    def test_text_tables_and_render(self):
        text = self.run_ok("text", self.dir / "doc.pdf", "--pages", "2")
        self.assertIn("Page number 2", text)
        self.assertNotIn("Page number 1", text)
        self.assertEqual(json.loads(self.run_ok("tables", self.dir / "doc.pdf")),
                         [{"page": 1, "rows": [["Item", "Total"], ["Tea", "42"]]}])
        self.run_ok("render", self.dir / "doc.pdf", self.dir / "png", "--pages", "3", "--dpi", "72")
        png = (self.dir / "png" / "page-003.png").read_bytes()
        self.assertEqual((int.from_bytes(png[16:20], "big"), int.from_bytes(png[20:24], "big")), (400, 300))
        self.run_refused("outside 1-3", "text", self.dir / "doc.pdf", "--pages", "4")

    def test_merge_and_pages_keep_the_order_and_never_overwrite(self):
        out = self.dir / "picked.pdf"
        self.run_ok("pages", self.dir / "doc.pdf", "3,1", "-o", out)
        text = self.run_ok("text", out)
        self.assertLess(text.index("Page number 3"), text.index("Page number 1"))
        self.assertIn("5 pages", self.run_ok("merge", self.dir / "doc.pdf", out, "-o", self.dir / "all.pdf"))
        self.run_refused("pass --force", "pages", self.dir / "doc.pdf", "1", "-o", out)
        self.run_refused("overwrite the input", "pages", out, "1", "-o", out, "--force")

    def test_fill_writes_fields_and_rejects_unknown_names_and_values(self):
        form, out = self.dir / "form.pdf", self.dir / "filled.pdf"
        states = json.loads(self.run_ok("fields", form))["agree"]["options"]
        on = next(s for s in states if s != "/Off")
        self.run_ok("fill", form, self.write("data.json", {"name": "Ada", "agree": on}), "-o", out)
        filled = json.loads(self.run_ok("fields", out))
        self.assertEqual((filled["name"]["value"], filled["agree"]["value"]), ("Ada", on))
        self.run_refused("no such field: nope", "fill", form, self.write("bad.json", {"nope": "x"}), "-o", self.dir / "x.pdf")
        self.run_refused("is not one of", "fill", form, self.write("bad2.json", {"agree": "maybe"}), "-o", self.dir / "x.pdf")

    def test_stamp_lands_where_it_was_asked_also_on_a_rotated_page(self):
        marks = self.write("marks.json", [{"page": 1, "x": 60, "y": 90, "text": "STAMP"}])
        probe = ("import sys, pdfplumber; w=[w for w in pdfplumber.open(sys.argv[1]).pages[0].extract_words() "
                 "if w['text']=='STAMP'][0]; print(round(w['x0']), round(w['bottom']))")
        for source in ("doc.pdf", "rotated.pdf"):
            out = self.dir / f"stamped-{source}"
            self.run_ok("stamp", self.dir / source, marks, "-o", out)
            x, bottom = map(int, uv("--with", "pdfplumber==0.11.11", "python", "-c", probe, out).stdout.split())
            self.assertEqual(x, 60, source)
            self.assertAlmostEqual(bottom, 90, delta=4, msg=source)
        self.run_refused("--font", "stamp", self.dir / "doc.pdf",
                         self.write("cjk.json", [{"page": 1, "x": 9, "y": 9, "text": "\u65e5\u672c"}]), "-o", self.dir / "y.pdf")
        self.run_refused("is off page 1", "stamp", self.dir / "doc.pdf",
                         self.write("off.json", [{"page": 1, "x": 900, "y": 9, "text": "a"}]), "-o", self.dir / "y.pdf")


if __name__ == "__main__":
    unittest.main()
