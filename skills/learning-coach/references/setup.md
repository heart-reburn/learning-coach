# Setting up a subject

Runs on the first session for a subject, before any lesson. Ask the five questions one at a time and wait for each answer; skip a question the learner has already answered. Record the answers in the log header (`references/learning-log.md`).

1. **Goal and test.** What do you want to be able to do, and is there a test?
2. **Source.** Which book, course or guide will you study from, or none? If it is existing notes (a folder from the source-to-notes skill, articles, OCR notes) or pasted text, follow `references/sources.md`.
3. **Time.** What is the deadline, and how much time a week?
4. **Application.** Will you apply it to something real (a machine, a business, a project)? Record the answer as "Applied to" in the log header, and aim practice tasks at it.
5. **Page language.** Which second language for the lesson pages? Simplified Chinese is the default and applies whenever the learner does not choose; another language, or none (English only), only when the learner asks for it. Record it in the header's "languages" field.

## Pick the path

- **Light path:** no test, and either no deadline or a small subject.
  1. Write the scope as one short paragraph and build a small `scope-map.html` of about 6 to 10 concepts. Write those concepts into `concept-registry.json` so the review queue works from the first lesson.
  2. With no named source, do brief foundation research first and name one or two authoritative sources on the page; if the subject cannot be verified, mark it unverified there.
  3. Placement is one recall step, or skipped on zero background (`references/placement-and-pacing.md`).
  4. Build the first lesson in the same session.
- **Full path:** a formal test, a firm deadline, or a long source.
  1. With a formal test, follow "Formal test" in `references/placement-and-pacing.md`: search for the official guide and record the item format.
  2. Build `scope-map.html` (spec in `references/concepts.md`, "Scope and concept map page"): scope in and out, key concepts in categories with counts, a dependency map, the source list.
  3. Build the course map, then set up foundations (`references/techniques.md`).
  4. Build the registry: extract every concept point before planning for a formal test or deadline; for a long course with no test, add each page's concepts as it is built. Group the concepts into categories and confirm both with the learner (`references/concepts.md`).
  5. Run full placement.

On either path, show `scope-map.html` and get the learner's confirmation before any lesson is planned. If no one is available to confirm, proceed on stated defaults, list the assumptions in the reply, mark the header "Scope map: unconfirmed", build the first lesson only, and say the map awaits confirmation.
