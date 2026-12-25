"""Small checks for cmap.py and bundle.py: python3 -I scripts/test_assets.py"""
import re
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

A = Path(__file__).resolve().parent.parent / "skills" / "learning-coach" / "assets"
sys.path.insert(0, str(A))
import bundle  # noqa: E402
import cmap  # noqa: E402

ROWS = [("One", "一", [[("a", "A", "甲"), ("b", "B", "乙", "trap")]])]


class CmapTest(unittest.TestCase):
    def test_marker_ids_differ_between_maps(self):
        m = lambda aria: re.search(r'marker id="([^"]+)"', cmap.render(ROWS, [("a", "b", "x", "y")], aria)).group(1)
        self.assertNotEqual(m("first"), m("second"))

    def test_loop_widens_canvas_and_nodes_carry_ids(self):
        svg = cmap.render(ROWS, [("a", "b", "x", "y"), ("b", "a", "back", "回", "loop")], "m")
        self.assertIn('viewBox="0 0 524', svg)
        self.assertIn('data-node="a"', svg)
        self.assertIn('data-edge="a->b"', svg)
        self.assertIn('class="node trap"', svg)

    def test_every_edge_label_text_can_be_masked(self):
        svg = cmap.render(ROWS, [("a", "b", "x", "y")], "m")
        self.assertEqual(svg.count('<text class="en lab" data-edge-label="a->b"'), 1)
        self.assertEqual(svg.count('<text class="l2 lab" data-edge-label="a->b"'), 1)

    def test_loop_canvas_has_a_size_rule(self):
        css = (A / "lesson.css").read_text(encoding="utf8")
        self.assertIn('svg[viewBox^="0 0 524"]', css)

    def test_loop_lines_never_cross_a_box_a_label_or_an_arrowhead(self):
        n = lambda i: (i, "Node " + i, "节点" + i)
        plan = ("Plan", "计划", [[n("a"), n("b")]])
        do = ("Do", "执行", [[n("c"), n("d")], [n("e"), n("f"), n("g")]])
        solo = ("Solo", "单", [[n("h")]])
        straight = [("a", "b", "then", "然后"), ("b", "c", "start", "开始"), ("c", "d", "next", "下一步"), ("c", "e", "down", "向下"),
                    ("d", "f", "down", "向下"), ("g", "h", "end", "结束")]
        layouts = [("d", "a"), ("e", "a"), ("f", "c"), ("b", "a"), ("g", "b"), ("a", "f"), ("f", "a"), ("h", "c"), ("e", "h"), ("e", "d")]
        num = lambda t: tuple(map(float, t.split()))
        for a, b in layouts:
            with self.subTest(loop=f"{a}->{b}"):
                svg = cmap.render([plan, do, solo], straight + [(a, b, "go back to the start", "回到起点", "loop")], "m")
                boxes = {m[0]: tuple(map(float, m[1:])) for m in re.findall(r'data-node="(\w)" x="([\d.]+)" y="([\d.]+)" width="([\d.]+)" height="([\d.]+)"', svg)}
                labels = [tuple(map(float, m)) for m in re.findall(r'<rect class="lbg"[^>]*x="([\d.]+)" y="([\d.]+)" width="([\d.]+)" height="([\d.]+)"', svg)]
                paths = {k: [num(q) for q in d[1:].split(" L")] for k, d in re.findall(r'data-edge="(\w->\w)" d="([^"]+)"', svg)}
                pts = paths.pop(f"{a}->{b}")
                segs = list(zip(pts, pts[1:]))
                for (x1, y1), (x2, y2) in segs:
                    self.assertTrue(x1 == x2 or y1 == y2, f"loop segment is not straight: {pts}")
                    for name, (x, y, w, h) in list(boxes.items()) + [(f"label {k}", r) for k, r in enumerate(labels)]:
                        # Touching the edge of its own two boxes is how the line starts and ends; going inside any box is not.
                        inside = min(x1, x2) < x + w - 0.5 and max(x1, x2) > x + 0.5 and min(y1, y2) < y + h - 0.5 and max(y1, y2) > y + 0.5
                        self.assertFalse(inside, f"loop {a}->{b} crosses {name}: {pts}")
                for key, (p1, p2) in ((k, v) for k, v in paths.items()):
                    self.assertNotIn(p2, (pts[0], pts[-1]), f"loop shares an arrow end with {key}")
                    # The last HEADLEN + 2 units of every other arrow is its head; the loop must not touch it.
                    L = ((p2[0] - p1[0]) ** 2 + (p2[1] - p1[1]) ** 2) ** 0.5
                    t0 = max(0.0, 1 - (cmap.HEADLEN + 2) / L)
                    for k in range(21):
                        t = t0 + (1 - t0) * k / 20
                        hx, hy = p1[0] + (p2[0] - p1[0]) * t, p1[1] + (p2[1] - p1[1]) * t
                        for (x1, y1), (x2, y2) in segs:
                            near = min(x1, x2) - 1.5 <= hx <= max(x1, x2) + 1.5 and min(y1, y2) - 1.5 <= hy <= max(y1, y2) + 1.5
                            self.assertFalse(near, f"loop {a}->{b} runs over the head of {key}")

    def test_loop_label_stays_on_the_canvas(self):
        cl = [("One", "一", [[("a", "A", "甲"), ("b", "B", "乙")]])]
        svg = cmap.render(cl, [("b", "a", "go back and choose again", "回去重选", "loop")], "m")
        H = float(re.search(r'viewBox="0 0 \d+ ([\d.]+)"', svg).group(1))
        ly = float(re.search(r'rotate\(-90 [\d.]+ ([\d.]+)\)', svg).group(1))
        half = len("go back and choose again") * 5.6 / 2
        self.assertTrue(half <= ly <= H - half, f"label centre {ly} on a canvas {H} tall cuts off a label {2 * half} long")
        with self.assertRaises(ValueError):
            cmap.render(cl, [("b", "a", "x" * 60, "回", "loop")], "m")

    def test_a_second_loop_is_refused(self):
        n = lambda i: (i, "Node " + i, "节点" + i)
        cl = [("Plan", "计划", [[n("a"), n("b")]]), ("Do", "执行", [[n("c"), n("d")]])]
        with self.assertRaises(ValueError):
            cmap.render(cl, [("c", "a", "x", "甲", "loop"), ("d", "b", "y", "乙", "loop")], "m")

    def test_unknown_kind_is_rejected(self):
        with self.assertRaises(ValueError):
            cmap.render([("One", "一", [[("a", "A", "甲", "shiny")]])], [], "m")


class BundleTest(unittest.TestCase):
    def test_sample_becomes_one_file(self):
        sample = Path(__file__).resolve().parent.parent / "docs" / "sample" / "lessons" / "0001-inner-vs-left-join.html"
        with tempfile.TemporaryDirectory() as d:
            out = Path(d) / "one.html"
            kb = bundle.bundle(str(sample), str(out))
            text = out.read_text(encoding="utf8")
        self.assertLess(kb, 512)
        self.assertNotIn("../assets/", text)


if __name__ == "__main__":
    unittest.main()
