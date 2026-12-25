#!/usr/bin/env python3
"""Spaced review from local files. No server, no free-text parsing.

Inputs
  concept-registry.json  hand-written list: [{slug, title, unit, page, questions: ["02a.q2", "02a.r1", ...], weight?}]
                         (or {"concepts": [...]}). A question id is "<page>.q<number>", a free-recall id "<page>.r<number>".
                         weight (optional, formal-test branch): higher weight is reviewed first among due concepts.
                         lookup: true (optional): the concept is look-up data (phone numbers, URLs); it is never queued or put on a review page.
                         A practice task is the question id "<page>.t1"; it counts toward the concept's verdict but is never put on a review page.
  results.json           attempt records, one per page taken:
                         [{page, kind, at, questions: [{q, sure, reasonMark, right, credit, opened?, id?}]}]
                         A review page's questions carry id (the source question) so they map to a concept.
                         A task record is {q: "t1", task: true, verdict: "good"|"hold"|"miss"} (page kind "task").
                         A free-recall mark is a record {q: "r1", recall: true, mark: "got it"|"partly"|"missed", answer?, override?}.

Commands
  review.py add    results.json "<result line>" [--date YYYY-MM-DD] [--ids "q1=02a.q2,r1=02a.r1,..."] [--override r2=hold]
                   --override changes one mark's verdict (hold, miss or good), for the coach's debrief of a generous self-mark.
  review.py queue  --registry R --results F [--out review-queue.csv] [--today D] [--gaps 1,3,7,14,30] [--deadline D] [--size 12]
                   Prints "backlog: N due, about M rounds".
  review.py page   --queue review-queue.csv --registry R --results F --pages lessons drills --out drills/0009-review.html
                   [--size 12] [--today D] [--backlog | --no-backlog]
                   Fills the recall list with up to three recall items (first three concepts, same order as the questions).
  review.py page   --random --registry R --results F --pages lessons drills --out drills/0009-mix.html [--size 12]
                   Random mix: every concept with at least one recorded attempt (solid included), questions drawn
                   at random and interleaved so no two in a row share a concept, unasked questions first.
                   --queue is not needed. Same page kind (review), closed book, same result line.

The spacing rule (one place, used by queue and page)
  Each concept has a rung, starting at 0. One page's questions on a concept give one verdict:
    miss  any question wrong (or partial credit): rung 0, lapses + 1, streak 0
    hold  all right but one was guessing, had a wrong reason mark, or opened a term: rung unchanged, streak 0
    good  all right, sure, reason right: rung + 1, streak + 1
  A task is one verdict from its result line: all checks met with the source closed = good, with it open = hold, not met = miss.
  A recall mark is one verdict: got it = good; partly = miss (credit 0.5); missed = miss. An override replaces the verdict.
  Lateness never changes a rung; only the verdict of the late review does. Next review = last date + gaps[rung] days, never later than the deadline. A rung past the last gap is solid
  (no review due). Status: new (never asked), solid, shaky (last verdict miss, or rung below 2), ok.

Backlog (one place, used by queue and page)
  Round size 12 questions, two per concept. Backlog = more due concepts than one round covers (more than size / 2).
  Order, worst first: registry weight (higher first, optional), rung ascending, lapses descending, days overdue as a share
  of the rung's gap, descending. In backlog a concept at rung 2 or higher gets one question, so a round clears more of them.
  At most two review rounds a day (non-random); the rest stay due. page --backlog is on by default above one round.
"""
import argparse, csv, datetime as dt, json, os, random, re, subprocess, sys, html

COLS = ["concept", "title", "unit", "page", "last_result", "last_date", "rung", "lapses", "streak", "errors", "due", "status"]
DEFAULT_GAPS = [1, 3, 7, 14, 30]
MAX_ROUNDS_A_DAY = 2
RECALL_MARKS = ("got it", "partly", "missed")


def unit_key(u):
    s = str(u).strip()
    return s.zfill(2) if s.isdigit() else s


