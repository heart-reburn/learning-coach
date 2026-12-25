#!/usr/bin/env python3
"""Fixture tests for review.py (recall marks, overrides, backlog, practice tasks, lookup concepts) and check-lesson.js (registry by page, order questions, task pages).

Run: python3 -I scripts/test_review.py
"""
import csv, datetime as dt, json, re, subprocess, sys, tempfile, unittest
from pathlib import Path

ASSETS = Path(__file__).resolve().parent.parent / "skills" / "learning-coach" / "assets"
REVIEW, CHECK = ASSETS / "review.py", ASSETS / "check-lesson.js"
TODAY = "2026-12-01"


def run(*cmd, ok=True):
    p = subprocess.run([str(c) for c in cmd], capture_output=True, text=True)
    if ok and p.returncode != 0:
        raise AssertionError(f"{cmd} failed:\n{p.stdout}\n{p.stderr}")
    return p


def review(*args, ok=True):
    return run(sys.executable, "-I", REVIEW, *args, ok=ok)


def jread(path):
    with open(path, encoding="utf8") as f:
        return json.load(f)


def day(n):
    return (dt.date.fromisoformat(TODAY) + dt.timedelta(days=n)).isoformat()


def question(stem, concept):
    why = "This is the reason the option holds. It follows from the idea taught."
    return {"stem": stem, "concept": concept, "options": [
        {"text": "First option", "correct": True, "why": why},
        {"text": "Second option", "correct": False, "why": why},
        {"text": "Third option", "correct": False, "why": why}]}


def write_page(folder, page, concept, nq=2, nr=0, tag_recall=True):
    folder.mkdir(parents=True, exist_ok=True)
    lesson = {"id": page, "kind": "review", "reason": True, "concepts": [concept],
              "glossary": [{"term": "term", "def": "A short definition."}],
              "recall": [{"prompt": f"Recall {page} r{i + 1}", "answer": "The model answer.", **({"concept": concept} if tag_recall else {})} for i in range(nr)],
              "questions": [question(f"Question {page} q{i + 1}", concept) for i in range(nq)]}
    (folder / f"{page}.html").write_text(
        f'<!doctype html>\n<html lang="en">\n<head><meta charset="utf-8"></head>\n<body>\n<script>\nwindow.LESSON = {json.dumps(lesson)};\n</script>\n</body>\n</html>\n', encoding="utf8")


def result_line(page, recall_marks, ids, kind="Lesson"):
    marks = ", ".join(f"{k} {v}" for k, v in recall_marks.items())
    rid = "; ".join(f"{k} {v}" for k, v in ids.items())
    ans = "; ".join(f'{k} "answer from memory for {k}"' for k in recall_marks)
    return (f"{kind} {page} | score 0/0 | missed: none | sure and right: 0/0 | right but guessing: none | wrong but sure: none"
            f" | right answer, reason not right: none | recall: {marks} | recall ids: {rid} | recall answers: {ans}"
            " | marks: none | page feedback: none")


def built_lesson(path):
    html = Path(path).read_text(encoding="utf8")
    return json.loads(re.search(r"window\.LESSON = (\{.*?\});\n</script>", html, re.S).group(1))


class Folder(unittest.TestCase):
    def setUp(self):
        self._t = tempfile.TemporaryDirectory()
        self.d = Path(self._t.name)
        self.results = self.d / "results.json"
        self.registry = self.d / "concept-registry.json"

    def tearDown(self):
        self._t.cleanup()

    def reg(self, entries):
        self.registry.write_text(json.dumps(entries), encoding="utf8")

    def add(self, line, date, *extra):
        review("add", self.results, line, "--date", date, *extra)

    def queue(self, today=TODAY, *extra):
        p = review("queue", "--registry", self.registry, "--results", self.results, "--out", self.d / "q.csv", "--today", today, *extra)
        with open(self.d / "q.csv", encoding="utf8") as f:
            return list(csv.DictReader(f)), p.stdout


