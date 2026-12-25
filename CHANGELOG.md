# Changelog

## Unreleased

- Added: interactive diagrams (predict-then-reveal step-throughs with animated arrows, hidden arrow labels, what-if cases), a closed-book button that records peeking, node kinds in cmap.py, a cmap.py command line, and bundle.py for one-file pages. The checker verifies the ids and arrow markers they use.
- Fixed: review pages now show their recall cards; review page headings and feedback labels are bilingual; cmap.py gives each map its own arrow marker id and widens the canvas for loop labels, and routes loop arrows around boxes and other arrows (one loop per map); the sample lesson no longer points an arrow at another picture's marker; the review tests run in CI, along with browser tests (headless Chrome, no extra packages) for the diagrams and closed-book mode.

- Added: starting from existing notes (references/sources.md): one note per unit, facts only from the source, study folder placement, privacy. The checker now checks the pictures on reference sheets and the scope map. sync-assets.py reports and syncs a study folder's assets from the skill. Older-format pages are left as they are and flagged. The time budget counts recall.

- Changed: lesson redesign. A course map is built first and settles the formal test's format. Sessions are 20 minutes (about 10 scored questions per page). Pages teach with worked examples, unscored sample questions and a glossary. Practice is closed book (glossary opens make a question a guess). Learners mark their own reason; mastery is the share of answers that are right, sure and given a right reason. Multi-select hides the count and gives partial credit. No giveaway questions. Soft timer before a formal test. Review queue is kept by concept at 1, 3, 7, 14 and 30 days.
- Added: lesson pages with recall first and sure or guessing marks, a checker for answer cues, saved page progress, drills, a per-subject progress file, and one source for the difficulty rule.
- Added: GitHub Actions validation, plugin icon, and behavior tests.

## 0.2.0

- Renamed from how-to-learn to learning-coach, to match interview-coach and promotion-coach. Install with the new name; the old GitHub URL redirects.

## 0.1.0

- First release: six-level learning cycle, eight techniques, placement test, pacing rules, ground rules, progress file, review schedule, and trigger-test queries.
