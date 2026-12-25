# Learning Coach

A skill that coaches a learner through studying anything, using methods from learning research: testing yourself and spaced review (high utility), plus explaining concepts back, mixing topics and checking your own understanding (moderate, or practice judgment). It works with Claude Code and other tools that read `SKILL.md` skills.

## What it does

The agent runs a repeating cycle:

1. **Place:** a 25-minute test (first step 4 minutes) finds the starting level (1 to 6).
2. **Set the bar:** it states what you must show to pass the level, before you study.
3. **Study:** 20-minute sessions, logged in a progress file the agent reads each time. On the first invocation the agent builds a course map of the whole source and settles whether there is a formal test; for a formal test or deadline it also lists every concept in `concept-registry.json`. New material comes as a short HTML lesson page: recall first, worked examples with a sample question after each concept, a glossary, then about 10 practice questions, each marked sure or guessing before it is checked.
4. **Check:** a check in the format for your level (a 10-question self-test, a teach-back that may be written or spoken, or a finished task scored against a private checklist), passed at 80%.
5. **Rebuild:** you rewrite a one-page summary from memory.
6. **Advance:** pass, move up, and keep reviewing: due concepts come back as a review round before new material.

It covers eight techniques: foundations (sleep, focus), retrieval practice, spaced repetition, elaboration, interleaving, metacognition, teach-back, and decision quality.

## Lesson pages

New material can come as a self-contained HTML page you open in the browser: recall first, worked examples with sources, a glossary, then practice questions. No server, no account.

![A concept picture stepped through with predict-first: the learner guesses what the next step does, then shows it](docs/img/lesson-page.png)

The sample page is in [`docs/sample/`](docs/sample/lessons/0001-inner-vs-left-join.html).

Features:

- **Recall before reading:** write an answer from memory, then reveal the model answer and mark it got it, partly, or missed.
- **Worked examples:** scenario, common wrong instinct, right approach and why, with an unscored sample question after each concept and a glossary before the quiz.
- **Scenario questions:** four or five options (matching the formal test where there is one). Every question shows as select-all-that-apply unless it is set as single choice, so the input type never gives away how many are right. Partial credit is the right options picked minus the wrong options picked, divided by the number of right options, never below zero. Mocks, with a formal test only, copy its format. Options state only the choice, never a reason, and no wrong option can be removed by common sense alone.
- **Closed book practice:** scrolling back or opening the reference while answering is cheating; opening a glossary term is allowed but makes the question a guess. Answer options are shuffled once per learner and page, and the order is saved, as is progress on the page.
- **Sure or guessing:** mark each answer before checking, so the score also shows overconfidence (wrong but sure) and luck (right but guessing). Check locks the answer and the sure or guessing mark; the reason text stays editable. After checking, mark your own reason right, partly right or wrong (changeable later); the next question opens only once it is marked. The score that counts is the share of answers that are right, sure and given a right reason.
- **Reason first on drills:** drills also ask for a one-line reason before the answer is checked.
- **Explanations after answering:** every option explains why it is right or wrong once you have checked.
- **Timed practice:** only with a formal test; the rules are in the "Formal test" section of `placement-and-pacing.md`.
- **Difficulty that adapts:** lessons and drills aim at 70 to 85 percent sure and right and step up above 85 percent on the last page (see `levels.md`).
- **Result line:** one line to paste back. It goes into the learning log, and `assets/review.py add` records it per question in `results.json`, refusing a line marked unfinished and ignoring quoted learner reasons. It replaces a record only for the same page id and date; a chat retry is recorded under its own id (the lesson id plus `-retry`). Partial credit is stored as (right picked minus wrong picked) over right options.
- **Spaced review by concept:** `review.py queue` writes `review-queue.csv`, one row per concept. Each concept climbs a ladder of gaps, by default 1, 3, 7, 14 and 30 days: all right, sure and with a right reason climbs one rung; right but guessing, opened a term or a reason not right stays on the rung; any miss or partial credit goes back to the first rung. A deadline caps every due date, and a concept past the last rung is solid. `review.py page` builds a review round of up to 12 questions, two per concept, due concepts first, then the weakest.
- **Second language:** pages carry English plus one second language, a setting asked at setup (Simplified Chinese by default, another language, or none), with a switch for one language or both and a day and night button. With none, the language buttons stay hidden. The sample lesson is bilingual.
- **Checker:** `assets/check-lesson.js` fails a page with answer cues in option length or in reasons written into options, a lesson or drill with a scored count outside 6 to 18, a missing glossary or option explanation, an untagged or undeclared concept, and a diagram without role, aria-label and title; with `--registry concept-registry.json` it also checks concept slugs against the registry.
- **Concept maps:** `assets/cmap.py` draws a concept map from named clusters of nodes and labelled arrows.

