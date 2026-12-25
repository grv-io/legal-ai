"use strict";

/* Everything from the API or the model is added with textContent, never as HTML. */

const CHANGE_DAY = "2024-07-01";
const ACTS = {
  IPC: { name: "Indian Penal Code, 1860", pdf: "https://www.iitk.ac.in/gc/pdf/IPC_186045.pdf" },
  BNS: { name: "Bharatiya Nyaya Sanhita, 2023", pdf: "https://egazette.gov.in/WriteReadData/2023/250883.pdf" },
};
const EXAMPLES = [
  { label: "A gold chain pulled off in the street", date: "2025-08-05",
    question: "Two men on a bike yanked the gold chain off my mother's neck as she walked home and sped away. What is the punishment?" },
  { label: "Money taken for a job that didn't exist", date: "2024-02-15",
    question: "A man took 50,000 rupees from me by promising a government job that he knew did not exist. What can he get?" },
  { label: "A stranger who wouldn't leave the house", date: "", note: "No date, so either law could apply",
    question: "A stranger walked into my house without permission to pick a fight with my family and refused to leave. What offence is it?" },
  { label: "Riding without a helmet", date: "", note: "Traffic law, which it doesn't cover",
    question: "What is the fine for riding a scooter without a helmet?" },
];
const STARTERS = ["a27", "b13a", "b13b", "b24", "a03", "b37"];      // recordings to begin with, good and bad
const STEPS = {      // what each step is called, and what usually comes after it
  law: ["Picked the law", "Looking for sections that fit"],
  rephrase: ["Put it in legal words", "Looking for sections that fit"],
  search: ["Found sections to read", "Reading them and writing an answer"],
  write: ["Wrote a draft", "Checking each quote against the law"],
  check: ["Checked every quote", "Finishing"],
  retry: ["Trying again", "Working on a second attempt"],
  refuse: ["Stopped, to avoid guessing", "Finishing"],
};

const $ = (id) => document.getElementById(id);
const wide = matchMedia("(min-width: 900px)");
const calm = matchMedia("(prefers-reduced-motion: reduce)");
let current = null;             // the AbortController of the question being answered
let clock = 0;

function el(tag, className, ...children) {
  const node = document.createElement(tag);
  if (className) node.className = className;
  node.append(...children.filter((c) => c !== null && c !== undefined && c !== ""));
  return node;
}
const list = (value) => (Array.isArray(value) ? value : []);
const sectionName = (id) => String(id).replace("-", " ");
const niceDate = (iso) => new Date(iso + "T00:00:00").toLocaleDateString("en-IN", { day: "numeric", month: "long", year: "numeric" });

/* ---------- The two books ---------- */

/** Turn the whole page to the colour of the law in force: red for the IPC, green for the BNS. */
function turnTo(law) {
  document.documentElement.dataset.law = law;
}

function startDial() {
  const dial = $("dial"), first = Date.UTC(2023, 0, 1), dayLength = 864e5;
  const change = (Date.parse(CHANGE_DAY) - first) / dayLength;
  function show() {
    const day = new Date(first + dial.value * dayLength).toLocaleDateString("en-IN",
      { day: "numeric", month: "long", year: "numeric", timeZone: "UTC" });
    const law = dial.value < change ? "IPC" : "BNS";
    const text = law === "IPC" ? "the Indian Penal Code applies" : "the Bharatiya Nyaya Sanhita applies";
    $("day").textContent = day;
    $("day-law").textContent = text;
    dial.setAttribute("aria-valuetext", `${day}, ${text}`);
    turnTo(law);
  }
  show();
  // Once, on arrival: the night the law changed.
  const midnight = setTimeout(() => { dial.value = change; show(); }, 1500);
  for (const type of ["pointerdown", "keydown", "input"]) dial.addEventListener(type, () => clearTimeout(midnight));
  dial.addEventListener("input", show);
}

/* ---------- Finding a quote ---------- */

/** Letters, digits and apostrophes only, in lower case, with a map back to the original text.
    This is the same comparison check.py makes, so every quote it passed is found here. */
