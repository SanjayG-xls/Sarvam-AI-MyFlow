import { paperTurn, cancelPaperTurn } from "../mosaic/paper.js";
import { exampleText, limitFor } from "./example.mjs";
import { createEffects } from "./effects.mjs";

const $ = selector => document.querySelector(selector);
const $$ = selector => [...document.querySelectorAll(selector)];
const text = (selector, value) => { $(selector).textContent = value; };
const legacyHash = /^#(?:\/?(?:builder|app|workflow|run|approval|settings)(?:[/?=&-]|$))/i;
if (legacyHash.test(location.hash)) location.replace("/app" + location.search + location.hash);

const response = await fetch("/home/samples.json");
if (!response.ok) throw new Error("Prepared examples couldn't load.");
const model = await response.json();
const state = { id: model.defaultScenario, locale: model.defaultLocale, guide: -1, walk: 0 };
const limits = new Map(model.scenarios.map(item => [item.id, item.limit]));
const offsets = new Map();
const scenario = () => model.scenarios.find(item => item.id === state.id);
const range = $("#limit");
const paper = $(".paper");
const graph = $("#diagram");
const result = $("#sample-result");
const wireIn = $("#wire-in");
const wireYes = $("#wire-yes");
const wireNo = $("#wire-no");
const effects = createEffects($(".home [data-sound-switch]"), $("#home-motion"), $("#traveller"), $(".fragments"));
let current;
let measureFrame;
let lastAnnouncement = "";
let settledBranch;
let heroTrace;
function stopPlayback() {
  heroTrace?.disconnect();
  heroTrace = null;
  effects.cancel();
}

function sentence(target, template, render) {
  const pieces = template.split("{limit}");
  const highlight = document.createElement("mark");
  highlight.textContent = render("{limit}");
  target.replaceChildren(render(pieces[0]), highlight, render(pieces[1]));
}
function wire(from, to, container) {
  const a = from.getBoundingClientRect();
  const b = to.getBoundingClientRect();
  const x = a.left + a.width / 2 - container.left;
  const y = a.bottom - container.top;
  const tx = b.left + b.width / 2 - container.left;
  const ty = b.top - container.top;
  const bend = (y + ty) / 2;
  return `M ${x} ${y} C ${x} ${bend} ${tx} ${bend} ${tx} ${ty}`;
}
function measure() {
  const rect = graph.getBoundingClientRect();
  const input = $(".graph-input");
  const rule = $(".graph-rule");
  wireIn.setAttribute("d", wire(input, rule, rect));
  wireYes.setAttribute("d", wire(rule, $(".graph-end.yes"), rect));
  wireNo.setAttribute("d", wire(rule, $(".graph-end.no"), rect));
}
function scheduleMeasure() {
  cancelAnimationFrame(measureFrame);
  measureFrame = requestAnimationFrame(measure);
}
if (typeof ResizeObserver === "function") new ResizeObserver(scheduleMeasure).observe(graph);
window.addEventListener("resize", scheduleMeasure);
document.fonts?.ready.then(scheduleMeasure);
document.fonts?.addEventListener("loadingdone", scheduleMeasure);

const accessibilityCopy = {
  en: ["Lower the limit", "Raise the limit", "Changing the rule leaves the test value untouched."],
  ta: ["வரம்பைக் குறை", "வரம்பை உயர்த்து", "விதியை மாற்றினாலும் சோதனை மதிப்பு மாறாது."],
  hi: ["सीमा कम करें", "सीमा बढ़ाएँ", "नियम बदलने पर जाँच का मान वही रहता है।"],
};
const icons = { classroom: "▤", shop: "▧", leave: "▦" };