## Who it's for

Anyone studying a subject or building a skill who wants a coach that tests them instead of just explaining. It is not for quick factual questions; the agent answers those directly.

## Requirements

Node for the lesson checker and for `review.py page`, which reads the lesson pages. Python 3 for `review.py`, `cmap.py` and the validator.

## Install

Claude Code, as a plugin:

```
/plugin marketplace add heart-reburn/learning-coach
/plugin install learning-coach@learning-coach
```

Or copy the skill folder by hand:

```
cp -R skills/learning-coach ~/.claude/skills/
```

Other tools that read `SKILL.md` folders: copy `skills/learning-coach/` into that tool's skills directory.

## Example

> **You:** I have a biology exam in three weeks. Help me study cell division.
>
> **Coach:** First, we set up foundations: a weekly schedule and sleep. Then a placement test. Close your notes and write everything you know about cell division for four minutes.
>
> *(You write 6 facts.)*
>
> **Coach:** Good start. Now explain mitosis aloud as if to a 12-year-old.
>
> *(You stumble at how chromosomes separate.)*
>
> **Coach:** You start at Level 2: Explain. To pass, you need to explain why each phase happens, in your own words. This week: 4 sessions of 20 minutes. Session 1 comes as a lesson page: recall first, a short explanation, then practice questions. Tell me your predicted score first, then I'll open it.

## Evidence

The methods come from learning research: practice testing and spaced practice rated high-utility, self-explanation, elaborative interrogation and interleaving moderate, and rereading, highlighting, and summarizing rated low (Dunlosky et al., 2013). Full sources are in [`skills/learning-coach/references/techniques.md`](skills/learning-coach/references/techniques.md).

The pass and drop thresholds are starting points, not research results, and the file says so.

## Repo layout

- `skills/learning-coach/SKILL.md`: the skill.
- `skills/learning-coach/references/`: placement and pacing, levels, techniques, concept extraction and audit, progress-file format, lesson pages.
- `skills/learning-coach/assets/`: copied into the learner's folder. `lesson-template.html` and `reference-template.html`; `lesson.css`; `quiz.js` (recall, questions, marks and result line); `lang.js` (language switch, day and night button, diagram label fitting); `check-lesson.js` (the checker); `cmap.py` (concept maps); `review.py` (results, review queue and review rounds).
- `skills/learning-coach/evals/`: trigger tests (should and should not load) and behavior tests (what the skill does once loaded).
- `docs/`: the sample lesson with its own copy of `quiz.js`, `lang.js` and `lesson.css`, and its screenshot.
- `.claude-plugin/`: `plugin.json` and `marketplace.json` for the plugin install above.
- `scripts/validate.py`: checks frontmatter limits and file links.
- `scripts/run_evals.py`: runs the trigger or behavior evals with any agent CLI (set `SKILL_EVAL_CMD`; defaults to the Claude CLI). `scripts/judge_compare.py` runs the behavior evals with two independent judges.

CI (`.github/workflows/validate.yml`) runs `validate.py`, checks that the sample's copies of `quiz.js`, `lang.js` and `lesson.css` match the skill's assets, runs `check-lesson.js` on the sample lesson, and parses the eval JSON files.

## License

MIT. See [LICENSE](LICENSE).