function plainWithMap(parts) {
  let plain = "";
  const map = [];
  parts.forEach((part, index) => {
    const straight = part.replace(/[‘’]/g, "'")            // same length, so positions still match
      .replace(/\((?:\d+|[a-z]|[ivx]+)\)/gi, (marker) => " ".repeat(marker.length));
    for (const word of straight.matchAll(/[A-Za-z0-9']+/g)) {
      if (plain) { plain += " "; map.push(null); }
      for (let i = 0; i < word[0].length; i++) map.push([index, word.index + i]);
      plain += word[0].toLowerCase();
    }
  });
  return { plain, map };
}

/** Where the quote sits: one [start, end) or null for each part. */
function findQuote(parts, quote) {
  const { plain, map } = plainWithMap(parts);
  // A quote may skip words with "...". Then mark its longest unbroken piece.
  const pieces = String(quote).split(/\.{3,}|…/).map((piece) => plainWithMap([piece]).plain);
  const wanted = pieces.reduce((longest, piece) => (piece.length > longest.length ? piece : longest), "");
  const spans = parts.map(() => null);
  if (!wanted) return spans;
  let at = ` ${plain} `.indexOf(` ${wanted} `);
  if (at < 0) at = plain.indexOf(wanted);
  if (at < 0) return spans;
  for (const place of map.slice(at, at + wanted.length)) {
    if (!place) continue;
    const [part, offset] = place;
    spans[part] ??= [offset, offset];
    spans[part][1] = offset + 1;
  }
  return spans;
}

/** Fill a node with text[from, to), with the part inside span marked. */
function fillMarked(node, text, span, from = 0, to = text.length) {
  const start = span ? Math.max(span[0], from) : to;
  const end = span ? Math.min(span[1], to) : to;
  if (start >= end) { node.append(text.slice(from, to)); return node; }
  node.append(text.slice(from, start), el("mark", "", text.slice(start, end)), text.slice(end, to));
  return node;
}

/* ---------- Steps ---------- */

function stepDetail({ step, detail }, live) {
  const text = String(detail ?? "");
  if (step === "search") return text.split(", ").map(sectionName).join(", ");
  if (step === "write") return text && live ? `Not checked yet: ${text}` : text;
  return text;
}

function stepRow(entry, live) {
  const name = STEPS[entry.step]?.[0] ?? String(entry.step);
  return el("li", "", el("b", "", name), el("span", "", stepDetail(entry, live)));
}

function showStep(entry) {
  $("steps").append(stepRow(entry, true));
  let next = STEPS[entry.step]?.[1] ?? "Working on it";
  if (entry.step === "check" && /^0 /.test(entry.detail)) next = "Deciding what to do next";
  $("now").textContent = next;
  $("patience").textContent = "";
  $("live").textContent = `${STEPS[entry.step]?.[0] ?? entry.step}. ${next}.`;
}

function startWorking(patience) {
  $("result").replaceChildren();
  $("steps").replaceChildren();
  $("now").textContent = "Reading the question and searching the law";
  $("live").textContent = "Reading the question and searching the law.";
  $("patience").textContent = patience;
  $("working").hidden = false;
  $("go").disabled = true;
  const start = Date.now();
  const tick = () => {
    const seconds = Math.floor((Date.now() - start) / 1000);
    $("clock").textContent = `${seconds} s`;
    if (seconds === 15 && !$("steps").children.length)
      $("patience").textContent = "It answers one question at a time, so another may be ahead of yours.";
  };
  clearInterval(clock);
  clock = setInterval(tick, 1000);
  tick();
  $("working").scrollIntoView({ block: "nearest", behavior: calm.matches ? "auto" : "smooth" });
}

function stopWorking() {
  clearInterval(clock);
  $("working").hidden = true;
  $("go").disabled = false;
  $("live").textContent = "";
  current = null;
}

/** Show the result, and move focus to it unless the reader is busy with something else. */
function showResult(nodes, focusOn) {
  const active = document.activeElement;
  const free = !active || active === document.body || active === $("go") || active === $("stop") || $("demo").contains(active);
  stopWorking();
  $("result").replaceChildren(...nodes);
  if (free) {
    focusOn.tabIndex = -1;
    focusOn.focus({ preventScroll: true });
    $("result").scrollIntoView({ block: "start", behavior: calm.matches ? "auto" : "smooth" });
  } else {
    $("live").textContent = "The answer is ready below.";
  }
}

/* ---------- The answer ---------- */

function row(title, ...body) {
  return el("section", "row", el("h2", "side", title), el("div", "", ...body));
}

/** For a recorded answer: was it right? The answer key travels with the recording. */
function keyRow(answer, key) {
  if (!key) return null;
  const needed = list(key.sections), names = needed.map(sectionName).join(" and ");
  const cited = new Set(list(answer.points).map((p) => p.section));
  const found = needed.filter((id) => cited.has(id)).length;
  const should = `The answer key says ${names}: ${key.fact.replace(/\.$/, "")}.`;
  let verdict, why = should;
  if (!needed.length) {
    verdict = answer.status === "answered" ? "Wrong. It should have said no" : "Right to say no";
    why = key.fact;
  } else if (answer.status !== "answered") verdict = "Wrong. There is an answer";
  else if (!found) verdict = "Wrong section";
  else if (found < needed.length) verdict = "Half right. One section is missing";
  else if (key.mistake) { verdict = "Right section, wrong jail term"; why = `${key.mistake} ${should}`; }
  else verdict = key.stated ? "Right" : "Right section, but the key fact is missing";
  return row("Was it right?", el("p", "judged", verdict), el("p", "why", why));
}

function askedRow(answer, asked, recorded) {
  const parts = [asked.offence_date ? `Date given: ${niceDate(asked.offence_date)}.` : recorded ? "" : "No date entered.",
                 recorded ? "Recorded answer." : ""];
  return row("You asked", el("p", "asked", answer.question || asked.question), el("p", "small", parts.filter(Boolean).join(" ")));
}

function lawRow(answer) {
  const law = list(answer.law);
  const both = law.length !== 1;
  const heading = el("h2", "", both ? "Either law could apply" : `The ${ACTS[law[0]]?.name ?? law[0]} applies`);
  const side = (act, dates) => el("div", law.includes(act) ? "on" : "", el("b", "", ACTS[act].name), dates);
  const node = el("section", "row", el("p", "side", "The law"),
    el("div", "lawline", heading, el("p", "why", answer.law_reason),
      el("div", "line", side("IPC", "Until 30 June 2024"), side("BNS", "From 1 July 2024"))));
  return { node, heading };
}

function sourcePanel() {
  const node = el("div", "source");
  node.id = "source";
  node.setAttribute("role", "region");
  node.setAttribute("aria-label", "The section this point comes from");
  let shown = null;

  function show(point, section) {
    if (!section) {
      node.replaceChildren(el("h3", "", sectionName(point.section)), el("p", "text", `“${point.quote}”`));
      shown = null;
      return;
    }
    const notes = list(section.notes);
    const [textSpan, titleSpan, ...noteSpans] = findQuote([section.text, section.title, ...notes], point.quote);

    const act = ACTS[section.act];
    const title = fillMarked(el("h3", "", `${section.number}. `), section.title, titleSpan);
    const meta = el("p", "meta");
    if (act && section.page) {
      const link = el("a", "", `Page ${section.page} of the official PDF`);
      link.href = `${act.pdf}#page=${Number(section.page)}`;
      link.rel = "noopener";
      link.target = "_blank";
      link.append(el("span", "sr", " (opens in a new tab)"));
      meta.append(link);
    }
    const text = el("div", "text");
    text.tabIndex = 0;
    text.setAttribute("role", "group");
    text.setAttribute("aria-label", "Full text of the section");
    let from = 0;
    for (const line of section.text.split("\n")) {
      const kind = /^\([a-z]{1,4}\)/.test(line) ? "clause" : "";
      text.append(fillMarked(el("p", kind), section.text, textSpan, from, from + line.length));
      from += line.length + 1;
    }
    const scroll = shown === section.id ? node.querySelector(".text").scrollTop : 0;
    node.replaceChildren(el("p", "act", act?.name ?? section.act), title, meta,
      ...notes.map((note, i) => fillMarked(el("p", "note", el("b", "", "Note: ")), note, noteSpans[i])), text);
    text.scrollTop = scroll;
    const mark = text.querySelector("mark");
    if (mark) {
      const top = Math.max(0, mark.offsetTop - text.clientHeight / 4);
      text.scrollTo({ top, behavior: shown === section.id && !calm.matches ? "smooth" : "auto" });
    }
    shown = section.id;
  }
  return { node, show };
}

function pointsRow(answer) {
  const sections = new Map(list(answer.sections).map((s) => [s.id, s]));
  const panel = sourcePanel();
  const left = el("div", "points");
  const pair = el("div", "pair", left, panel.node);
  const buttons = [];
  let active = null, waiting = 0;

  function place() {
    if (wide.matches || !active) pair.append(panel.node);
    else active.button.after(panel.node);
    panel.node.hidden = !active;
  }
  function open(item) {
    clearTimeout(waiting);
    if (item && item === active) return;
    const before = item?.button.getBoundingClientRect().top;
    active = item;
    for (const b of buttons) b.setAttribute("aria-expanded", String(b === item?.button));
    place();
    if (!item) return;
    panel.show(item.point, sections.get(item.point.section));
    // On a phone the panel above has just closed. Keep the tapped point where it was.
    if (!wide.matches && pair.isConnected) window.scrollBy(0, item.button.getBoundingClientRect().top - before);
  }

  function addPoints(points, start) {
    const ol = el("ol", "");
    points.forEach((point, i) => {
      const title = sections.get(point.section)?.title;
      const button = el("button", "point", el("span", "n", String(start + i)), el("span", "t", point.text),
        el("span", "ref", `${sectionName(point.section)}${title ? `, ${title}` : ""}`));
      button.type = "button";
      button.setAttribute("aria-expanded", "false");
      button.setAttribute("aria-controls", "source");
      const item = { button, point };
      button.addEventListener("click", () => open(!wide.matches && active === item ? null : item));
      button.addEventListener("pointerenter", (e) => {
        clearTimeout(waiting);
        if (e.pointerType === "mouse" && wide.matches) waiting = setTimeout(() => open(item), 120);
      });
      button.addEventListener("pointerleave", () => clearTimeout(waiting));
      buttons.push(button);
      item.first = buttons.length === 1;
      if (item.first) addPoints.first = item;
      ol.append(el("li", "", button));
    });
    left.append(ol);
  }

  const points = list(answer.points);
  const law = list(answer.law);
  if (law.length > 1) {
    let start = 1;
    for (const [act, when] of [["IPC", "If it happened before 1 July 2024"], ["BNS", "If it happened on or after 1 July 2024"]]) {
      const mine = points.filter((p) => String(p.section).startsWith(act));
      left.append(el("h3", "", when));
      if (mine.length) addPoints(mine, start);
      else left.append(el("p", "small", `This answer has no proven point from the ${act}.`));
      start += mine.length;
    }
  } else {
    addPoints(points, 1);
  }
  const onResize = () => (pair.isConnected ? place() : wide.removeEventListener("change", onResize));
  wide.addEventListener("change", onResize);
  return { node: row("What it says", pair), openFirst: () => addPoints.first && open(addPoints.first) };
}

function fold(title, ...body) {
  return el("details", "fold", el("summary", "", title), el("div", "in", ...body));
}

function removedFold(answer) {
  const removed = list(answer.removed);
  if (!removed.length) return null;
  const one = removed.length === 1;
  const items = removed.map((p) => el("li", "", el("s", "", p.text), ...list(p.problems).map((x) => el("p", "", x))));
  return fold(one ? "1 point was removed because it couldn't be proven" : `${removed.length} points were removed because they couldn't be proven`,
    el("ul", "struck", ...items));
}

function traceFold(answer) {
  const steps = el("ol", "steps", ...list(answer.trace).map((entry) => stepRow(entry, false)));
  const took = Number.isFinite(answer.seconds) ? el("p", "small", `It took ${answer.seconds} seconds.`) : null;
  return fold(answer.status === "answered" ? "How this answer was made" : "What it tried", steps, took);
}

function showAnswer(answer, asked, recorded) {
  const nodes = [askedRow(answer, asked, recorded)];
  const judged = recorded ? keyRow(answer, asked.key) : null;
  const law = list(answer.law);
  turnTo(law.length === 1 ? law[0] : "both");
  if (answer.status === "answered") {
    const place = lawRow(answer);
    const points = pointsRow(answer);
    points.node.lastChild.append(...[removedFold(answer), traceFold(answer)].filter(Boolean));
    const warnings = list(answer.warnings);
    const warned = warnings.length ? row("Before you rely on this", ...warnings.map((text) => el("p", "warning", text))) : null;
    nodes.push(...[place.node, judged, warned, points.node].filter(Boolean));
    place.node.classList.add("answer");
    showResult(nodes, place.heading);
    points.openFirst();
  } else {
    const message = el("p", "verdict", answer.message || "It couldn't prove an answer, so it didn't give one.");
    nodes.push(...[row("No answer", message, removedFold(answer), traceFold(answer)), judged].filter(Boolean));
    showResult(nodes, message);
  }
}

function showProblem(text, again) {
  const message = el("p", "verdict", text);
  const button = el("button", "plain", "Try again");
  button.type = "button";
  button.addEventListener("click", again);
  showResult([row("That didn't work", message, button)], message);
}

/* ---------- Asking ---------- */

async function* readLines(body) {
  const reader = body.getReader();
  const decoder = new TextDecoder();
  let rest = "";
  while (true) {
    const { done, value } = await reader.read();
    rest += done ? decoder.decode() : decoder.decode(value, { stream: true });
    const lines = rest.split("\n");
    rest = done ? "" : lines.pop();
    for (const line of lines) if (line.trim()) yield JSON.parse(line);
    if (done) return;
  }
}

async function ask(asked) {
  current?.abort();
  const control = current = new AbortController();
  const again = () => ask(asked);
  const mine = () => current === control;
  startWorking("This usually takes 10 to 20 seconds.");
  try {
    const reply = await fetch("api/ask", {
      method: "POST", signal: control.signal,
      headers: { "Content-Type": "application/json" }, body: JSON.stringify(asked),
    });
    if (!mine()) return;
    if (reply.status === 422) return showProblem("The question must be 5 to 600 characters long, and the date must be a real one. Change it and ask again.", again);
    if (reply.status === 429) return showProblem("That's a lot of questions in a short time. Please wait a minute, then try again.", again);
    if (!reply.ok || !reply.body) return showProblem("The service had a problem and couldn't answer. Please try again in a moment.", again);
    for await (const event of readLines(reply.body)) {
      if (!mine()) return;
      if (event.type === "step") showStep(event);
      else if (event.type === "answer") return showAnswer(event, asked, false);
      else if (event.type === "error") return showProblem(event.message || "Something went wrong on our side.", again);
    }
    if (mine()) showProblem("The connection ended before the answer arrived. Please try again.", again);
  } catch (error) {
    if (!mine() || error.name === "AbortError") return;
    console.error(error);
    showProblem("The service can't be reached. Check your connection and try again.", again);
  }
}

/* ---------- Recorded answers ---------- */

async function replay(entry) {
  current?.abort();
  const control = current = new AbortController();
  startWorking("Replaying a recording, faster than it really ran.");
  for (const event of list(entry.events)) {
    if (event.type === "step") {
      await new Promise((done) => setTimeout(done, 550));
      if (current !== control) return;
      showStep(event);
    } else {
      await new Promise((done) => setTimeout(done, 550));
      if (current !== control) return;
      if (event.type === "answer") return showAnswer(event, entry, true);
      return showProblem(event.message || "This recording ended with an error.", () => replay(entry));
    }
  }
  if (current === control) showProblem("This recording has no answer in it.", () => replay(entry));
}

async function startDemo() {
  $("demo").hidden = false;
  let entries = [];
  try {
    const reply = await fetch("demo.json");
    if (reply.ok) entries = list(await reply.json());
  } catch (error) { console.error(error); }
  if (!entries.length) {
    $("picks").replaceWith(el("p", "", "The recorded answers couldn't be loaded. Please reload the page."));
    return;
  }
  const rest = $("peek").textContent;
  const openCase = (button, entry) => {
    for (const b of $("demo").querySelectorAll("[aria-current]")) b.removeAttribute("aria-current");
    button.setAttribute("aria-current", "true");
    replay(entry);
  };
  const spines = [], starters = [];
  for (const entry of entries) {
    const answer = list(entry.events).at(-1) ?? {};
    const law = list(answer.law);
    const kind = answer.status !== "answered" ? "none" : law.length === 1 ? law[0] : "both";
    const cited = list(answer.points)[0]?.section;
    const spine = el("button", `book ${kind}`, el("span", "", cited ? cited.split("-")[1] : ""));
    spine.type = "button";
    spine.tabIndex = spines.length ? -1 : 0;            // one Tab stop; the arrow keys move along the shelf
    spine.style.setProperty("--tall", String(Math.min(1, entry.question.length / 260)));
    spine.setAttribute("aria-label", `${entry.question} ${cited ? `It cited ${sectionName(cited)}.` : "It gave no answer."}`);
    const peek = () => { $("peek").textContent = entry.question; };
    spine.addEventListener("pointerenter", peek);
    spine.addEventListener("focus", peek);
    spine.addEventListener("click", () => openCase(spine, entry));
    spines.push(spine);
    $("picks").append(spine);
    if (STARTERS.includes(entry.id)) {
      const button = el("button", kind, el("b", "", entry.question),
        el("small", "", cited ? `Cites ${[...new Set(answer.points.map((p) => sectionName(p.section)))].slice(0, 2).join(" and ")}` : "It said no"));
      button.type = "button";
      button.addEventListener("click", () => openCase(button, entry));
      starters[STARTERS.indexOf(entry.id)] = el("li", "", button);
    }
  }
  $("starters").append(...starters.filter(Boolean));
  $("picks").addEventListener("pointerleave", () => { $("peek").textContent = rest; });
  $("picks").addEventListener("keydown", (e) => {
    const move = { ArrowRight: 1, ArrowDown: 1, ArrowLeft: -1, ArrowUp: -1 }[e.key];
    const at = spines.indexOf(document.activeElement);
    if (!move || at < 0) return;
    e.preventDefault();
    const next = spines[(at + move + spines.length) % spines.length];
    spines[at].tabIndex = -1;
    next.tabIndex = 0;
    next.focus();
  });
}

/* ---------- The form ---------- */

function setProblem(text) {
  $("question-error").textContent = text;
  $("question-error").hidden = !text;
  $("question").setAttribute("aria-invalid", String(Boolean(text)));
}

function refreshForm() {
  const length = $("question").value.length;
  $("count").hidden = length < 450;
  $("count").textContent = `${600 - length} characters left`;
  const date = $("date").value;
  $("date-hint").textContent = !date ? "If you don't know, leave it empty."
    : date < CHANGE_DAY ? "The IPC was the law on this date." : "The BNS is the law for this date.";
}

function startForm() {
  $("ask").hidden = false;
  for (const example of EXAMPLES) {
    const button = el("button", "", el("b", "", example.label), el("small", "", example.note ?? niceDate(example.date)));
    button.type = "button";
    button.addEventListener("click", () => {
      $("question").value = example.question;
      $("date").value = example.date;
      setProblem("");
      refreshForm();
      $("question").focus();
    });
    $("examples").append(el("li", "", button));
  }
  $("question").addEventListener("input", () => { setProblem(""); refreshForm(); });
  $("question").addEventListener("keydown", (e) => {
    if (e.key === "Enter" && (e.ctrlKey || e.metaKey)) { e.preventDefault(); $("form").requestSubmit(); }
  });
  $("date").addEventListener("input", refreshForm);
  $("form").addEventListener("submit", (e) => {
    e.preventDefault();
    if (current) return;
    const question = $("question").value.trim();
    if (question.length < 5) {
      setProblem("Write a sentence about what happened first.");
      $("question").focus();
      return;
    }
    if ($("date").validity.badInput) {
      $("date-hint").textContent = "This date isn't complete. Finish it or clear it.";
      $("date").focus();
      return;
    }
    ask({ question, offence_date: $("date").value || null });
  });
  refreshForm();
}

async function serviceIsUp() {
  try {
    const reply = await fetch("api/health", { signal: AbortSignal.timeout(6000) });
    return reply.ok && (await reply.json()).ok === true;
  } catch { return false; }
}

$("stop").addEventListener("click", () => {
  current?.abort();
  stopWorking();
  $("live").textContent = "Stopped.";
  ($("demo").hidden ? $("question") : $("demo").querySelector("[aria-current]"))?.focus();
});
startDial();
$("begin").addEventListener("click", (e) => {
  e.preventDefault();
  ($("demo").hidden ? $("ask") : $("demo")).scrollIntoView({ behavior: calm.matches ? "auto" : "smooth" });
});
serviceIsUp().then((up) => (up ? startForm() : startDemo()));