class RecallMarks(Folder):
    def setUp(self):
        super().setUp()
        self.reg([{"slug": "c1", "title": "C1", "unit": "01", "page": "p1", "questions": ["p1.q1", "p1.r1"]}])
        self.line = lambda mark: result_line("p1", {"r1": mark}, {"r1": "p1.r1"})

    def rung(self, today):
        row = self.queue(today)[0][0]
        return int(row["rung"]), int(row["lapses"])

    def test_got_it_climbs_a_rung(self):
        self.add(self.line("got it"), day(-10))
        self.assertEqual(self.rung(TODAY), (1, 0))
        rec = jread(self.results)[0]["questions"][0]
        self.assertEqual((rec["q"], rec["recall"], rec["mark"], rec["id"]), ("r1", True, "got it", "p1.r1"))
        self.assertTrue(rec["answer"].startswith("answer from memory"))

    def test_partly_resets_with_half_credit(self):
        self.add(self.line("got it"), day(-20))
        self.add(self.line("got it"), day(-15))
        self.assertEqual(self.rung(TODAY)[0], 2)
        self.add(self.line("partly"), day(-5))
        self.assertEqual(self.rung(TODAY), (0, 1))
        self.assertEqual(jread(self.results)[-1]["questions"][0]["credit"], 0.5)

    def test_missed_resets(self):
        self.add(self.line("got it"), day(-10))
        self.add(self.line("missed"), day(-5))
        self.assertEqual(self.rung(TODAY), (0, 1))

    def test_override_holds(self):
        self.add(self.line("got it"), day(-10))
        self.add(self.line("got it"), day(-5), "--override", "r1=hold")
        self.assertEqual(self.rung(TODAY), (1, 0))
        self.assertEqual(jread(self.results)[-1]["questions"][0]["override"], "hold")

    def test_without_override_the_same_mark_climbs(self):
        self.add(self.line("got it"), day(-10))
        self.add(self.line("got it"), day(-5))
        self.assertEqual(self.rung(TODAY)[0], 2)

    def test_old_result_line_still_works(self):
        old = ("Lesson p1 | score 1/1 | missed: none | sure and right: 1/1 (100%) | right but guessing: none | wrong but sure: none"
               " | right answer, reason not right: none | recall: r1 got it | marks: q1 sure, reason right \"because it holds\" | page feedback: none")
        self.add(old, day(-10), "--ids", "q1=p1.q1")
        qs = jread(self.results)[0]["questions"]
        self.assertEqual([q["q"] for q in qs], ["q1"])
        self.assertEqual(self.rung(TODAY)[0], 1)

    def test_closed_book_field_does_not_disturb_parsing(self):
        line = ("Lesson p1 | score 1/1 | missed: none | sure and right: 1/1 (100%) | right but guessing: none | wrong but sure: none"
                " | right answer, reason not right: none | recall: r1 got it | closed-book: peeked | marks: q1 sure, reason right \"because it holds\" | page feedback: none")
        self.add(line, day(-10), "--ids", "q1=p1.q1")
        self.assertEqual([q["q"] for q in jread(self.results)[0]["questions"]], ["q1"])
        self.assertEqual(self.rung(TODAY)[0], 1)

    def test_lateness_never_moves_the_rung(self):
        self.add(self.line("got it"), day(-60))
        self.add(self.line("got it"), day(-30))  # 25 days after the review was due
        self.assertEqual(self.rung(TODAY)[0], 2)


