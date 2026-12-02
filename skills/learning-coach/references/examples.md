# Examples and optional workflows

Optional detail. Nothing here is required to coach a learner; each section is linked from the rule it expands.

## Walking a chapter map

Used at the start of a part, before the whole-chapter map is shown. For each cluster:
1. A one- or two-sentence lead-in on what the group settles.
2. A scannable, bold-led bullet list (`<ul class="keypts">`) first. Each bullet is one headline idea; steps, costs, conditions and worked examples go in indented `<ul class="subpts">` sub-bullets. A bullet such as "Each option has a price" must show what the prices are and why.
3. The cluster's own small SVG (its nodes and the arrows inside it) after the bullets: compact boxes work as anchors after reading and are hard to parse before it.

Between clusters, one linking sentence names how the previous group leads into the next. After the last cluster, a connecting paragraph reads the whole map from the top, explains the arrows that cross groups and any loop, and only then shows the full map. A part that covers only some groups says which ("this part covers the first three groups"). The chapter map at the end of the last part stays as it is. Write these texts from the page's own concept paragraphs, never from the node labels alone.

## Coverage audit in waves

Optional work for an orchestrating session when the learner asks; the skill itself does not start other agents. Run it after the pages exist.
1. Content audit: check each page against the source, book chapter first, then the reference sheet.
2. Coverage audit: a cheaper model lists, for each unit, the testable ideas with no registry entry (at most 40, ranked), the concepts the lessons do not explain, and the concepts with no scored question. A held-back test, if the learner has one, is never opened; the brief names the allowed files and the output must cite only those.
3. Show the gap list to the learner before filling.
4. Gap fill: a stronger model re-reads the unit for each gap, writes at most 10 new concepts per unit with new slugs, and adds lessons and questions for them (an added-concepts page only when the unit's pages cannot be rebuilt in time).
5. Run `check-lesson.js --registry` on every changed page, then `review.py queue`; it lists concepts with no question and answered questions in no concept. Both lists must be empty before handing over.
