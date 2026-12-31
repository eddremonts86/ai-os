"""dashboard-design's redline.py: the layout maths it passes and the drift it must catch."""

import copy
import importlib.util
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
SCRIPT = ROOT / "ai-config" / "skills" / "dashboard-design" / "scripts" / "redline.py"
spec = importlib.util.spec_from_file_location("redline", SCRIPT)
redline = importlib.util.module_from_spec(spec)
spec.loader.exec_module(redline)


def card(name, x, y, w, h):
    return {"name": name, "x": x, "y": y, "w": w, "h": h}


def text(t, size, main=True):
    return {"t": t, "size": size, "main": main, "x": 0, "y": 0, "w": 10, "h": 10}


# The reference layout in references/redline-spec.md: 1063 of content after a 248 sidebar and a 64 gutter.
GOOD = {
    "cards": [card("Hero", 312, 150, 575, 405), card("Sources", 903, 150, 472, 405),
              card("Live", 312, 571, 627, 298), card("Trend", 955, 571, 420, 298), card("Queue", 312, 885, 1063, 362)],
    "controls": [card("New", 0, 0, 120, 32), card("Refresh", 0, 0, 28, 28)],
    "radii": [{"r": 16, "h": 405}, {"r": 8, "h": 32}, {"r": 999, "h": 22}],
    "texts": [text("31h 20m", 36), text("142", 22), text("Good afternoon", 28), text("Search", 13, False)],
    "overflow": 0,
    "spills": [],
}


class RedlineTests(unittest.TestCase):
    def fails(self, change=None):
        m = copy.deepcopy(GOOD)
        if change:
            change(m)
        return " | ".join(redline.judge(m)[0])

    def test_the_reference_layout_passes(self):
        self.assertEqual(self.fails(), "")

    def test_it_draws_every_card_and_gap(self):
        marks = redline.judge(GOOD)[2]
        self.assertEqual([m["label"] for m in marks if m["kind"] == "gap"].count("16"), 4)
        self.assertIn("575 × 405", [m["label"] for m in marks])

    def test_a_row_that_misses_the_shared_edge_fails(self):
        self.assertIn("edges", self.fails(lambda m: m["cards"][3].update(w=408)))

    def test_a_second_gap_size_fails(self):
        self.assertIn("different gaps", self.fails(lambda m: m["cards"][4].update(y=893)))

    def test_uneven_heights_in_a_row_fail(self):
        self.assertIn("heights differ", self.fails(lambda m: m["cards"][1].update(h=380)))

    def test_only_the_pages_own_font_sizes_count(self):
        many = lambda main: lambda m: m["texts"].extend(text("x", s, main) for s in (9, 10, 11, 12, 14, 15, 17, 18))
        self.assertEqual(self.fails(many(False)), "")
        self.assertIn("font sizes", self.fails(many(True)))

    def test_equal_kpis_have_no_hero(self):
        self.assertIn("no hero metric", self.fails(lambda m: m["texts"].append(text("98.6%", 36))))

    def test_a_stack_beside_a_tall_card_is_one_row(self):
        def stack(m):
            m["cards"][1:2] = [card("A", 903, 150, 472, 194.5), card("B", 903, 360.5, 472, 194.5)]
        self.assertEqual(self.fails(stack), "")

    def test_too_many_radii_and_overflow_fail(self):
        def drift(m):
            m["radii"] += [{"r": 4, "h": 40}, {"r": 12, "h": 40}]
            m["overflow"] = 20
        out = self.fails(drift)
        self.assertIn("radii", out)
        self.assertIn("wider than the viewport", out)

    def test_overlapping_text_fails(self):
        self.assertIn("overlap", self.fails(lambda m: m["spills"].append("Split / Job")))

    def test_an_unmarked_page_says_so(self):
        self.assertIn("data-card", self.fails(lambda m: m.update(cards=[])))

    def test_a_number_may_carry_a_sign_or_currency(self):
        self.assertTrue(all(map(redline.is_number, ["$1,204", "+3", "98.6%", "31h 20m"])))
        self.assertFalse(any(map(redline.is_number, ["Home", "$", "INV-2041"])))

    def test_a_page_longer_than_its_limit_fails(self):
        self.assertEqual(self.fails(lambda m: m.update(limit=2132)), "")
        self.assertIn("past the limit", self.fails(lambda m: m.update(limit=1066)))

    def test_rows_that_open_nothing_are_listed_but_do_not_fail(self):
        fails, facts, _ = redline.judge({**GOOD, "inert": ["Ana signed up"]})
        self.assertEqual(fails, [])
        self.assertTrue(any(f.startswith("CHECK 1 ") and "Ana signed up" in f for f in facts))


if __name__ == "__main__":
    unittest.main()