class BuiltPage(Folder):
    def setUp(self):
        super().setUp()
        write_page(self.d / "lessons", "p1", "c1", nq=2, nr=1)
        self.reg([{"slug": "c1", "title": "C1", "unit": "01", "page": "p1", "questions": ["p1.q1", "p1.q2", "p1.r1"]}])
        miss = {"page": "p1", "kind": "lesson", "at": day(-3) + "T12:00:00.000Z",
                "questions": [{"q": "q1", "sure": True, "reasonMark": "right", "right": False, "credit": 0, "id": "p1.q1"}]}
        self.results.write_text(json.dumps([miss]))

    def build(self, *extra, ok=True):
        self.queue()
        return review("page", "--queue", self.d / "q.csv", "--registry", self.registry, "--results", self.results,
                      "--pages", self.d / "lessons", "--out", self.d / "drills" / "r.html", "--today", TODAY, *extra, ok=ok)

    def test_recall_list_is_filled(self):
        self.build()
        L = built_lesson(self.d / "drills" / "r.html")
        self.assertEqual(len(L["recall"]), 1)
        self.assertEqual((L["recall"][0]["id"], L["recall"][0]["concept"]), ("p1.r1", "c1"))
        self.assertEqual(len(L["questions"]), 2)
        page = (self.d / "drills" / "r.html").read_text()
        self.assertIn('id="recall"', page)
        self.assertNotIn("{H(", page)
        self.assertIn("Before you start: recall", page)

    def test_bilingual_source_gives_bilingual_headings(self):
        page = self.d / "lessons" / "p1.html"
        page.write_text(page.read_text(encoding="utf8").replace('<html lang="en">', '<html lang="en" data-l2="zh" data-l2-name="中文">'), encoding="utf8")
        self.build()
        text = (self.d / "drills" / "r.html").read_text(encoding="utf8")
        self.assertIn('<span class="l2" data-ui="reviewround"></span>', text)
        self.assertIn('data-ui="copybtn"', text)
        self.assertIn('<p class="l2"><strong data-ui="closedlead"></strong>', text)

    def test_built_page_passes_the_checker(self):
        self.build()
        p = run("node", CHECK, self.d / "drills" / "r.html", "--registry", self.registry, ok=False)
        self.assertEqual(p.returncode, 0, p.stdout + p.stderr)

    def test_random_mode_unchanged(self):
        review("page", "--random", "--registry", self.registry, "--results", self.results, "--pages", self.d / "lessons",
               "--out", self.d / "drills" / "m.html", "--today", TODAY)
        L = built_lesson(self.d / "drills" / "m.html")
        self.assertEqual(L["recall"], [])
        self.assertEqual(len(L["questions"]), 2)

    def test_two_rounds_a_day(self):
        rounds = [{"page": f"review-{i}", "kind": "review", "at": TODAY + "T09:00:00.000Z",
                   "questions": [{"q": "q1", "sure": True, "reasonMark": "right", "right": False, "credit": 0, "id": "p1.q1"}]} for i in (1, 2)]
        self.results.write_text(json.dumps(rounds))
        p = self.build(ok=False)
        self.assertNotEqual(p.returncode, 0)
        self.assertIn("already recorded", p.stderr)


class Backlog(Folder):
    def seed(self, rungs):
        """One concept per entry in rungs (1 or 2), all due 20 days before TODAY. Two questions each."""
        reg, results = [], []
        for n, rung in enumerate(rungs):
            slug, page = f"c{n:02d}", f"p{n:02d}"
            write_page(self.d / "lessons", page, slug, nq=2)
            reg.append({"slug": slug, "title": slug, "unit": "01", "page": page, "questions": [f"{page}.q1", f"{page}.q2"]})
            dates = [day(-23)] if rung == 1 else [day(-35), day(-27)]  # rung 1: due +3; rung 2: second good lands on rung 2, due +7
            for dd in dates:
                results.append({"page": f"a-{slug}", "kind": "lesson", "at": dd + "T12:00:00.000Z", "questions": [
                    {"q": f"q{i}", "sure": True, "reasonMark": "right", "right": True, "credit": 1, "id": f"{page}.q{i}"} for i in (1, 2)]})
        self.reg(reg)
        self.results.write_text(json.dumps(results))

    def build(self, *extra):
        review("page", "--queue", self.d / "q.csv", "--registry", self.registry, "--results", self.results,
               "--pages", self.d / "lessons", "--out", self.d / "r.html", "--today", TODAY, *extra)
        return built_lesson(self.d / "r.html")

    def test_thirty_overdue_concepts_order_cap_and_message(self):
        self.seed([2] * 15 + [1] * 15)  # fifteen at rung 2, fifteen at rung 1 (listed second, must come first)
        rows, out = self.queue()
        self.assertEqual(sum(1 for r in rows if r["due"] <= TODAY), 30)
        # rung 1: 15 concepts x 2 questions; rung 2: 15 x 1 question (backlog) = 45 questions = 4 rounds of 12
        self.assertIn("backlog: 30 due, about 4 rounds", out)
        L = self.build()
        self.assertEqual(len(L["questions"]), 12)
        first = {q["concept"] for q in L["questions"]}
        self.assertEqual(len(first), 6)
        self.assertTrue(all(int(c[1:]) >= 15 for c in first), first)  # all from the rung 1 group, worst first

    def test_rung_two_gets_one_question_in_backlog(self):
        self.seed([2] * 30)
        self.queue()
        L = self.build()
        self.assertEqual(len(L["questions"]), 12)
        self.assertEqual(len({q["concept"] for q in L["questions"]}), 12)
        L = self.build("--no-backlog")
        self.assertEqual(len({q["concept"] for q in L["questions"]}), 6)

    def test_small_queue_is_not_a_backlog(self):
        self.seed([2] * 5)
        rows, out = self.queue()
        self.assertIn("backlog: 5 due, about 1 rounds", out)
        self.queue()
        L = self.build()
        self.assertEqual(len(L["questions"]), 10)  # two per concept: the backlog rule is off

    def test_weight_goes_first(self):
        self.seed([1] * 10)
        reg = jread(self.registry)
        reg[9]["weight"] = 5
        self.reg(reg)
        self.queue()
        L = self.build()
        self.assertEqual(L["questions"][0]["concept"], "c09")

    def test_overdue_share_orders_within_rung(self):
        self.seed([1] * 2)
        res = jread(self.results)
        res[1]["at"] = day(-40) + "T12:00:00.000Z"  # c01 is far later than c00
        self.results.write_text(json.dumps(res))
        self.queue()
        L = self.build()
        self.assertEqual(L["questions"][0]["concept"], "c01")


