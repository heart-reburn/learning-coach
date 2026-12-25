"""Browser checks for the interactive diagrams, run in headless Chrome: python3 -I scripts/test_browser.py
No extra packages: each page gets a small script appended, Chrome dumps the page, and the script's findings are read back.
Skips (exit 0) when no Chrome is found, unless CI is set, where a missing Chrome is a failure."""
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
A = ROOT / "skills" / "learning-coach" / "assets"
sys.path.insert(0, str(A))
import bundle  # noqa: E402
import cmap  # noqa: E402

MAC = "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome"


def chrome():
    for c in (os.environ.get("CHROME"), shutil.which("google-chrome"), shutil.which("google-chrome-stable"), shutil.which("chromium"), shutil.which("chromium-browser"), MAC):
        if c and Path(c).exists():
            return c
    return None


WAIT = "const wait = (ms) => new Promise((r) => setTimeout(r, ms));\n"
FINISH = "const out = document.createElement('pre'); out.id = '__result'; out.textContent = JSON.stringify(R); document.body.append(out);\n"


def run_page(html_path, script):
    """Append script (which fills R) to the page, dump the DOM in Chrome, return R as a dict."""
    page = Path(html_path).read_text(encoding="utf8").replace("</body>", "<script>(async () => { const R = {}; try {\n" + WAIT + script + "\n} catch (e) { R.error = String(e); }\n" + FINISH + "})();</script></body>")
    with tempfile.TemporaryDirectory() as d:
        f = Path(d) / "t.html"
        f.write_text(page, encoding="utf8")
        r = subprocess.run([CHROME, "--headless=new", "--no-sandbox", "--disable-gpu", "--virtual-time-budget=8000", "--dump-dom", f.as_uri()], capture_output=True, text=True, timeout=90)
    m = re.search(r'<pre id="__result">(.*?)</pre>', r.stdout, re.S)
    if not m:
        raise AssertionError("no result from the page; Chrome said: " + r.stderr[-400:])
    import html as h
    res = json.loads(h.unescape(m.group(1)))
    if "error" in res:
        raise AssertionError("script error: " + res["error"])
    return res


CHROME = chrome()


