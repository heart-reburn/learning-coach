#!/usr/bin/env node
// Checks a lesson page's questions for answer cues. Run after writing a lesson:
//   node assets/check-lesson.js lessons/0001-slug.html
// Concept tags (questions and recall items) are checked against a registry with --registry <concept-registry.json>.
// Flags, for every language on the page: a length pattern across the page (the correct option
// is the unique longest, or unique shortest, in more than a quarter of the questions, or never
// either one, so length predicts the answer in some direction; in multi-select questions the
// correct options count together), a scored count outside 6 to 18 (not checked on review pages), a stem that says how many to pick
// when the page does not show counts (LESSON.showCount), a glossary entry with a missing term or
// definition, a reason or purpose written into an option ("because",
// "since", "so that", "in order to", "to confirm", "to verify", "which fixes", "因为", "所以", "以便", "为了" and the like; skipped when the stem asks "why"),
// a question with no correct option, a single-choice question (declared with `single: true`,
// `multiple: false` or `type: "single"`) with more than one, "all/none of the above", a missing "why", a "why" that
// is not two to four sentences (the form only; references/lessons.md says what a good one contains),
// a missing second-language field, a question with fewer than 3 or more than 5 options, and (lessons) a big-picture map, a picture per concept section,
// and a closing together section. Lesson pictures are also checked: every svg needs role="img", an aria-label and a <title>; a <text> longer than 40 characters,
// with an inline font-size under 11px, or a caption of more than 6 words (10 in the big-picture and together maps, whose nodes are sentences; 50 characters there) is flagged, because captions collide with the
// bilingual label shift. Two content checks: a correct option sharing a run of 6 or more words with the concept text (echo; it should test transfer to a new case), and a
// glossary term (English) that the page body never uses outside the glossary and the questions (taught before use; a simple plural counts). Sample questions (`sample: true`, unscored worked examples)
// get the per-question checks but are left out of the count and length rules.
// An "order the steps" question (`order: [items in the correct order]`, no options) is flagged when the order is missing or has one item, an item is empty,
// an item carries a number, "first/then/finally" or a reason, there is no why, or it is a sample. A practice task page (kind "task", LESSON.task = { task, steps, checks, concept })
// needs the task text, at least one step and one check, no numbered steps, and a concept tag (required once a registry exists; a concept the registry marks lookup is flagged on any page).
// A page with no window.LESSON block that does not load quiz.js (a reference sheet or scope-map.html, built from reference-template.html)
// gets the picture checks only: role="img", aria-label, <title>, label length and font size, and a relationship label on every arrow of a grouped map.
const fs = require("fs");
const vm = require("vm");
const args = process.argv.slice(2);
const regAt = args.indexOf("--registry");
const registryPath = regAt >= 0 ? args.splice(regAt, 2)[1] : null;
const html = fs.readFileSync(args[0], "utf8");
const len = (s) => [...s].length;
// Picture checks, shared by lesson pages and reference pages. isMap(index) says whether the svg at that offset is a map (nodes are sentences).
const checkSvgs = (isMap, problems) => {
  [...html.matchAll(/<svg\b([^>]*)>([\s\S]*?)<\/svg>/g)].forEach((m, i) => {
    const map = isMap(m);
    const maxChars = map ? 50 : 40, maxWords = map ? 10 : 6;
    const tag = "svg " + (i + 1) + (map ? " (map)" : "");
    if (!/\brole="img"/.test(m[1])) problems.push(tag + ': missing role="img"');
    if (!/\baria-label="[^"]+"/.test(m[1])) problems.push(tag + ": missing aria-label");
    if (!/<title>[^<]+<\/title>/.test(m[2])) problems.push(tag + ": missing <title>");
    // A grouped concept map (has clusters) must name every arrow: as many labels as arrows, and every node-to-node arrow carries a relationship word.
    if (/class="cluster"/.test(m[2])) {
      const arrows = (m[2].match(/<path class="arrow/g) || []).length, labels = (m[2].match(/class="en lab"/g) || []).length;
      if (labels < arrows) problems.push(tag + ": " + arrows + " arrows but " + labels + " relationship labels (every arrow in a grouped map needs one)");
    }
    // Every arrow marker an svg points at must be defined inside that same svg.
    (m[0].match(/url\(#([^)]+)\)/g) || []).forEach((u) => { const id = u.slice(5, -1); if (!m[0].includes('id="' + id + '"')) problems.push(tag + ": uses marker #" + id + " that it does not define itself"); });
    [...m[2].matchAll(/<text\b([^>]*)>([\s\S]*?)<\/text>/g)].forEach((t) => {
      const txt = t[2].replace(/<[^>]+>/g, " ").replace(/\s+/g, " ").trim();
      if (/\|/.test(txt)) problems.push(tag + ': unsplit "|" in svg text: "' + txt + '"');
      const fs0 = (t[1].match(/font-size\s*[=:]\s*"?'?(\d+(?:\.\d+)?)/) || [])[1];
      if (len(txt) > maxChars) problems.push(tag + ': text of ' + len(txt) + ' characters (at most ' + maxChars + '): "' + txt + '"');
      if (fs0 && Number(fs0) < 11) problems.push(tag + ": text with font-size " + fs0 + " (at least 11): \"" + txt + "\"");
      const w = txt.split(" ").filter(Boolean).length;
      if (w > maxWords) problems.push(tag + ': caption of ' + w + ' words (labels only, at most ' + maxWords + '; put the explanation in the concept text): "' + txt + '"');
    });
  });
};
const m = html.match(/<script>\s*(window\.LESSON[\s\S]*?)<\/script>/);
if (!m && !/quiz\.js/.test(html)) {
  // Reference sheet or scope map: no questions, so only the pictures are checked. A grouped map (cmap.py output) gets the map limits.
  const problems = [];
  checkSvgs((s) => /class="cluster"/.test(s[2]), problems);
  if (problems.length) { console.log(problems.join("\n")); process.exit(1); }
  console.log("ok: reference page, " + (html.match(/<svg\b/g) || []).length + " pictures checked (no questions on this kind of page)");
  process.exit(0);
}
if (!m) { console.error("no window.LESSON block found"); process.exit(2); }
// The page data is evaluated in an empty context with a time limit; it gets no require or process of its own. This is not a security boundary; pages are written by the agent.
const window = {};
try { vm.runInNewContext(m[1], { window }, { timeout: 1000 }); }
catch (e) { console.error("window.LESSON could not be evaluated: " + e.message); process.exit(2); }
const L = window.LESSON;
const isTask = !!L && L.kind === "task";
const drillLike = L && (L.kind === "drill" || L.kind === "review" || isTask); // pages with no teaching sections
if (isTask && L && !Array.isArray(L.questions)) L.questions = [];
if (!L || !Array.isArray(L.questions) || (!L.questions.length && !isTask)) { console.error("window.LESSON has no questions"); process.exit(2); }
const scored = L.questions.filter((q) => !(q && q.sample === true));
const langs = (isTask ? typeof (L.task || {}).task === "string" : typeof (L.questions[0] || {}).stem === "string") ? [null] : ["en", "l2"];
const pick = (t, lang) => (lang ? (t && t[lang]) || "" : t || "");
const problems = [];
if (L.kind !== "review" && !isTask && (scored.length < 6 || scored.length > 18)) problems.push("page has " + scored.length + " scored questions (samples excluded); write 6 to 18, about 10");
if (!isTask && (!Array.isArray(L.glossary) || !L.glossary.length)) problems.push("no glossary");
L.questions.filter((q) => q && q.sample === true && q.at).forEach((q) => { if (!html.includes('id="sample-' + q.at + '"')) problems.push('sample at "' + q.at + '": no matching div id="sample-' + q.at + '"'); });
if (Array.isArray(L.glossary)) L.glossary.forEach((g, i) => {
  langs.forEach((lang) => {
    if (!g || !pick(g.term, lang) || !pick(g.def, lang)) problems.push("glossary entry " + (i + 1) + (lang ? " (" + lang + ")" : "") + ": missing term or definition");
  });
});

// Page shape (lessons only; drills have no teaching sections): a big-picture map, one picture
// per concept, and a closing "together" section.
if (!drillLike) {
  const words = (h, lang) => {
    let t = h.replace(/<svg[\s\S]*?<\/svg>/g, " ").replace(/<script[\s\S]*?<\/script>/g, " ");
    t = lang === "en" ? t.replace(/<span class="l2">[\s\S]*?<\/span>/g, " ") : t;
    t = t.replace(/<[^>]+>/g, " ").replace(/&[a-z#0-9]+;/g, " ");
    return (t.match(/[A-Za-z0-9'][A-Za-z0-9'\-]*/g) || []).length;
  };
  const big = html.match(/<section[^>]*id="bigpicture"[^>]*>([\s\S]*?)<\/section>/);
  if (!big) problems.push('no <section id="bigpicture"> (the part\'s map)'); else if (!/<svg/.test(big[1])) problems.push("big picture has no inline svg map");
  const concepts = [...html.matchAll(/<section[^>]*class="[^"]*\bconcept\b[^"]*"[^>]*>([\s\S]*?)<\/section>/g)];
  if (!concepts.length) problems.push('no <section class="concept"> sections');
  concepts.forEach((m, i) => {
    if (!/<svg/.test(m[1])) problems.push("concept " + (i + 1) + ": no inline svg picture");
  });
  const tog = html.match(/<section[^>]*id="together"[^>]*>([\s\S]*?)<\/section>/);
  if (!tog) problems.push('no <section id="together"> (putting it together)');
  else if (!/<svg/.test(tog[1])) problems.push("together section has no inline svg map");
}

// Content checks (lessons only): svg accessibility and captions, glossary terms used in the body, options echoing concept text.
let conceptText = "";
if (!drillLike) {
  const stripScripts = (h) => h.replace(/<script[\s\S]*?<\/script>/g, " ");
  const stripL2 = (h) => h.replace(/<(\w+)\b[^>]*class="[^"]*\bl2\b[^"]*"[^>]*>[\s\S]*?<\/\1>/g, " ");
  const plainText = (h) => stripL2(h).replace(/<svg[\s\S]*?<\/svg>/g, " ").replace(/<[^>]+>/g, " ").replace(/&[a-z#0-9]+;/g, " ");
  const mapRanges = ["bigpicture", "together"].map((id) => { const x = html.match(new RegExp('<section[^>]*id="' + id + '"[^>]*>[\\s\\S]*?</section>')); return x ? [x.index, x.index + x[0].length] : null; }).filter(Boolean);
  // A map's nodes are plain sentences (references/lessons.md), so maps get a looser limit than the small pictures.
  checkSvgs((sv) => mapRanges.some(([a, b]) => sv.index >= a && sv.index < b), problems);
  const conceptHtml = [...html.matchAll(/<section[^>]*class="[^"]*\bconcept\b[^"]*"[^>]*>([\s\S]*?)<\/section>/g)].map((m) => m[1]).join(" ");
  conceptText = plainText(conceptHtml);
  // Terms: both English and second-language glossary terms must appear in the page body before the glossary and quiz.
  const bodyHtml = stripScripts(html).replace(/<div[^>]*id="glossary"[^>]*>[\s\S]*?<\/div>/, " ").replace(/<section[^>]*id="glossary"[^>]*>[\s\S]*?<\/section>/, " ");
  const body = plainText(bodyHtml).toLowerCase();
  const bodyAll = bodyHtml.replace(/<svg[\s\S]*?<\/svg>/g, " ").replace(/<[^>]+>/g, " ").replace(/&[a-z#0-9]+;/g, " ");
  const esc = (x) => x.replace(/[.*+?^${}()|[\]\\]/g, "\\$&");
  (Array.isArray(L.glossary) ? L.glossary : []).forEach((g) => {
    const term = ((g && (typeof g.term === "string" ? g.term : g.term && g.term.en)) || "").trim().toLowerCase();
    if (!term) return;
    const re = new RegExp("(?<![a-z0-9])" + esc(term) + "(?:s|es)?(?![a-z0-9])");
    const stem = term.replace(/(ies|es|s)$/, "");
    if (!re.test(body) && !(stem.length > 3 && new RegExp("(?<![a-z0-9])" + esc(stem) + "(?:s|es|ies|y)?(?![a-z0-9])").test(body)))
      problems.push('glossary term "' + term + '" is never used in the page body before the quiz; teach it inline where first used');
    const l2Term = ((g && typeof g.term === "object" && g.term.l2) || "").trim();
    if (l2Term && langs.includes("l2") && !bodyAll.includes(l2Term))
      problems.push('glossary l2 term "' + l2Term + '" is never used in the page body before the quiz; match the prose translation');
  });
}
const wordsOf = (t) => (t.toLowerCase().match(/[a-z0-9]+(?:'[a-z]+)?/g) || []);
const conceptWords = wordsOf(conceptText);
const RUN = 6;
const conceptRuns = new Set();
for (let i = 0; i + RUN <= conceptWords.length; i++) conceptRuns.add(conceptWords.slice(i, i + RUN).join(" "));

// Item text must not give the order away: no numbers, no first/then/finally, no reasons.
const CUE = /^\s*(step\s*)?\d+\s*[.):]|^\s*(first|second|third|next|then|finally|last|lastly)\b|\b(because|since|so that|in order to)\b|因为|所以|以便|为了|首先|然后|最后/i;
if (isTask) {
  const T = L.task && typeof L.task === "object" ? L.task : null;
  if (!T) problems.push("task page has no LESSON.task");
  else langs.forEach((lang) => {
    const tag = lang ? "task (" + lang + ")" : "task";
    if (!pick(T.task, lang)) problems.push(tag + ": no task text");
    ["steps", "checks"].forEach((k) => {
      const items = Array.isArray(T[k]) ? T[k] : [];
      if (!items.length) problems.push(tag + ": no " + k + " (write at least one)");
      items.forEach((it, i) => {
        const t = pick(it, lang);
        if (!t) problems.push(tag + ": " + k + " " + (i + 1) + " has no text");
        else if (/^\s*(step\s*)?\d+\s*[.):]/i.test(t)) problems.push(tag + ": " + k + " " + (i + 1) + " starts with a number; the page numbers nothing, write the action only: \"" + t + "\"");
      });
    });
  });
}
let qn = 0, sn = 0;
L.questions.forEach((q) => {
  const n = q.sample === true ? "sample " + ++sn : "q" + ++qn;
  if (q && "order" in q) {
    const items = Array.isArray(q.order) ? q.order : [];
    if (items.length < 2) problems.push(n + ": order has " + items.length + " item(s); list at least 2 steps in their correct order");
    if (q.sample === true) problems.push(n + ": an order question cannot be a sample");
    langs.forEach((lang) => {
      const tag = lang ? n + " (" + lang + ")" : n;
      const texts = items.map((i) => pick(i, lang));
      if (texts.some((t) => !t) || !pick(q.stem, lang)) problems.push(tag + ": missing text");
      if (!pick(q.why, lang)) problems.push(tag + ": no why");
      texts.forEach((t) => { if (t && CUE.test(t)) problems.push(tag + ": an order item gives away its place (number, first/then/finally or a reason); state only the step: \"" + t + "\""); });
    });
    return;
  }
  if (!Array.isArray(q.options) || !q.options.length) { problems.push(n + ": no options"); return; }
  const need = q.options.filter((o) => o.correct).length;
  const maxOpt = drillLike ? 6 : 5;
  if (q.options.length < 3 || q.options.length > maxOpt) problems.push(n + ": " + q.options.length + " options; write 3 to " + maxOpt);
  if (!drillLike && q.sample !== true) q.options.forEach((o, k) => {
    if (!o.correct) return;
    const w = wordsOf(pick(o.text, langs[0] === null ? null : "en"));
    for (let i = 0; i + RUN <= w.length; i++) if (conceptRuns.has(w.slice(i, i + RUN).join(" "))) { problems.push(n + ": correct option " + (k + 1) + " repeats the concept text (\"" + w.slice(i, i + RUN).join(" ") + "...\"); test a new case instead"); break; }
  });
  if (need === 0) problems.push(n + ": no correct option");
  const declaredSingle = q.single === true || q.multiple === false || q.type === "single";
  if (declaredSingle && need > 1) problems.push(n + ": declared single-choice but " + need + " options are marked correct");
  langs.forEach((lang) => {
    const tag = lang ? n + " (" + lang + ")" : n;
    const texts = q.options.map((o) => pick(o.text, lang));
    if (texts.some((t) => !t) || !pick(q.stem, lang)) problems.push(tag + ": missing text");
    if (q.options.some((o) => !pick(o.why, lang))) problems.push(tag + ": an option has no why");
    const ABBREV = /\b(e\.g|i\.e|vs|U\.S|U\.K|a\.m|p\.m|Dr|Mr|Mrs|Ms|Fig)\./g;
    const sentences = (t) => (t.replace(ABBREV, (a) => a.replace(/\./g, "")).match(/[.!?]["')\]]*(?=\s+[A-Z0-9"'(`]|\s*$)|[。！？]/g) || []).length;
    q.options.forEach((o, k) => {
      const w = pick(o.why, lang), c = sentences(w);
      if (w && (c < (drillLike ? 1 : 2) || c > 4)) problems.push(tag + ": option " + (k + 1) + " why has " + c + " sentences; write two to four (see references/lessons.md)");
    });
    if (texts.some((t) => /\b(all|none) of the above\b/i.test(t))) problems.push(tag + ": all/none of the above");
    if (!L.showCount && /\b(select|choose|pick|which)\s+(the\s+)?(two|three|four|five|[2-5])\b|\(\s*[2-5]\s*(answers|options)\s*\)|选\s*[2-5二三四五]\s*项|[两二三四]项/i.test(pick(q.stem, lang)))
      problems.push(tag + ": stem says how many to pick; the page hides counts (set LESSON.showCount only for a mock that copies the exam's format)");
    if (!L.showCount && /select all that apply|选出所有正确的选项/i.test(pick(q.stem, lang)))
      problems.push(tag + ": stem repeats select-all-that-apply; quiz.js already renders that line");
    const asksWhy = /\bwhy\b|为什么|为何/i.test(pick(q.stem, lang));
    const REASON = /\b(because|since|so that|in order to|to confirm|to verify|which fixes)\b|;\s*that fixes it|\bso\s+\w+\s+(can|will|would|returns|applies)\b|因为|所以|以便|为了|这样就能/i;
    if (!asksWhy) texts.forEach((t) => {
      if (REASON.test(t))
        problems.push(tag + ": option gives a reason; state only the choice: \"" + t + "\"");
    });
  });
});

// Length should not predict the answer in either direction. Record where the correct
// option(s) fall by length in each question, then check the page as a whole.
const rank = (q, lang) => {
  const need = (q.options || []).filter((o) => o.correct).length;
  if (need === 0 || need >= q.options.length) return "middle";
  const order = q.options.map((o) => ({ o, l: len(pick(o.text, lang)) })).sort((x, y) => y.l - x.l);
  const top = order.slice(0, need), bottom = order.slice(-need);
  const above = order[order.length - need - 1], below = order[need];
  if (top.every((x) => x.o.correct) && (!below || top[need - 1].l > below.l)) return "longest";
  if (bottom.every((x) => x.o.correct) && (!above || bottom[0].l < above.l)) return "shortest";
  return "middle";
};
// A review page mixes questions already checked on their own pages, so the length pattern is not re-checked.
if (L.kind !== "review" && !isTask) langs.forEach((lang) => {
  const tag = lang ? "(" + lang + ") " : "";
  const ranks = scored.filter((q) => q.options).map((q) => rank(q, lang));
  const n = ranks.length, cap = Math.ceil(n / 4);
  const count = (r) => ranks.filter((x) => x === r).length;
  const where = (r) => ranks.map((x, i) => (x === r ? "q" + (i + 1) : null)).filter(Boolean).join(" ");
  ["longest", "shortest"].forEach((r) => {
    if (count(r) > cap) problems.push(tag + "correct option is the unique " + r + " in " + count(r) + " of " + n + " questions (" + where(r) + "); at most " + cap);
    if (n >= 6 && count(r) === 0) problems.push(tag + "correct option is never the " + r + "; a reader learns to skip that end, so mix it in");
  });
});

// Concept tags. A page that declares LESSON.concepts (slugs) must tag every scored question with
// one of them (q.concept), and every declared concept needs at least one scored question.
// Free-recall items (LESSON.recall) carry a concept slug too; it is required once a registry exists
// (--registry, or a concept-registry.json next to the page or in its parent folder). Recall ids are "<page>.r<number>".
// Pages written before tagging have no LESSON.concepts; they pass with a note until migrated.
// With --registry <concept-registry.json>, every concept tag on the page must exist in the registry
// (each new lesson page appends its concepts to the registry when it is built; references/concepts.md).
let note = "";
const recallItems = Array.isArray(L.recall) ? L.recall : [];
let autoRegistry = null;
if (!registryPath) {
  const path = require("path");
  const dir = path.dirname(path.resolve(args[0]));
  autoRegistry = [dir, path.dirname(dir)].map((d) => path.join(d, "concept-registry.json")).find((f) => fs.existsSync(f)) || null;
}
const registryExists = !!(registryPath || autoRegistry);
const taskConcept = isTask && L.task && L.task.concept;
if (isTask) {
  if (!taskConcept && registryExists) problems.push("task: no concept slug (task.concept; a registry exists, so every task names its concept)");
  if (taskConcept && Array.isArray(L.concepts) && !L.concepts.includes(taskConcept)) problems.push('task: concept "' + taskConcept + '" is not in LESSON.concepts');
}
if (Array.isArray(L.concepts)) {
  const declared = new Set(L.concepts);
  scored.forEach((q, i) => {
    if (!q.concept) problems.push("q" + (i + 1) + ": no concept slug (q.concept)");
    else if (!declared.has(q.concept)) problems.push("q" + (i + 1) + ': concept "' + q.concept + '" is not in LESSON.concepts');
  });
  if (!drillLike) L.concepts.forEach((c) => { if (!scored.some((q) => q.concept === c)) problems.push('concept "' + c + '" has no scored question'); });
  recallItems.forEach((r, i) => {
    if (r && r.concept && !declared.has(r.concept)) problems.push("recall r" + (i + 1) + ': concept "' + r.concept + '" is not in LESSON.concepts');
  });
} else note = " (note: no LESSON.concepts; questions are untagged, tag them when this page is next edited)";
if (registryExists) recallItems.forEach((r, i) => { if (!r || !r.concept) problems.push("recall r" + (i + 1) + ": no concept slug (recall[].concept; a registry exists, so every recall item names its concept)"); });
if (registryPath) {
  const reg = JSON.parse(fs.readFileSync(registryPath, "utf8"));
  const known = new Set((Array.isArray(reg) ? reg : reg.concepts || []).map((c) => c.slug));
  const tags = new Set([...(Array.isArray(L.concepts) ? L.concepts : []), taskConcept, ...scored.map((q) => q.concept), ...recallItems.map((r) => r && r.concept)].filter(Boolean));
  if (!tags.size) problems.push("page has no concept tags, so nothing can be checked against the registry; tag its questions and add its concepts to the registry");
  const lookup = new Set((Array.isArray(reg) ? reg : reg.concepts || []).filter((c) => c.lookup === true).map((c) => c.slug));
  tags.forEach((c) => { if (lookup.has(c)) problems.push('concept "' + c + '" is marked lookup in the registry; look-up data is not quizzed, so drop the tag'); });
  tags.forEach((c) => { if (!known.has(c)) problems.push('concept "' + c + '" is not in the registry (append it when the page is built)'); });
}

// Interactive diagrams (walkthroughs, explorers, maskLabels): every id they name must exist in the page, and texts need both languages.
{
  const has = (a, v) => html.includes(a + '="' + v + '"');
  // The picture a config entry points at: from its id to the end of that svg, so a node name in another picture does not count.
  const scope = (id) => {
    const o = html.match(new RegExp("<([a-zA-Z0-9]+)\\b[^>]*\\bid=\"" + id.replace(/[.*+?^${}()|[\]\\]/g, "\\$&") + "\""));
    if (!o) return "";
    const rest = html.slice(o.index), end = rest.indexOf("</" + o[1] + ">");
    const body = end < 0 ? rest : rest.slice(0, end + o[1].length + 3);
    if (o[1] === "svg") return body;
    const sv = body.match(/<svg\b[\s\S]*?<\/svg>/);
    return sv ? sv[0] : "";
  };
  const text = (t, where) => langs.forEach((lang) => { if (t != null && !pick(t, lang)) problems.push(where + (lang ? " (" + lang + ")" : "") + ": empty text"); });
  const refs = (where, n, svgId) => {
    if (!((n.nodes || []).length || (n.edges || []).length)) return;
    if (!svgId) { problems.push(where + ': names nodes or edges but the explorer has no "map" to light'); return; }
    const sc = scope(svgId);
    (n.nodes || []).forEach((x) => { if (!sc.includes('data-node="' + x + '"')) problems.push(where + ': node "' + x + '" has no data-node in ' + "picture " + svgId); });
    (n.edges || []).forEach((x) => { if (!sc.includes('data-edge="' + x + '"')) problems.push(where + ': edge "' + x + '" has no data-edge in ' + "picture " + svgId); });
  };
  const pic = (id, where) => { if (has("id", id) && !scope(id)) problems.push(where + ': "' + id + '" holds no <svg> picture'); };
  const need = (t, where) => { if (t == null) problems.push(where + ": missing"); else text(t, where); };
  const box = (id, where) => { if (!has("id", id)) problems.push(where + ': no element with id="' + id + '"'); };
  Object.entries(L.walkthroughs || {}).forEach(([id, w]) => {
    box(id, "walkthrough " + id); pic(id, "walkthrough " + id);
    ((w && w.steps) || []).forEach((st, i) => { refs("walkthrough " + id + " step " + (i + 1), st || {}, id); text((st || {}).note, "walkthrough " + id + " step " + (i + 1) + " note"); });
  });
  Object.entries(L.explorers || {}).forEach(([id, e]) => {
    box(id, "explorer " + id);
    if (e && e.map) { box(e.map, "explorer " + id + " map"); pic(e.map, "explorer " + id + " map"); }
    if (e && e.prompt != null) text(e.prompt, "explorer " + id + " prompt");
    ((e && e.cases) || []).forEach((c, i) => { const w = "explorer " + id + " case " + (i + 1); refs(w, c || {}, e.map); need((c || {}).label, w + " label"); if ((c || {}).summary != null) text(c.summary, w + " summary"); });
  });
  (L.maskLabels || []).forEach((id) => { box(id, "maskLabels " + id); pic(id, "maskLabels " + id); });
  (L.maskLabels || []).forEach((id) => { if (has("id", id) && !scope(id).includes("data-edge-label=")) problems.push("maskLabels " + id + ": no arrow labels (data-edge-label) in that picture"); });
}
if (problems.length) { console.log(problems.join("\n")); process.exit(1); }
console.log("ok: " + scored.length + " scored questions" + (L.questions.length > scored.length ? " and " + (L.questions.length - scored.length) + " sample" : "") + ", no answer cues" + note);