class RegistryByPage(Folder):
    def check(self, page, *extra):
        return run("node", CHECK, page, *extra, ok=False)

    def test_unregistered_concept_fails(self):
        write_page(self.d / "lessons", "p1", "c-new", nq=2)
        self.reg([{"slug": "c-old", "title": "Old", "unit": "01", "page": "p0", "questions": ["p0.q1"]}])
        p = self.check(self.d / "lessons" / "p1.html", "--registry", self.registry)
        self.assertEqual(p.returncode, 1, p.stdout + p.stderr)
        self.assertIn('concept "c-new" is not in the registry', p.stdout)

    def test_registered_concept_passes(self):
        write_page(self.d / "lessons", "p1", "c-new", nq=2, nr=1)
        self.reg([{"slug": "c-new", "title": "New", "unit": "01", "page": "p1", "questions": ["p1.q1", "p1.r1"]}])
        p = self.check(self.d / "lessons" / "p1.html", "--registry", self.registry)
        self.assertEqual(p.returncode, 0, p.stdout + p.stderr)

    def test_unregistered_recall_concept_fails(self):
        write_page(self.d / "lessons", "p1", "c-new", nq=2, nr=1)
        self.reg([{"slug": "c-other", "title": "Other", "unit": "01", "page": "p0", "questions": []}])
        p = self.check(self.d / "lessons" / "p1.html", "--registry", self.registry)
        self.assertEqual(p.returncode, 1)
        self.assertIn("c-new", p.stdout)

    def test_recall_without_concept_fails_once_a_registry_exists(self):
        write_page(self.d / "lessons", "p1", "c1", nq=2, nr=1, tag_recall=False)
        self.reg([{"slug": "c1", "title": "C1", "unit": "01", "page": "p1", "questions": ["p1.q1"]}])
        for extra in (["--registry", self.registry], []):  # explicit flag, or a registry found next to the page's folder
            p = self.check(self.d / "lessons" / "p1.html", *extra)
            self.assertEqual(p.returncode, 1, p.stdout + p.stderr)
            self.assertIn("recall r1: no concept slug", p.stdout)

    def test_recall_without_concept_passes_with_no_registry(self):
        write_page(self.d / "lessons", "p1", "c1", nq=2, nr=1, tag_recall=False)
        p = self.check(self.d / "lessons" / "p1.html")
        self.assertEqual(p.returncode, 0, p.stdout + p.stderr)


def task_line(verdict, page="t1", source="closed", ids=True):
    return (f"Task {page} | verdict: {verdict} | steps: 2/2 | checks: {'2/2' if verdict != 'miss' else '1/2'} | source: {source}"
            + (f" | ids: t1 {page}.t1" if ids else "") + " | page feedback: none")