function render() {
  const sample = scenario();
  const limit = limits.get(sample.id);
  current = exampleText(model, sample, state.locale, limit);
  const { copy, ui, yes, id, reason, unit, format } = current;
  $("#laboratory").dataset.example = sample.id;
  $("#laboratory").lang = state.locale;
  for (const control of $$("[data-scenario]")) {
    const item = model.scenarios.find(row => row.id === control.dataset.scenario);
    control.setAttribute("aria-pressed", String(sample.id === item.id));
    control.querySelector("[data-title]").textContent = item.copy[state.locale].title;
    control.lang = state.locale;
  }
  for (const target of $$("[data-ui]")) target.textContent = ui[target.dataset.ui];
  sentence($("#sample-sentence"), copy.sentence, format);
  text("#note-icon", icons[sample.id]);
  text("#limit-label", copy.limit);
  text("#limit-output", unit(limit));
  text("#fixed-value", unit(sample.value));
  range.min = sample.min;
  range.max = sample.max;
  range.step = sample.step;
  range.value = limit;
  range.setAttribute("aria-valuetext", unit(limit));
  const [lower, raise, fixed] = accessibilityCopy[state.locale];
  $("#minus").setAttribute("aria-label", lower);
  $("#plus").setAttribute("aria-label", raise);
  $("#minus").disabled = limit === sample.min;
  $("#plus").disabled = limit === sample.max;
  text("#node-input", copy.input);
  text("#node-value", unit(sample.value));
  text("#node-rule", format(copy.condition));
  text("#node-yes", copy.yes);
  text("#node-no", copy.no);
  const outcome = yes ? copy.yes : copy.no;
  graph.setAttribute("aria-label", `${copy.input}: ${unit(sample.value)}. ${format(copy.condition)} ${ui.yes}: ${copy.yes}. ${ui.no}: ${copy.no}. ${ui.result}: ${outcome}.`);
  $(".graph-end.yes").classList.toggle("picked", yes);
  $(".graph-end.no").classList.toggle("picked", !yes);
  wireYes.classList.toggle("selected", yes);
  wireNo.classList.toggle("selected", !yes);
  result.dataset.branch = yes ? "yes" : "no";
  result.dataset.outcome = id;
  text("#outcome", "✓ " + outcome);
  text("#reason", reason);
  text("#comparison", reason);
  text("#fixed-note", fixed);
  $("#hero-rule").lang = state.locale;
  text("#hero-rule", `${copy.limit} · ${unit(limit)}`);
  for (const selector of ["#story-note", "#story-flow", "#walk-sentence", "#walk-condition", "#walk-paths", "#walk-result"]) $(selector).lang = state.locale;
  text("#story-sentence", format(copy.sentence));
  text("#story-rule", format(copy.condition));
  text("#story-yes", `${ui.yes} · ${copy.yes}`);
  text("#story-no", `${ui.no} · ${copy.no}`);
  text("#story-result", reason);
  text("#walk-sentence", format(copy.sentence));
  text("#walk-condition", format(copy.condition));
  text("#walk-operator", sample.op === "gte"
    ? "“At least” includes the cut-off. An equal score passes."
    : "“More than” excludes the cut-off. An equal value follows the No path.");
  text("#walk-paths", `${ui.yes}: ${copy.yes} · ${ui.no}: ${copy.no}`);
  text("#walk-edit", `Original: ${unit(sample.limit)} · Current: ${unit(limit)}`);
  text("#walk-result", reason);
  $("#undo-example").disabled = !offsets.has(sample.id);
  updateGuide();
  scheduleMeasure();
}
function announce() {
  const next = `${$("#outcome").textContent}. ${current.reason}`;
  if (next !== lastAnnouncement) {
    $("#sample-announcement").textContent = next;
    lastAnnouncement = next;
  }
}
function run(playSound = true) {
  measure();
  effects.trace([wireIn, current.yes ? wireYes : wireNo], $(".graph-input"), result,
    current.id === "pass" && settledBranch !== current.id, playSound);
  effects.animate($(".input-wave"), [{ transform: "scaleY(1.6)" }, { transform: "none" }], 160);
  settledBranch = current.id;
  announce();
}
function setLimit(value, settle = false) {
  stopPlayback();
  limits.set(state.id, limitFor(scenario(), value));
  render();
  if (settle) run(false);
}
range.addEventListener("input", () => setLimit(range.value));
range.addEventListener("change", () => {
  effects.animate($("#limit-output"), [{ transform: "scale(1.06)" }, { transform: "none" }], 130);
  run(false);
});
$("#minus").onclick = () => setLimit(limits.get(state.id) - scenario().step, true);
$("#plus").onclick = () => setLimit(limits.get(state.id) + scenario().step, true);
$("#reset").onclick = () => { offsets.delete(state.id); setLimit(scenario().limit, true); };
$("#other").onclick = () => setLimit(current.yes ? scenario().alternateLimit : scenario().limit, true);
$("#run").onclick = () => {
  stopPlayback();
  if (effects.enabled()) {
    const box = graph.getBoundingClientRect();
    if (box.top < 0 || box.bottom > innerHeight) graph.scrollIntoView({ block: "center", behavior: "instant" });
  }
  run();
};
for (const button of $$("[data-scenario]")) button.onclick = () => {
  if (state.id === button.dataset.scenario) return;
  stopPlayback();
  state.id = button.dataset.scenario;
  render();
  effects.animate(paper, [{ opacity: .65, transform: "translateY(4px)" }, { opacity: 1, transform: "none" }], 260);
  effects.tone("select");
  announce();
};
$("#example-language").onchange = event => {
  stopPlayback();
  state.locale = event.target.value;
  render();
  effects.animate($("#sample-sentence"), [{ opacity: .65 }, { opacity: 1 }], 140);
  announce();
};
for (const anchor of $$("[data-play]")) anchor.addEventListener("click", () => {
  stopPlayback();
  requestAnimationFrame(() => {
    $("#example-title").focus({ preventScroll: true });
    if (!effects.enabled() || typeof IntersectionObserver !== "function") { run(false); return; }
    heroTrace = new IntersectionObserver((entries, observer) => {
      if (heroTrace !== observer || !entries.some(entry => entry.isIntersecting)) return;
      observer.disconnect();
      heroTrace = null;
      run(false);
    }, { threshold: .15 });
    heroTrace.observe(graph);
  });
});
function updateGuide() {
  const index = state.guide;
  $("#sample-guide").hidden = index < 0;
  $("#steps").setAttribute("aria-expanded", String(index >= 0));
  const targets = [$("#sample-sentence"), $(".graph-rule"), result];
  targets.forEach((target, i) => target.classList.toggle("guided", i === index));
  if (index < 0) return;
  const labels = [current.ui.sentence, current.ui.rule, current.ui.result];
  const values = [$("#sample-sentence").textContent, $("#node-rule").textContent, current.reason];
  text("#guide-title", `${current.ui.step} ${index + 1} / 3 · ${labels[index]}`);
  text("#guide-detail", values[index]);
  $("#guide-back").disabled = index === 0;
  $("#guide-next").hidden = index === 2;
}
$("#steps").onclick = () => {
  state.guide = 0;
  updateGuide();
  $("#guide-title").focus();
};
function closeGuide() {
  state.guide = -1;
  updateGuide();
  $("#steps").focus();
}
$("#guide-next").onclick = () => { state.guide++; updateGuide(); $("#guide-title").focus(); };
$("#guide-back").onclick = () => { state.guide--; updateGuide(); $("#guide-title").focus(); };
$("#guide-done").onclick = closeGuide;
for (const button of $$("[data-story]")) button.onclick = () => {
  const flow = button.dataset.story === "flow";
  $("#story-note").hidden = flow;
  $("#story-flow").hidden = !flow;
  for (const item of $$("[data-story]")) item.setAttribute("aria-pressed", String(item === button));
  effects.animate(flow ? $("#story-flow") : $("#story-note"),
    [{ opacity: .5, transform: "translateY(8px)" }, { opacity: 1, transform: "none" }], 460);
};
for (const button of $$("[data-walk]")) button.onclick = () => {
  state.walk = Number(button.dataset.walk);
  for (const item of $$("[data-walk]")) item.setAttribute("aria-pressed", String(item === button));
  for (const panel of $$("[data-panel]")) panel.hidden = Number(panel.dataset.panel) !== state.walk;
  effects.animate($("#walk-panel"), [{ opacity: .65, transform: "translateY(4px)" }, { opacity: 1, transform: "none" }], 260);
};
$("#example-edit").onclick = () => {
  offsets.set(state.id, limits.get(state.id));
  setLimit(current.yes ? scenario().alternateLimit : scenario().limit, false);
  announce();
};
$("#undo-example").onclick = () => {
  const previous = offsets.get(state.id);
  offsets.delete(state.id);
  setLimit(previous);
  $("#example-edit").focus();
  announce();
};
for (const pop of $$(".pop")) {
  pop.addEventListener("toggle", () => { if (pop.open) for (const other of $$(".pop")) if (other !== pop) other.open = false; });
  pop.addEventListener("click", event => {
    if (event.target.closest("a")) { pop.open = false; $(event.target.closest("a").hash)?.focus?.(); }
  });
}
document.addEventListener("keydown", event => {
  if (event.key !== "Escape") return;
  const pop = $(".pop[open]");
  if (pop) { pop.open = false; pop.querySelector("summary").focus(); }
  else if (state.guide >= 0) closeGuide();
  stopPlayback();
});
window.addEventListener("pagehide", stopPlayback);
document.addEventListener("visibilitychange", stopPlayback);
for (const detail of $$(".fold")) detail.addEventListener("toggle", () => {
  if (detail.open) for (const body of [...detail.children].slice(1)) effects.animate(body, [{ opacity: .4, transform: "translateY(-3px)" }, { opacity: 1, transform: "none" }], 180);
});
let chapter;
let scrollTimer;
const chapters = [$(".hero"),$("#example"),$("#story"),$("#how"),$("#faq"),$(".invitation")];
const currentChapter = () => chapters.reduce((index,section,i) =>
  section.getBoundingClientRect().top < innerHeight*.5 ? i : index,0);