@unittest.skipIf(CHROME is None and not os.environ.get("CI"), "no Chrome found")
class BrowserTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        if CHROME is None:
            raise AssertionError("CI is set but no Chrome was found")
        cls.tmp = tempfile.TemporaryDirectory()
        cls.d = Path(cls.tmp.name)
        sample = ROOT / "docs" / "sample" / "lessons" / "0001-inner-vs-left-join.html"
        cls.sample = cls.d / "sample.html"
        bundle.bundle(str(sample), str(cls.sample))
        # A small page with a plain arrow and a loop arrow, to test hiding labels and switching language.
        rows = [("One", "一", [[("a", "A", "甲"), ("b", "B", "乙")]])]
        svg = cmap.render(rows, [("a", "b", "x", "y"), ("b", "a", "back", "回", "loop")], "m")
        (cls.d / "assets").mkdir()
        for n in ("quiz.js", "lang.js", "lesson.css"):
            shutil.copy(A / n, cls.d / "assets" / n)
        page = ('<!doctype html><html lang="en" data-l2="zh" data-l2-name="中文"><head><meta charset="utf-8"><title>m</title>'
                '<script src="assets/lang.js"></script><link rel="stylesheet" href="assets/lesson.css"></head><body><main>'
                f'<div id="m1">{svg}</div><div id="quiz"></div>'
                '<script>window.LESSON = {id: "t", kind: "lesson", maskLabels: ["m1"], questions: [],'
                ' walkthroughs: {m1: {steps: [{nodes: ["a"], edges: ["a->b"], note: "n"}]}}};</script>'
                '<script src="assets/quiz.js"></script></main></body></html>')
        (cls.d / "mask.html").write_text(page, encoding="utf8")
        cls.mask = cls.d / "mask-bundled.html"
        bundle.bundle(str(cls.d / "mask.html"), str(cls.mask))

    @classmethod
    def tearDownClass(cls):
        cls.tmp.cleanup()

    def test_hidden_labels_stay_hidden_through_language_switches(self):
        r = run_page(self.mask, """
          const st = document.createElement('style'); st.textContent = 'svg * { transition: none !important; }'; document.head.append(st);
          await wait(300);
          const hidden = () => [...document.querySelectorAll('svg .masked')];
          const gone = () => hidden().every((n) => getComputedStyle(n).opacity === '0');
          R.start = hidden().length; R.startGone = gone();
          R.plainLabelRects = document.querySelectorAll('rect.lbg[data-edge-label]').length;
          for (const m of ['l2', 'both', 'en', 'both']) { document.documentElement.setAttribute('data-lang', m); await wait(300); }
          R.afterSwitch = hidden().length; R.afterGone = gone();
          R.rectsMasked = [...document.querySelectorAll('rect.lbg[data-edge-label]')].every((n) => n.classList.contains('masked'));
          [...document.querySelectorAll('button')].find((b) => /Reveal next/.test(b.textContent)).click();
          await wait(100); R.afterReveal = hidden().length;
        """)
        self.assertGreaterEqual(r["start"], 2)
        self.assertTrue(r["startGone"])
        self.assertEqual(r["afterSwitch"] >= r["start"], True, r)
        self.assertTrue(r["afterGone"], "a hidden label shows at partial opacity")
        self.assertTrue(r["rectsMasked"], "a rebuilt label background lost its hidden state")
        self.assertLess(r["afterReveal"], r["afterSwitch"])

    def test_explorer_and_walkthrough_hand_over_cleanly(self):
        r = run_page(self.sample, """
          await wait(300);
          const ex = [...document.querySelectorAll('#explore-concept3 button')];
          const bar = () => [...document.querySelectorAll('.walkbar button')];
          const show = () => bar().find((b) => /Show/.test(b.textContent));
          R.arrowLens = [...document.querySelectorAll('#walk-concept3 .arrow')].map((a) => a.style.getPropertyValue('--len'));
          ex[0].click(); await wait(100);
          R.posAfterExplorer = document.querySelector('.walkpos').textContent;
          R.showAfterExplorer = !show().hidden;
          show().click(); await wait(100);
          R.pressedAfterWalk = ex.map((b) => b.getAttribute('aria-pressed'));
          R.outAfterWalk = document.querySelector('.explore-out').textContent.length;
          R.pos = document.querySelector('.walkpos').textContent;
        """)
        self.assertEqual(r["posAfterExplorer"], "")
        self.assertTrue(r["showAfterExplorer"])
        self.assertEqual(set(r["pressedAfterWalk"]), {"false"})
        self.assertEqual(r["outAfterWalk"], 0)
        self.assertIn("Step 1 of 3", r["pos"])
        self.assertTrue(all(x for x in r["arrowLens"]), "arrows have no measured length")

    def test_closed_book_hides_teaching_and_keeps_the_quiz(self):
        r = run_page(self.sample, """
          await wait(300);
          const disp = (n) => getComputedStyle(n).display;
          const btn = () => [...document.querySelectorAll('button')].find((b) => /closed-book|Peek/i.test(b.textContent));
          const result = () => document.getElementById('result').textContent;
          btn().click(); await wait(100);
          R.concepts = [...document.querySelectorAll('.concept')].map(disp);
          R.samples = [...document.querySelectorAll('[id^=sample-]')].map(disp);
          R.quiz = disp(document.getElementById('quiz'));
          R.practiceHeading = [...document.querySelectorAll('h2')].filter((h) => h.nextElementSibling && h.nextElementSibling.querySelector && (h.nextElementSibling.id === 'quiz' || h.nextElementSibling.classList.contains('note'))).map(disp);
          R.resultYes = /closed-book: yes/.test(result());
          btn().click(); await wait(100);
          R.resultPeeked = /closed-book: peeked/.test(result());
        """)
        self.assertEqual(set(r["concepts"]), {"none"})
        self.assertEqual(set(r["samples"]), {"none"})
        self.assertNotEqual(r["quiz"], "none")
        self.assertNotIn("none", r["practiceHeading"])
        self.assertTrue(r["resultYes"])
        self.assertTrue(r["resultPeeked"])


if __name__ == "__main__":
    unittest.main()