def load_registry(path):
    d = json.load(open(path, encoding="utf8"))
    reg = d["concepts"] if isinstance(d, dict) else d
    out = []
    for c in reg:
        if c.get("lookup") is True:
            continue  # look-up data is never queued, reviewed or paged
        out.append({"slug": c["slug"], "title": c.get("title", c["slug"]), "unit": unit_key(c.get("unit", "")),
                    "page": c.get("page", ""), "questions": list(c.get("questions", [])), "weight": float(c.get("weight") or 0)})
    return out


def is_recall_id(q):
    return bool(re.fullmatch(r".+\.r\d+", q))


def is_task_id(q):
    return bool(re.fullmatch(r".+\.t\d+", q))


def quiz_ids(c):
    """Registry ids a review page can serve: scored questions only (not recall items or practice tasks)."""
    return [q for q in c["questions"] if not is_recall_id(q) and not is_task_id(q)]


def judge(q):
    if q.get("override") in ("hold", "miss", "good"):
        return q["override"]
    if q.get("task"):
        return q.get("verdict") if q.get("verdict") in ("good", "hold", "miss") else "miss"
    if q.get("recall"):
        return "good" if q.get("mark") == "got it" else "miss"
    if not q.get("right") and not (q.get("credit", 0) >= 1):
        return "miss"
    if not q.get("sure") or q.get("reasonMark") in ("wrong", "partly") or q.get("opened"):
        return "hold"
    return "good"


def error_type(q):
    if q.get("task"):
        return {"hold": "task done with the source open", "miss": "task checks not met"}.get(q.get("verdict"))
    if q.get("recall"):
        return None if q.get("mark") == "got it" else "recall " + str(q.get("mark") or "missed")
    if q.get("right"):
        if q.get("sure") and q.get("reasonMark") != "right":
            return "right, reason not right"
        return "unknown term" if q.get("opened") else None
    if q.get("opened"):
        return "unknown term"
    return "wrong but sure" if q.get("sure") else "wrong, guessing"


def add_days(iso, n):
    return (dt.date.fromisoformat(iso) + dt.timedelta(days=n)).isoformat()


def qid(a, q):
    return q.get("id") or a["page"] + "." + q["q"]


def concept_state(attempts, registry, gaps, deadline=None):
    qmap = {}
    for c in registry:
        for q in c["questions"]:
            qmap[q] = c["slug"]
    st = {}
    for a in sorted(attempts, key=lambda a: a.get("at") or ""):
        date = (a.get("at") or "")[:10]
        try:
            dt.date.fromisoformat(date)
        except ValueError:
            print(f"warning: record for page {a.get('page', '?')} has no valid 'at' date; skipped", file=sys.stderr)
            continue
        by = {}
        for q in a.get("questions", []):
            c = qmap.get(qid(a, q))
            if c:
                by.setdefault(c, []).append(q)
        for c, qs in by.items():
            s = st.setdefault(c, {"rung": 0, "lapses": 0, "streak": 0, "seen": 0, "errors": [], "missed": [], "asked": []})
            vs = [judge(q) for q in qs]
            v = "miss" if "miss" in vs else "hold" if "hold" in vs else "good"
            for q in qs:
                s["asked"].append(qid(a, q))
                if judge(q) == "miss":
                    s["missed"].append(qid(a, q))
                e = error_type(q)
                if e and e not in s["errors"]:
                    s["errors"].append(e)
            if v == "miss":
                s["rung"], s["streak"] = 0, 0
                s["lapses"] += 1
            elif v == "good":
                s["rung"] = min(s["rung"] + 1, len(gaps))
                s["streak"] += 1
            else:
                s["streak"] = 0
            s["seen"] += 1
            s["last"], s["verdict"] = date, v
            if s["rung"] >= len(gaps):
                s["due"] = ""
            else:
                d = add_days(date, gaps[s["rung"]])
                s["due"] = min(d, deadline) if deadline else d
            s["status"] = "solid" if s["rung"] >= len(gaps) else "shaky" if v == "miss" or s["rung"] < 2 else "ok"
    return st