chapter = currentChapter();
window.addEventListener("scroll", () => {
  clearTimeout(scrollTimer);
  scrollTimer = setTimeout(() => {
    const next = currentChapter();
    if (next === chapter) return;
    const direction = next > chapter ? 1 : -1;
    chapter = next;
    effects.tone("page",direction);
    paperTurn(chapters[next].querySelector("h1,h2"), direction);
  }, 140);
}, {passive:true});
window.addEventListener("pageshow", event => {
  if (event.persisted) chapter = currentChapter();
});
$("#home-motion").addEventListener("change", cancelPaperTurn);
window.addEventListener("pagehide",()=>clearTimeout(scrollTimer));
render();
settledBranch = current.id;
effects.animate($(".hero-art img"), [{ transform: "translateY(10px) rotate(-2deg)", opacity: .7 }, { transform: "none", opacity: 1 }], 500);
$$(".art-tile").forEach((tile, i) => effects.animate(tile, [{ opacity: .4, translate: "0 7px" }, { opacity: 1, translate: "0 0" }], 430, i * 55));
effects.animate($(".hero-wire"), [{ opacity: .25, strokeDashoffset: 20 }, { opacity: 1, strokeDashoffset: 0 }], 570);
const art = $(".hero-art");
art.addEventListener("pointermove", event => {
  if (event.pointerType !== "mouse" || !effects.enabled()) return;
  const box = art.getBoundingClientRect();
  const x = (event.clientX - box.left) / box.width - .5;
  const y = (event.clientY - box.top) / box.height - .5;
  $$(".art-tile").forEach((tile, i) => { tile.style.translate = `${x * (i + 1) * 4}px ${y * (i + 1) * 4}px`; });
});
art.addEventListener("pointerleave", () => $$(".art-tile").forEach(tile => tile.style.removeProperty("translate")));
if (typeof IntersectionObserver === "function") {
  const observer = new IntersectionObserver(entries => {
    for (const entry of entries) {
      if (!entry.isIntersecting) continue;
      effects.animate(entry.target, [{ transform: "translateY(7px)" }, { transform: "none" }], 350);
      observer.unobserve(entry.target);
    }
  }, { threshold: .12 });
  for (const element of $$(".story-card,.walk-panel,.invitation>div")) observer.observe(element);
  new IntersectionObserver(entries => {
    if (entries.some(entry => !entry.isIntersecting)) effects.cancel();
  }).observe(graph);
}