class PracticeTask(Folder):
    def setUp(self):
        super().setUp()
        self.reg([{"slug": "c1", "title": "C1", "unit": "01", "page": "t1", "questions": ["t1.t1"]}])

    def state(self, today=TODAY):
        r = self.queue(today)[0][0]
        return int(r["rung"]), int(r["lapses"]), int(r["streak"]), r["last_result"]

    def test_checks_met_without_the_source_is_good(self):
        self.add(task_line("good"), day(-10))
        self.assertEqual(self.state(), (1, 0, 1, "good"))
        rec = jread(self.results)[0]
        self.assertEqual((rec["kind"], rec["questions"][0]["q"], rec["questions"][0]["verdict"], rec["questions"][0]["id"]), ("task", "t1", "good", "t1.t1"))

    def test_checks_met_with_the_source_open_is_hold(self):
        self.add(task_line("good"), day(-20))
        self.add(task_line("hold", source="open"), day(-10))
        self.assertEqual(self.state(), (1, 0, 0, "hold"))

    def test_checks_not_met_is_a_miss(self):
        self.add(task_line("good"), day(-20))
        self.add(task_line("miss"), day(-10))
        self.assertEqual(self.state(), (0, 1, 0, "miss"))

    def test_id_defaults_to_page_t1_and_override_applies(self):
        self.add(task_line("good", ids=False), day(-10), "--override", "t1=hold")
        self.assertEqual(self.state(), (0, 0, 0, "hold"))

    def test_unfinished_task_line_is_refused(self):
        p = review("add", self.results, "Task t1 | verdict: (unfinished, say whether the source was open) | steps: 1/2 | checks: 0/2 | source: not marked | page feedback: none", ok=False)
        self.assertNotEqual(p.returncode, 0)

    def test_task_ids_are_never_put_on_a_review_page(self):
        write_page(self.d / "lessons", "p1", "c1", nq=2)
        self.reg([{"slug": "c1", "title": "C1", "unit": "01", "page": "p1", "questions": ["p1.q1", "p1.q2", "t1.t1"]}])
        self.add(task_line("miss"), day(-10))
        self.queue()
        p = review("page", "--queue", self.d / "q.csv", "--registry", self.registry, "--results", self.results,
                   "--pages", self.d / "lessons", "--out", self.d / "r.html", "--today", TODAY)
        self.assertNotIn("warning", p.stderr)
        self.assertEqual(sorted(q["id"] for q in built_lesson(self.d / "r.html")["questions"]), ["p1.q1", "p1.q2"])


class LookupConcepts(Folder):
    def test_lookup_concept_is_never_queued_or_paged(self):
        write_page(self.d / "lessons", "p1", "c1", nq=2)
        write_page(self.d / "lessons", "p2", "c2", nq=2)
        self.reg([{"slug": "c1", "title": "C1", "unit": "01", "page": "p1", "questions": ["p1.q1", "p1.q2"]},
                  {"slug": "c2", "title": "Phone numbers", "unit": "01", "page": "p2", "questions": ["p2.q1", "p2.q2"], "lookup": True}])
        miss = lambda page: {"page": page, "kind": "lesson", "at": day(-3) + "T12:00:00.000Z",
                             "questions": [{"q": "q1", "sure": True, "reasonMark": "right", "right": False, "credit": 0, "id": f"{page}.q1"}]}
        self.results.write_text(json.dumps([miss("p1"), miss("p2")]))
        rows, out = self.queue()
        self.assertEqual([r["concept"] for r in rows], ["c1"])
        self.assertIn("backlog: 1 due", out)
        for mode in ([], ["--random"]):
            args = ["--queue", self.d / "q.csv"] if not mode else mode
            review("page", *args, "--registry", self.registry, "--results", self.results, "--pages", self.d / "lessons",
                   "--out", self.d / "r.html", "--today", TODAY)
            self.assertEqual({q["concept"] for q in built_lesson(self.d / "r.html")["questions"]}, {"c1"})

    def test_checker_flags_a_question_tagged_with_a_lookup_concept(self):
        write_page(self.d / "lessons", "p1", "c2", nq=2)
        self.reg([{"slug": "c2", "title": "Phone numbers", "unit": "01", "page": "p1", "questions": [], "lookup": True}])
        p = run("node", CHECK, self.d / "lessons" / "p1.html", "--registry", self.registry, ok=False)
        self.assertEqual(p.returncode, 1)
        self.assertIn("marked lookup", p.stdout)


def write_raw(folder, name, lesson):
    folder.mkdir(parents=True, exist_ok=True)
    (folder / name).write_text(f'<!doctype html>\n<html lang="en">\n<head><meta charset="utf-8"></head>\n<body>\n<script>\nwindow.LESSON = {json.dumps(lesson)};\n</script>\n</body>\n</html>\n', encoding="utf8")