def rows(registry, st):
    out = []
    for c in registry:
        s = st.get(c["slug"])
        if not s:
            out.append({"concept": c["slug"], "title": c["title"], "unit": c["unit"], "page": c["page"], "last_result": "", "last_date": "",
                        "rung": 0, "lapses": 0, "streak": 0, "errors": "", "due": "", "status": "new"})
        else:
            out.append({"concept": c["slug"], "title": c["title"], "unit": c["unit"], "page": c["page"], "last_result": s["verdict"],
                        "last_date": s["last"], "rung": s["rung"], "lapses": s["lapses"], "streak": s["streak"],
                        "errors": "; ".join(s["errors"]), "due": s["due"], "status": s["status"]})
    return out


def read_json(p):
    return json.load(open(p, encoding="utf8"))


def backlog_stats(due_rows, size):
    """(due count, in backlog?, rounds needed). Backlog: more due concepts than one round covers at two questions each."""
    n = len(due_rows)
    backlog = n > size // 2
    cost = sum(1 if backlog and int(r["rung"]) >= 2 else 2 for r in due_rows)
    return n, backlog, -(-cost // size)


def cmd_queue(a):
    reg = load_registry(a.registry)
    attempts = read_json(a.results) if os.path.exists(a.results) else []
    gaps = [int(x) for x in a.gaps.split(",")]
    st = concept_state(attempts, reg, gaps, a.deadline)
    rs = rows(reg, st)
    with open(a.out, "w", newline="", encoding="utf8") as f:
        w = csv.DictWriter(f, COLS)
        w.writeheader()
        w.writerows(rs)
    today = a.today or dt.date.today().isoformat()
    due = [r for r in rs if r["due"] and r["due"] <= today and r["status"] != "solid"]
    n_due, _, rounds = backlog_stats(due, a.size)
    known = {q for c in reg for q in c["questions"]}
    unmapped = {qid(x, q) for x in attempts for q in x.get("questions", []) if qid(x, q) not in known}
    noq = [c["slug"] for c in reg if not c["questions"]]
    print(f"wrote {a.out}: {len(rs)} concepts, {len(due)} due on {today}")
    print(f"backlog: {n_due} due, about {rounds} rounds")
    if unmapped:
        print(f"warning: {len(unmapped)} answered questions are in no concept (add them to the registry): {sorted(unmapped)[:8]}")
    if noq:
        print(f"warning: {len(noq)} concepts have no question: {noq[:8]}")


def cmd_add(a):
    line = re.sub(r'"[^"]*"', "", a.line)  # learner reasons are quoted; they must never change parsing
    if "(unfinished" in line:
        sys.exit("the result line is marked unfinished; finish every question on the page, then paste the final line")
    m = re.match(r"\s*(\w+)\s+(\S+)\s*\|", line)
    if not m:
        sys.exit("not a result line")
    kind, page = m.group(1).lower(), m.group(2)
    marks_part = line.split("| marks:", 1)[1].split("| answers changed")[0].split("| page feedback")[0] if "| marks:" in line else ""
    missed = set(re.findall(r"q\d+", (re.search(r"missed: ([^|]*)", line) or [0, ""])[1]))
    partial = {}
    for k, hit, need, extra in re.findall(r"(q\d+) (\d+)/(\d+)(?: \+(\d+) wrong)?", (re.search(r"partial credit: ([^|]*)", line) or [0, ""])[1]):
        partial[k] = max(0.0, (int(hit) - int(extra or 0)) / int(need)) if int(need) else 0.0
    ids = dict(x.split("=") for x in a.ids.split(",")) if a.ids else {}
    if not ids:
        ix = re.search(r"\| ids: ([^|]*)", line)
        ids = dict(x.strip().split(" ") for x in ix.group(1).split(";")) if ix else {}
    rx = re.search(r"\| recall ids: ([^|]*)", line)
    if rx:
        for x in rx.group(1).split(";"):
            if x.strip():
                k, _, v = x.strip().partition(" ")
                ids.setdefault(k, v)
    over = {}
    for x in a.override or []:
        k, _, v = x.partition("=")
        if v not in ("hold", "miss", "good"):
            sys.exit(f"--override takes <mark>=hold|miss|good, got {x!r}")
        over[k.strip()] = v
    qs = []
    for part in [p.strip() for p in marks_part.split(";") if p.strip()]:
        mm = re.match(r"(q\d+) (sure|guessing)(?: \(term opened\))?, reason (right|partly|wrong)", part)
        if not mm:
            continue
        k = mm.group(1)
        right = k not in missed
        credit = partial.get(k, 0) if k in missed else 1
        rec = {"q": k, "sure": mm.group(2) == "sure", "reasonMark": mm.group(3), "opened": "(term opened)" in part, "right": right, "credit": round(credit, 3)}
        if k in ids:
            rec["id"] = ids[k]
        if k in over:
            rec["override"] = over.pop(k)
        qs.append(rec)
    # A practice task line carries one verdict; its record is q "t1", mapped by its id (default "<page>.t1").
    tv = re.search(r"\| verdict: (good|hold|miss)", line)
    if kind == "task" and tv:
        rec = {"q": "t1", "task": True, "verdict": tv.group(1), "right": tv.group(1) == "good", "credit": 1 if tv.group(1) == "good" else 0}
        if "t1" in ids:
            rec["id"] = ids["t1"]
        if "t1" in over:
            rec["override"] = over.pop("t1")
        qs.append(rec)
    # Free-recall marks count only when the page tagged the item with a concept (its id is in "recall ids"); older lines have none.
    rm = re.search(r"\| recall: ([^|]*)", line)
    texts = dict(re.findall(r'(r\d+) "([^"]*)"', (re.search(r"\| recall answers: ([^|]*)", a.line) or [0, ""])[1]))
    for k, mark in re.findall(r"(r\d+) (got it|partly|missed)", rm.group(1) if rm else ""):
        if k not in ids:
            continue
        rec = {"q": k, "recall": True, "mark": mark, "right": mark == "got it", "credit": {"got it": 1, "partly": 0.5}.get(mark, 0),
               "id": ids[k], "answer": texts.get(k, "")[:120]}
        if k in over:
            rec["override"] = over.pop(k)
        qs.append(rec)
    if over:
        sys.exit(f"--override names marks that are not on the line: {sorted(over)}")
    if not qs:
        sys.exit("no marks found in the result line")
    at = (a.date or dt.date.today().isoformat()) + "T12:00:00.000Z"
    data = read_json(a.results) if os.path.exists(a.results) else []
    rec = {"page": page, "kind": kind, "at": at, "questions": qs}
    # Replace only an identical page id and date; a chat retry uses its own page id (see references/lessons.md).
    same = [i for i, x in enumerate(data) if x.get("page") == page and (x.get("at") or "")[:10] == at[:10]]
    if same:
        data[same[0]] = rec
        data = [x for i, x in enumerate(data) if i not in same[1:]]
    else:
        data.append(rec)
    json.dump(data, open(a.results, "w", encoding="utf8"), indent=1, ensure_ascii=False)
    print(f"{'replaced' if same else 'added'} {page} with {len(qs)} questions in {a.results}")


def lesson_questions(path):
    js = r"""const fs=require('fs'),vm=require('vm');const out={};
for(const f of process.argv.slice(1)){const h=fs.readFileSync(f,'utf8');const m=h.match(/<script>\s*(window\.LESSON[\s\S]*?)<\/script>/);if(!m)continue;
const w={};try{vm.runInNewContext(m[1],{window:w},{timeout:1000});}catch(e){continue}
const d=h.match(/<html[^>]*>/);out[f]={L:w.LESSON,html:d?d[0]:''};}
console.log(JSON.stringify(out));"""
    return json.loads(subprocess.check_output(["node", "-e", js] + path))


def find_page_file(page, dirs):
    for d in dirs:
        if not os.path.isdir(d):
            continue
        for f in sorted(os.listdir(d)):
            if f.endswith(".html") and (f[:-5] == page or f.startswith(page + "-")):
                return os.path.join(d, f)
    return None


def cmd_page(a):
    reg = {c["slug"]: c for c in load_registry(a.registry)}
    today = a.today or dt.date.today().isoformat()
    attempts = read_json(a.results) if a.results and os.path.exists(a.results) else []
    st = concept_state(attempts, list(reg.values()), DEFAULT_GAPS)
    backlog = False
    if not a.random:
        rounds_today = sum(1 for x in attempts if x.get("kind") == "review" and (x.get("at") or "")[:10] == today)
        if rounds_today >= MAX_ROUNDS_A_DAY:
            sys.exit(f"{rounds_today} review rounds are already recorded for {today}; the rest stay due until tomorrow")
    if a.random:
        live = [{"concept": slug, "due": "", "status": st[slug]["status"]} for slug in reg if slug in st]
        if not live:
            sys.exit("nothing to mix: no concept has a recorded attempt")
    else:
        if not a.queue:
            sys.exit("--queue is required unless --random is given")
        qrows = list(csv.DictReader(open(a.queue, encoding="utf8")))
        live = [r for r in qrows if r["status"] != "solid" and r["status"] != "new"]
        is_due = lambda r: bool(r["due"] and r["due"] <= today)

        def overdue_share(r):
            if not is_due(r):
                return 0.0
            late = (dt.date.fromisoformat(today) - dt.date.fromisoformat(r["due"])).days
            return late / DEFAULT_GAPS[min(int(r["rung"]), len(DEFAULT_GAPS) - 1)]

        weight = lambda r: reg[r["concept"]]["weight"] if r["concept"] in reg else 0.0
        live.sort(key=lambda r: (0 if is_due(r) else 1, -weight(r), int(r["rung"]), -int(r["lapses"]), -overdue_share(r), r["last_date"]))
        n_due, auto, _ = backlog_stats([r for r in live if is_due(r)], a.size)
        backlog = auto if a.backlog is None else a.backlog
    # Which registry ids can the pages actually serve? Drop the rest before taking two per concept.
    want = sorted({q.split(".")[0] for r in live if r["concept"] in reg for q in quiz_ids(reg[r["concept"]]) + [x for x in reg[r["concept"]]["questions"] if is_recall_id(x)]})
    pfiles = {p: find_page_file(p, a.pages) for p in want}
    src = lesson_questions(sorted({f for f in pfiles.values() if f})) if any(pfiles.values()) else {}

    def recall_item(q):
        page, _, n = q.partition(".")
        entry = src.get(pfiles.get(page))
        L = entry and entry.get("L")
        items = (L or {}).get("recall") or []
        if not re.fullmatch(r"r\d+", n) or not 1 <= int(n[1:]) <= len(items):
            return None
        it = items[int(n[1:]) - 1]
        return it if isinstance(it, dict) and it.get("prompt") and it.get("answer") else None

    def servable(q):
        page, _, n = q.partition(".")
        entry = src.get(pfiles.get(page))
        L = entry and entry.get("L")
        if not L or not re.fullmatch(r"q\d+", n):
            return False
        return 1 <= int(n[1:]) <= len([x for x in L.get("questions", []) if x.get("sample") is not True])

    picks = []
    if a.random:
        pools = {}
        for r in live:
            c = reg[r["concept"]]
            s = st[c["slug"]]
            qids = quiz_ids(c)
            pool = [q for q in qids if servable(q)]
            if len(pool) < len(qids):
                print(f"warning: concept {c['slug']} lists {len(qids) - len(pool)} question id(s) its pages do not have; skipped", file=sys.stderr)
            fresh = [q for q in pool if q not in s["asked"]]
            old = [q for q in pool if q in s["asked"]]
            random.shuffle(fresh); random.shuffle(old)
            if pool:
                pools[c["slug"]] = [fresh, old]
        last = None
        while pools and len(picks) < a.size:
            cand = [k for k in pools if k != last] or list(pools)
            fresh_c = [k for k in cand if pools[k][0]]
            k = random.choice(fresh_c or cand)
            f, o = pools[k]
            picks.append((k, f.pop(0) if f else o.pop(0)))
            last = k
            if not f and not o:
                del pools[k]
        live = []
    for r in live:
        c = reg.get(r["concept"])
        if c is None:
            print(f"warning: concept {r['concept']} is in the queue but no longer in the registry; skipped", file=sys.stderr)
            continue
        s = st.get(c["slug"], {"asked": [], "missed": [], "errors": []})
        qids = quiz_ids(c)
        pool = [q for q in qids if servable(q)]
        if len(pool) < len(qids):
            print(f"warning: concept {c['slug']} lists {len(qids) - len(pool)} question id(s) its pages do not have; skipped", file=sys.stderr)
        random.shuffle(pool)
        fresh = [q for q in pool if q not in s["asked"]]
        old = [q for q in pool if q in s["asked"] and q not in s["missed"]]
        back = [q for q in pool if q in s["missed"]]
        order = fresh + old + back if "wrong but sure" in s["errors"] else fresh + back + old
        picks += [(c["slug"], q) for q in order[: 1 if backlog and int(r["rung"]) >= 2 else 2]]
        if len(picks) >= a.size:
            break
    picks = picks[: a.size]
    if not picks:
        sys.exit("nothing to review: no concept is shaky, ok or due")
    files = pfiles
    questions, gloss, htag, kept = [], {}, "", []
    for slug, q in picks:
        page, _, n = q.partition(".")
        entry = src.get(files[page])
        L = entry and entry.get("L")
        if not L:
            print(f"warning: page {page} could not be read; question {q} skipped", file=sys.stderr)
            continue
        scored = [x for x in L.get("questions", []) if x.get("sample") is not True]
        k = int(n[1:]) if re.fullmatch(r"q\d+", n) else 0
        if not 1 <= k <= len(scored):
            print(f"warning: registry lists {q} but page {page} has {len(scored)} scored questions; skipped", file=sys.stderr)
            continue
        htag = htag or entry["html"]
        kept.append((slug, q))
        item = dict(scored[k - 1])
        item["id"], item["concept"] = q, slug
        item.pop("at", None)
        questions.append(item)
        for g in L.get("glossary", []):
            t = g["term"]["en"] if isinstance(g["term"], dict) else g["term"]
            gloss.setdefault(t, g)
    picks = kept
    if not picks:
        sys.exit("no question could be loaded")
    # Free recall: one item for each of the first three concepts that have one, in the same order as the questions.
    recall = []
    if not a.random:
        for r in live:
            c = reg.get(r["concept"])
            if c is None or len(recall) >= 3:
                continue
            s = st.get(c["slug"], {"asked": [], "missed": []})
            cand = [q for q in c["questions"] if is_recall_id(q) and recall_item(q)]
            cand.sort(key=lambda q: (q in s["asked"], q not in s["missed"]))
            if cand:
                item = dict(recall_item(cand[0]))
                item["id"], item["concept"] = cand[0], c["slug"]
                item.pop("at", None)
                recall.append(item)
    bil = re.search(r'data-l2="[^"]*"( data-l2-name="[^"]*")?', htag)
    attrs = (" " + bil.group(0)) if bil else ""
    def H(key, en):
        # With a second language the text becomes an English span plus a span quiz.js fills from the language table; otherwise plain English.
        return f'<span class="en">{en}</span><span class="l2" data-ui="{key}"></span>' if bil else en
    CB_EN = "<strong>Closed book.</strong> Do not open any source while you answer."
    # One block per language, like the lesson pages, so the bold lead stays with its sentence in every mode.
    CB = f'<p class="en">{CB_EN}</p><p class="l2"><strong data-ui="closedlead"></strong> <span data-ui="closedbody"></span></p>' if bil else CB_EN
    lang_tag = '<script src="../assets/lang.js"></script>\n'  # with no second language the buttons stay hidden
    lesson = {"id": "review-" + today, "kind": "review", "reason": True, "concepts": sorted({s for s, _ in picks} | {x["concept"] for x in recall}),
              "glossary": list(gloss.values()), "recall": recall, "questions": questions}
    page = f"""<!doctype html>
<html lang="en"{attrs}>
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>Review {today}</title>
{lang_tag}<link rel="stylesheet" href="../assets/lesson.css">
</head>
<body>
<main>
<noscript><p class="note">This page needs JavaScript.</p></noscript>
<h1>{H("reviewround", "Review round")}</h1>
<p class="meta">{len(questions)} questions{f" and {len(recall)} recall items" if recall else ""} on {len(lesson['concepts'])} concepts {'drawn at random' if a.random else 'that are due or weakest'} · built {today}</p>
{f'<h2>{H("recallhead", "Before you start: recall")}</h2>' + chr(10) + '<div id="recall"></div>' + chr(10) if recall else ''}<h2>{H("termshead", "Terms on this page")}</h2>
<div id="glossary"></div>
<h2>{H("practicehead", "Practice")}</h2>
<div class="note">{CB}</div>
<div id="quiz"></div>
<h2>{H("feedbackhead", "Feedback on this page")}</h2>
<div id="feedback"></div>
<h2>{H("resulthead", "Your result")}</h2>
<p>{H("copyline", "Copy this line and paste it to your coach.")}</p>
<div class="result" id="result"></div>
<p class="row" style="margin-top:.6rem"><button id="copy">{H("copybtn", "Copy result")}</button></p>
</main>
<script>
window.LESSON = {json.dumps(lesson, ensure_ascii=False, indent=1).replace("</", "<\\/")};
</script>
<script src="../assets/quiz.js"></script>
</body>
</html>
"""
    os.makedirs(os.path.dirname(os.path.abspath(a.out)), exist_ok=True)
    open(a.out, "w", encoding="utf8").write(page)
    print(f"built {a.out} for {today}: {len(questions)} questions, {len(lesson['concepts'])} concepts, {sum(1 for r in live if r['due'] and r['due'] <= today)} concepts due" + (f", {len(recall)} recall" if recall else "") + (", backlog rule on" if backlog else ""))


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sp = p.add_subparsers(dest="cmd", required=True)
    q = sp.add_parser("queue")
    q.add_argument("--registry", required=True); q.add_argument("--results", required=True)
    q.add_argument("--out", default="review-queue.csv"); q.add_argument("--today")
    q.add_argument("--gaps", default=",".join(map(str, DEFAULT_GAPS))); q.add_argument("--deadline"); q.add_argument("--size", type=int, default=12)
    q.set_defaults(f=cmd_queue)
    ad = sp.add_parser("add")
    ad.add_argument("results"); ad.add_argument("line"); ad.add_argument("--date"); ad.add_argument("--ids"); ad.add_argument("--override", action="append", metavar="MARK=VERDICT")
    ad.set_defaults(f=cmd_add)
    pg = sp.add_parser("page")
    pg.add_argument("--queue"); pg.add_argument("--random", action="store_true"); pg.add_argument("--registry", required=True); pg.add_argument("--results")
    pg.add_argument("--pages", nargs="+", required=True); pg.add_argument("--out", required=True)
    pg.add_argument("--size", type=int, default=12); pg.add_argument("--today")
    pg.add_argument("--backlog", action=argparse.BooleanOptionalAction, default=None,
                    help="one question for rung 2+ concepts; default on when more concepts are due than one round covers")
    pg.set_defaults(f=cmd_page)
    a = p.parse_args()
    a.f(a)


if __name__ == "__main__":
    main()
