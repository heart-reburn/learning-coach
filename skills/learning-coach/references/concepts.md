# Concepts: extract, register, audit

For a formal test or a deadline, extraction comes before any lesson is planned. For casual learning it is optional: a short list of the main ideas is enough, and the registry can stay small.

## Extract every concept point

Read each unit of the source in full (for a folder of notes, one note is one unit: `references/sources.md`) and write one registry entry for every testable point, not only the ideas a concept map shows: a decision rule, a distinction, a number or threshold, a named pattern, a common trap. Rank by value for the test and cap each unit (about 12 to 15) so that every sentence does not become a concept. Show the learner the unit list to confirm; do not read any held-back mock or unseen test set.

`concept-registry.json`, in the learner's folder (never in a scratchpad; never named `concepts.json`, which is a build output name). Written by hand, one entry per concept:

```json
[{ "slug": "u02-check-the-join-keys", "title": "Check the join keys before joining", "unit": "02", "page": "02a", "questions": ["02a.q4", "02a.r1"] }]
```

- slug: unit key, then a short name in words; never reused.
- unit: one string form for every entry; digits are padded to two ("07"), so counts per unit do not split.
- page: the page that teaches it. questions: ids of the scored questions that test it, "<page>.q<number>".
- Also record the source location (file and section) in a `source` field when the source is long.
- questions may also hold free-recall ids, "<page>.r<number>": the recall item on that page, which carries the same slug in its `concept` field. Every recall item on a page names its concept; the checker requires it once a registry exists. A recall mark feeds the queue like a question (got it is good, partly and missed are misses; the coach may hold one in the debrief).
- lookup (optional): `true` for look-up data (phone numbers, URLs, lists to consult, not to memorize). A lookup concept is never queued, never put in a review page, and needs no question; the checker flags a question tagged with it. Put the data on a reference sheet instead.
- weight (optional, formal test only): a number; among due concepts the higher weight is reviewed first. Leave it out otherwise.

## Registry by page

When lesson pages are on and the source is long (a course or book that outgrows its first scope map within a couple of lessons), full extraction is not done up front. Each new lesson page appends its concepts to `concept-registry.json` when it is built: one entry per concept the page teaches, with its slug, page, and the question and recall ids on that page. Run `check-lesson.js --registry concept-registry.json` on the page; it fails while any concept tag on the page is missing from the registry. A small subject starts from the scope map's 6 to 10 concepts written as the registry. Full extraction before planning stays a formal-test step.

## Group, then build

Group the concepts into categories (the test's own areas if it has them, else the units' themes), show the counts per group, and wait for approval. Then plan lessons per concept (`references/lessons.md`, "Page kinds"): size parts by the time budget, about two minutes per concept plus the questions for a 20-minute session. Every concept gets at least one scored question, tagged with its slug.

## Scope and concept map page

Built while setting up the subject, before the course map, registry or any lesson. File: `scope-map.html` in the learner's folder, made from `assets/reference-template.html` (its asset links become `assets/`, not `../assets/`), with the concept-map SVG drawn by `assets/cmap.py`. It must pass `assets/check-lesson.js`, which checks only the pictures on a page with no questions. Contents:
- Scope in and out: what the course covers and what it deliberately leaves out, derived from the stated goal, deadline and source.
- Key concepts grouped into categories, with the count per category. For a formal test, use the test's own areas; otherwise the source's themes.
- A concept map showing how the categories and key concepts depend on each other and the order to learn them.
- The source list: each source named, with its URL when there is one. With no test and no named source, name the one or two authoritative sources used for the foundation research; if the subject could not be verified, say "unverified" on the page.
- A casual subject with no test or deadline gets a small version: about 6 to 10 concepts, one short scope paragraph.
Show the page to the learner and get confirmation before planning. Each course-map row then names its category, and every lesson page header links back to `scope-map.html`.

## Audit and fill

An optional coverage audit in waves is described in [examples.md](examples.md). Before handing over, `review.py queue` must list no concept without a question and no answered question outside a concept; run `check-lesson.js --registry` on every changed page.

If extraction finds no units, ask the learner for the source. If an audit returns an idea the source does not contain, drop it.