def order_question(order, **kw):
    return {"stem": "Put the steps in order.", "concept": "c1", "order": order, "why": "The sequence holds because each step needs the one before it.", **kw}


class OrderAndTaskPages(Folder):
    def page(self, questions=None, kind="review", **extra):
        lesson = {"id": "p1", "kind": kind, "reason": True, "concepts": ["c1"], "glossary": [{"term": "term", "def": "A short definition."}],
                  "questions": questions if questions is not None else [question("Question q1", "c1")], **extra}
        write_raw(self.d / "lessons", "p1.html", lesson)
        return run("node", CHECK, self.d / "lessons" / "p1.html", ok=False)

    def test_a_good_order_question_passes(self):
        p = self.page([order_question(["Open the settings", "Choose the privacy tab", "Switch the option on"]), question("Question q2", "c1")])
        self.assertEqual(p.returncode, 0, p.stdout + p.stderr)

    def test_missing_or_one_item_order_is_flagged(self):
        for bad in (["Only step"], [], None):
            p = self.page([order_question(bad)])
            self.assertEqual(p.returncode, 1, p.stdout)
            self.assertIn("order has", p.stdout)

    def test_answer_cues_in_an_item_are_flagged(self):
        for item in ("1. Open the settings", "First open the settings", "Open the settings because it comes first", "Finally switch it on"):
            p = self.page([order_question([item, "Choose the tab", "Switch it on"])])
            self.assertEqual(p.returncode, 1, item)
            self.assertIn("gives away its place", p.stdout)

    def test_order_question_needs_a_why_and_cannot_be_a_sample(self):
        q = order_question(["Open it", "Set it"]); q.pop("why")
        self.assertIn("no why", self.page([q]).stdout)
        self.assertIn("cannot be a sample", self.page([order_question(["Open it", "Set it"], sample=True), question("Question q1", "c1")]).stdout)

    def test_order_question_travels_to_a_review_page(self):
        write_raw(self.d / "lessons", "p1.html", {"id": "p1", "kind": "drill", "reason": True, "concepts": ["c1"], "glossary": [{"term": "term", "def": "A short definition."}],
                                                  "questions": [order_question(["Open it", "Set it", "Check it"])]})
        self.reg([{"slug": "c1", "title": "C1", "unit": "01", "page": "p1", "questions": ["p1.q1"]}])
        self.results.write_text(json.dumps([{"page": "p1", "kind": "drill", "at": day(-3) + "T12:00:00.000Z",
                                             "questions": [{"q": "q1", "sure": True, "reasonMark": "right", "right": False, "credit": 0, "id": "p1.q1"}]}]))
        self.queue()
        review("page", "--queue", self.d / "q.csv", "--registry", self.registry, "--results", self.results,
               "--pages", self.d / "lessons", "--out", self.d / "r.html", "--today", TODAY)
        self.assertEqual(built_lesson(self.d / "r.html")["questions"][0]["order"], ["Open it", "Set it", "Check it"])
        p = run("node", CHECK, self.d / "r.html", "--registry", self.registry, ok=False)
        self.assertEqual(p.returncode, 0, p.stdout + p.stderr)

    def task(self, **over):
        t = {"concept": "c1", "task": "Turn on the firewall.", "steps": ["Open the settings", "Switch the firewall on"], "checks": ["The firewall shows On"], **over}
        write_raw(self.d / "lessons", "t1.html", {"id": "t1", "kind": "task", "concepts": ["c1"], "task": t})
        return run("node", CHECK, self.d / "lessons" / "t1.html", "--registry", self.registry, ok=False)

    def test_task_page_rules(self):
        self.reg([{"slug": "c1", "title": "C1", "unit": "01", "page": "t1", "questions": ["t1.t1"]}])
        self.assertEqual(self.task().returncode, 0)
        self.assertIn("no concept slug", self.task(concept="").stdout)
        self.assertIn("no checks", self.task(checks=[]).stdout)
        self.assertIn("no steps", self.task(steps=[]).stdout)
        self.assertIn("starts with a number", self.task(steps=["1. Open the settings"]).stdout)
        self.assertIn("not in the registry", self.task(concept="c-other").stdout)


if __name__ == "__main__":
    unittest.main(verbosity=1)
