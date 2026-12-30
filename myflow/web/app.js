"use strict";
const $ = (selector) => document.querySelector(selector);
const clone = (value) => structuredClone(value);
const state = {page:"builder", graph:null, saved:null, selected:"approval", preview:null,
  past:[], future:[], templates:[], scale:1, token:"", recorder:null, creating:false,
  clarification:null};
let audio;
let cancelNodeDrag;
const preferences = {
  getItem(key) { try { return localStorage.getItem(key); } catch { return null; } },
  setItem(key, value) { try { localStorage.setItem(key, value); } catch {} },
};
const spoken = new Map();
const labelTranslations = new Map();
let micTimer;
let clips = [];
const glyph = {form:"▤",manual:"▷",approval:"♙",decision:"◇",score_check:"◇",notify:"➤",record:"▣",delay:"◷",end:"■"};

function element(tag, content, className) {
  const item = document.createElement(tag);
  if (content) item.textContent = content;
  if (className) item.className = className;
  return item;
}
function button(label, action, className, cursor) {
  const item = element("button", label, className);
  item.type = "button";
  if (cursor) item.dataset.mfCursor = cursor;
  item.addEventListener("click", () => perform(action));
  return item;
}
function live() { return Boolean(state.accountLive || state.token || state.localReviewer); }
function notice(message = "") { $("#notice").textContent = message; }
async function perform(action) {
  try { await action(); }
  catch (error) { notice(error.message); }
}
let csrfPromise;
const pendingIntents = new Map();
async function payloadKey(path, data) {
  const encode = value => new TextEncoder().encode(value);
  const hash = async bytes => Array.from(new Uint8Array(await crypto.subtle.digest("SHA-256",bytes)),
    byte => byte.toString(16).padStart(2,"0")).join("");
  const payload = data instanceof FormData
    ? await Promise.all(Array.from(data, async ([name,value]) =>
        [name,typeof value === "string" ? value : [value.type,await hash(await value.arrayBuffer())]]))
    : data;
  return hash(encode(JSON.stringify([path,payload])));
}
async function api(path, data) {
  const headers = {};
  const paid = path.startsWith("live/");
  let intent;
  if (state.token) headers["X-Myflow-Token"] = state.token;
  if (data && state.member) {
    csrfPromise ??= fetch("/api/auth/csrf", {cache:"no-store"})
      .then(async response => {
        if (!response.ok) throw new Error("Could not verify this request. Try again.");
        return (await response.json()).csrf;
      }).catch(error => { csrfPromise=null; throw error; });
    headers["X-MyFlow-CSRF"] = await csrfPromise;
  }
  if (paid && state.member) {
    if (state.memberBalance == null) throw new Error("Checking credits. Open the credit menu to retry.");
    if (!state.memberBalance) throw new Error("No MyFlow credits left. Try a free example or wait for your refill.");
    intent = await payloadKey(path,data);
    if (!pendingIntents.has(intent)) {
      if (pendingIntents.size >= 24) pendingIntents.delete(pendingIntents.keys().next().value);
      pendingIntents.set(intent,crypto.randomUUID());
    }
    headers["Idempotency-Key"] = pendingIntents.get(intent);
  }
  if (data && !(data instanceof FormData)) {
    headers["Content-Type"] = "application/json";
    data = JSON.stringify(data);
  }
  try {
    const response = await fetch("/api/" + path, {method:data ? "POST" : "GET", headers, body:data, cache:"no-store"});
    // A proxy or backend failure may return plain text or an HTML error page.
    // Never display its raw body or accidentally treat an invalid success as valid.
    const result = await response.json().catch(() => null);
    if (!response.ok) {
      if (response.status === 401 && state.member) location.replace("/auth");
      if (response.status === 403) csrfPromise = null;
      const detail = result?.detail;
      if (intent && response.status < 500 && response.status !== 409) pendingIntents.delete(intent);
      const message = Array.isArray(detail) ? detail.map(issue => issue.msg).join(". ")
        : typeof detail === "object" && detail ? detail.message || "No MyFlow credits left." : detail;
      const error = new Error(message || (response.status >= 500 ? "MyFlow is temporarily unavailable. Please try again shortly." : "The request failed"));
      error.status = response.status;
      error.detail = detail;
      throw error;
    }
    if (result === null) throw new Error("MyFlow returned an unexpected response. Please try again shortly.");
    if (intent) pendingIntents.delete(intent);
    return result;
  } finally {
    if (paid) void window.refreshMemberCredits?.();
  }
}
function completeOnboarding() {
  if (state.member) void api("me/tour",{}).catch(error => notice(error.message));
  else preferences.setItem("myflow-onboarding-v1","done");
}
function change(graph) {
  state.past.push(clone(state.graph));
  state.future = [];
  state.graph = graph;
  state.preview = null;
  state.clarification = null;
  render();
}
function loadGraph(graph, saved = null) {
  if (!Array.isArray(graph?.nodes) || !graph.nodes.length || !Array.isArray(graph.edges)) {
    throw new Error("This workflow could not be loaded. Try another template or refresh MyFlow.");
  }
  if (typeof closeCreation === "function") closeCreation();
  state.graph = clone(graph);
  state.saved = saved;
  state.past = [];
  state.future = [];
  state.selected = graph.nodes.find(node => node.kind === "approval")?.id || graph.nodes[0].id;
  state.preview = null;
  state.clarification = null;
  state.creating = false;
  openPage("builder");
}
function positionGraph() {
  const positions = {};
  const walk = (id, x, y) => {
    if (positions[id]) return;
    const node = state.graph.nodes.find(item => item.id === id);
    if (!node) return;
    positions[id] = {x:node.x ?? x,y:node.y ?? y};
    const edges = state.graph.edges.filter(edge => edge.source === id);
    for (const edge of edges) {
      const offset = edge.branch === "yes" ? -155 : edge.branch === "no" ? 155 : 0;
      walk(edge.target, x + offset, y + 110);
    }
  };
  const trigger = state.graph.nodes.find(node => ["manual","form"].includes(node.kind));
  if (trigger) walk(trigger.id, 222, 74);
  state.graph.nodes.forEach((node, index) => {
    positions[node.id] ??= {x:node.x ?? 40,y:node.y ?? (80 + index * 95)};
  });
  return positions;
}
function svg(tag, attrs) {
  const item = document.createElementNS("http://www.w3.org/2000/svg",tag);
  Object.entries(attrs).forEach(([key,value]) => item.setAttribute(key,value));
  return item;
}
function renderGraph() {
  cancelNodeDrag?.();
  const positions = positionGraph();
  const width = Math.max(720,...Object.values(positions).map(p => p.x + 292));
  const height = Math.max(520,...Object.values(positions).map(p => p.y + 92));
  const view = $("#graph");
  view.style.width = width + "px";
  view.style.height = height + "px";
  state.scale = Math.min(1,Math.max(.72,$("#canvas").clientWidth / width));
  view.style.zoom = state.scale;
  const layer = $("#edges");
  const defs = svg("defs",{});
  const marker = svg("marker",{id:"arrow",markerWidth:8,markerHeight:8,refX:7,refY:4,orient:"auto"});
  marker.append(svg("polygon",{points:"0,0 8,4 0,8"}));
  defs.append(marker);
  layer.replaceChildren(defs);
  for (const edge of state.graph.edges) {
    const a = positions[edge.source], b = positions[edge.target];
    if (!a || !b) continue;
    const x1 = a.x+138, x2 = b.x+138, y1 = a.y+76, y2 = b.y-5, mid = (y1+y2)/2;
    layer.append(svg("path",{d:`M ${x1} ${y1} V ${mid} H ${x2} V ${y2}`,"marker-end":"url(#arrow)"}));
    if (edge.branch) {
      const label = svg("text",{x:x2+9,y:mid-3});
      label.textContent = edge.branch === "yes" ? "Yes" : "No";
      layer.append(label);
    }
  }
  $("#nodes").replaceChildren(...state.graph.nodes.map(node => {
    const p = positions[node.id];
    const card = button("", () => {
      state.selected = node.id;
      state.preview = null;
      document.querySelectorAll(".node").forEach(item => item.classList.toggle("selected",item.dataset.id === node.id));
      inspector();
      window.dispatchEvent(new Event("myflow:node-selected"));
    }, "node" + (node.id === state.selected ? " selected" : ""));
    card.dataset.mfCursor = "move";
    card.dataset.kind = node.kind;
    card.dataset.id = node.id;
    const incoming = state.graph.edges.filter(edge => edge.target === node.id);
    if (incoming.length && incoming.every(edge => edge.branch === "no")) card.dataset.branch = "no";
    card.style.left = p.x + "px";
    card.style.top = p.y + "px";
    const icon = element("span",glyph[node.kind],"icon");
    icon.setAttribute("aria-hidden","true");
    const words = element("span");
    words.append(element("strong",node.label),element("small",node.detail));
    card.append(icon,words);
    card.addEventListener("pointerdown",event => {
      if (event.button !== 0 || cancelNodeDrag) return;
      const { pointerId, clientX, clientY } = event;
      const listeners = new AbortController();
      const options = { signal: listeners.signal };
      let moved = false;
      let { x, y } = p;

      const finish = (commit) => {
        listeners.abort();
        cancelNodeDrag = null;
        delete document.body.dataset.mfDragging;
        if (card.hasPointerCapture(pointerId)) card.releasePointerCapture(pointerId);
        if (!moved) return;
        if (commit) {
          const next = clone(state.graph);
          Object.assign(next.nodes.find(item => item.id === node.id), { x, y });
          change(next);
        } else {
          card.style.left = p.x + "px";
          card.style.top = p.y + "px";
        }
      };
      cancelNodeDrag = () => finish(false);
      window.addEventListener("pointermove", (event) => {
        if (event.pointerId !== pointerId) return;
        const dx = event.clientX - clientX;
        const dy = event.clientY - clientY;
        if (!moved) {
          if (Math.hypot(dx, dy) < 6) return;
          moved = true;
          card.setPointerCapture(pointerId);
          document.body.dataset.mfDragging = "";
        }
        x = Math.max(0, Math.round((p.x + dx / state.scale) / 8) * 8);
        y = Math.max(56, Math.round((p.y + dy / state.scale) / 8) * 8);
        card.style.left = x + "px";
        card.style.top = y + "px";
      }, options);
      window.addEventListener("pointerup", event => {
        if (event.pointerId === pointerId) finish(true);
      }, options);
      for (const target of [window, card]) {
        target.addEventListener(target === window ? "pointercancel" : "lostpointercapture", event => {
          if (event.pointerId === pointerId) finish(false);
        }, options);
      }
      window.addEventListener("blur", cancelNodeDrag, options);
      window.addEventListener("keydown", event => {
        if (event.key === "Escape") finish(false);
      }, options);
    });
    return card;
  }));
}
function field(parent, label, value="", max=100) {
  const group = element("label",label);
  const input = element("input");
  input.value = value;
  input.maxLength = max;
  group.append(input);
  parent.append(group);
  return input;
}
function differences(before, after) {
  const changes = [];
  const old = new Map((before?.nodes || []).map(node => [node.id,node]));
  for (const node of after.nodes) {
    const prior = old.get(node.id);
    if (!prior) changes.push("Add " + node.label);
    else if (JSON.stringify(prior) !== JSON.stringify(node)) changes.push(prior.label + " → " + node.label);
    old.delete(node.id);
  }
  old.forEach(node => changes.push("Remove " + node.label));
  const key = edge => `${edge.source} → ${edge.target}${edge.branch ? " ("+edge.branch+")" : ""}`;
  const previous = (before?.edges || []).map(key);
  const next = after.edges.map(key);
  previous.filter(edge => !next.includes(edge)).forEach(edge => changes.push("Disconnect " + edge));
  next.filter(edge => !previous.includes(edge)).forEach(edge => changes.push("Connect " + edge));
  return changes;
}
function inspector() {
  const panel = $("#inspector");
  panel.replaceChildren(element("h2",state.preview ? "Review change" : state.clarification ?
    "Clarify workflow" : "Step inspector"));
  if (state.clarification) {
    const list=element("ul",null,"preview");
    state.clarification.questions.forEach(question=>list.append(element("li",question)));
    const form=element("form",null,"fields");
    const answer=field(form,"Your answer",state.clarification.answer || "",3000);
    answer.placeholder="Type your clarification";
    answer.required=true;
    answer.addEventListener("input",()=>{state.clarification.answer=answer.value;});
    form.addEventListener("submit",event=>{
      event.preventDefault();
      $("#instruction").value=answer.value;
      $("#dock").requestSubmit();
    });
    const submit=element("button","Submit answer","primary");
    submit.type="submit";
    form.append(submit);
    panel.append(list,form,button("Discard",()=>{
      state.clarification=null;
      notice();
      inspector();
    }));
    return;
  }
  if (state.preview) {
    const {graph, summary} = state.preview;
    const list = element("ul",null,"preview");
    differences(state.creating ? null : state.graph, graph).forEach(text => list.append(element("li",text)));
    panel.append(element("p",summary),list,button("Confirm change",() => {
      if (state.creating) loadGraph(graph);
      else change(graph);
      notice("Workflow change applied");
    },"primary"),button("Discard",() => {state.preview=null;inspector();}));
    if (live() && summary) panel.append(button("Read summary",async () => {
      if (audio && !audio.paused) {audio.pause();return;}
      if (state.recorder?.state === "recording") throw new Error("Stop recording before playing speech");
      const text=summary.slice(0,180);
      const language=$("#language").value;
      const cacheKey=language+"\n"+text;
      if (!spoken.has(cacheKey)) {
        if (!window.confirm("Send this summary to Sarvam for speech playback? This uses 1 credit.")) return;
        spoken.set(cacheKey,(await api("live/speak",{text,language})).audio);
      }
      audio=new Audio("data:audio/wav;base64,"+spoken.get(cacheKey));
      window.myflowHush?.();
      await audio.play();
    }));
    return;
  }
  const node = state.graph.nodes.find(item => item.id === state.selected);
  if (!node) return;
  panel.append(element("h3",node.label),element("p",node.kind === "approval" ?
    "Pause the run until someone records a decision in Approvals." : node.detail || node.kind));
  const fields = element("div",null,"fields");
  const label = field(fields,"Step name",node.label);
  const detail = field(fields,"Description",node.detail,400);
  const delay = node.kind === "delay" ? field(fields,"Delay in seconds",String(node.seconds),4) : null;
  const threshold = node.kind === "score_check" ? field(fields,"Pass percentage",String(node.threshold),6) : null;
  const paths = state.graph.edges.filter(edge => edge.source === node.id);
  const targets = paths.map(edge => field(fields,edge.branch ? edge.branch + " path (step ID)" : "Next step ID",edge.target,40));
  panel.append(fields,element("p","Step ID: " + node.id),button("Apply step edits",async () => {
    if (!label.value.trim()) throw new Error("Enter a step name");
    const graph = clone(state.graph);
    const selected = graph.nodes.find(item => item.id === node.id);
    if (delay && (!/^\d+$/.test(delay.value) || Number(delay.value)>3600)) {
      throw new Error("Enter a delay from 0 to 3600 seconds");
    }
    for (const target of targets) {
      if (!graph.nodes.some(item => item.id === target.value) || target.value === node.id) {
        throw new Error("Choose an existing step ID other than this step");
      }
    }
    Object.assign(selected,{label:label.value.trim(),detail:detail.value});
    if (delay) selected.seconds = Number(delay.value);
    if (threshold) {
      const percentage=Number(threshold.value);
      if (!threshold.value.trim() || !Number.isFinite(percentage) || percentage<0 || percentage>100) {
        throw new Error("Enter a pass percentage from 0 to 100");
      }
      selected.threshold=percentage;
      if (label.value === node.label && /^Score at least [\d.]+%\?$/.test(node.label)) {
        selected.label=`Score at least ${percentage}%?`;
      }
    }
    graph.edges.filter(edge => edge.source === node.id).forEach((edge,index) => edge.target=targets[index].value);
    change(await api("validate",graph));
  },null,"edit"));
  panel.append(button("Save draft",() => save(false)),button("Rename workflow",rename));
  if (live()) {
    let target;
    panel.append(button("Translate English step label",()=>dialog("Translate step label","Translate",fields=>{
      target=element("select");
      target.setAttribute("aria-label","Translation language");
      const languages={"hi-IN":"Hindi","ta-IN":"Tamil","te-IN":"Telugu","bn-IN":"Bengali",
        "kn-IN":"Kannada","ml-IN":"Malayalam","mr-IN":"Marathi","gu-IN":"Gujarati",
        "pa-IN":"Punjabi","od-IN":"Odia"};
      for (const [code,name] of Object.entries(languages)) {
        const option=element("option",name);option.value=code;target.append(option);
      }
      fields.append(element("p","Send the selected label to Sarvam. The translation is for display in this preview."),target);
    },async()=>{
      const key=JSON.stringify([node.label,target.value]);
      if (!labelTranslations.has(key)) {
        const result=await api("live/translate-label",{label:node.label,target:target.value});
        labelTranslations.set(key,result.translation);
      }
      if (state.selected===node.id && state.page==="builder") {
        const translated=element("p",labelTranslations.get(key),"preview");
        translated.lang=target.value;
        panel.querySelector(".preview")?.remove();
        panel.append(translated);
      }
    })));
  }
}
function render() {
  if (state.page !== "builder" || !state.graph) return;
  $("#title").textContent = state.graph.title;
  $("#undo").disabled = !state.past.length;
  $("#redo").disabled = !state.future.length;
  renderGraph();
  inspector();
}
async function save(publish) {
  state.saved = await api("workflows",{graph:state.graph,id:state.saved?.id || null,
    revision:state.saved?.revision || 0,publish});
  notice((publish ? "Published revision " : "Saved revision ") + state.saved.revision);
}
function dialog(title, submit, setup, action) {
  $("#dialog-title").textContent = title;
  $("#dialog-submit").textContent = submit;
  $("#dialog-fields").replaceChildren();
  $("#dialog-fields").className = "fields";
  setup($("#dialog-fields"));
  $("#dialog-form").onsubmit = (event) => {
    event.preventDefault();
    perform(async () => { await action(); $("#dialog").close(); });
  };
  $("#dialog").showModal();
}
function rename() {
  let input;
  dialog("Rename workflow","Rename",fields => {input=field(fields,"Workflow name",state.graph.title);},() => {
    if (!input.value.trim()) throw new Error("Enter a workflow name");
    change({...state.graph,title:input.value.trim()});
  });
}
function startRun() {
  let input, score;
  const requestId = crypto.randomUUID();
  dialog("Test this workflow","Start sandbox run",fields => {
    input=field(fields,"Request details","Photography club showcase",500);
    if (state.graph.nodes.some(node=>node.kind==="score_check")) {
      input.value="Examination result";
      score=field(fields,"Score percentage","",6);
      Object.assign(score,{type:"number",min:0,max:100,step:"any",required:true});
    }
  },async () => {
    await api("runs",{graph:state.graph,request:input.value,request_id:requestId,
      score:score?Number(score.value):null});
    await openPage("runs");
  });
}
function addStep() {
  let label, kind, target;
  dialog("Insert a step","Insert step",fields => {
    label=field(fields,"Step name","Send reminder");
    kind=element("select");
    kind.setAttribute("aria-label","Step type");
    for (const type of ["notify","delay","record","approval"]) {
      const option=element("option",type);option.value=type;kind.append(option);
    }
    target=element("select");
    target.setAttribute("aria-label","Insert before");
    for (const node of state.graph.nodes.slice(1)) {
      const option=element("option","Before "+node.label);option.value=node.id;target.append(option);
    }
    fields.append(kind,target);
  },() => {
    if (!label.value.trim() || !target.value) throw new Error("Choose a name and a destination step");
    const graph=clone(state.graph);
    const incoming=graph.edges.filter(edge => edge.target === target.value);
    if (!incoming.length) throw new Error("This step has no incoming edge");
    const id="step-"+crypto.randomUUID().slice(0,8);
    graph.nodes.push({id,kind:kind.value,label:label.value.trim(),detail:"",seconds:kind.value==="delay"?10:0});
    incoming.forEach(edge => edge.target=id);
    graph.edges.push({source:id,target:target.value,branch:null});
    state.selected=id;
    change(graph);
  });
}
function exportGraph(graph) {
  const url=URL.createObjectURL(new Blob([JSON.stringify(graph,null,2)],{type:"application/json"}));
  const link=element("a");
  link.href=url;link.download="myflow-workflow.json";link.click();
  setTimeout(() => URL.revokeObjectURL(url),1000);
}
function workflowCard(row, template=false) {
  const graph=template?row:row.graph;
  const card=element("article",null,"card");
  const actions=element("div",null,"actions");
  card.append(element("h3",graph.title),element("p",template?graph.description:
    `${row.published?"Published":"Draft"} · Revision ${row.revision}`),actions);
  actions.append(button(template?"Use template":"Open",() => loadGraph(graph,template?null:row),"primary"),
    button("Export",() => exportGraph(graph)));
  if (!template) actions.append(button("Duplicate",() => loadGraph(graph)));
  return card;
}
function runCard(run) {
  const card=element("article",null,"card");
  card.append(element("h3",run.title),element("p",run.request),
    element("div",run.status === "waiting" ? "Waiting for approval" : run.status,"state"));
  const timeline=element("ol",null,"timeline");
  run.timeline.forEach(event => timeline.append(element("li",`${event.label} · ${event.state}`)));
  card.append(timeline);
  if (run.outbox.length) {
    const outbox=element("div",null,"outbox");
    outbox.append(element("strong","Sandbox outbox"));
    run.outbox.forEach(item => outbox.append(element("div",item.message)));
    card.append(outbox);
  }
  const actions=element("div",null,"actions");
  const act=async choice => {await api("runs/"+run.id,{choice});await openPage(state.page);};
  if (run.status === "waiting") actions.append(button("Approve",() => act("yes"),"primary","approve"),
    button("Request revisions",() => act("no")));
  if (["waiting","delayed"].includes(run.status)) actions.append(button("Cancel run",() => act("cancel")));
  card.append(actions);
  return card;
}
async function openPage(page) {
  cancelNodeDrag?.();
  if (typeof closeCreation === "function") closeCreation();
  audio?.pause();
  if (state.recorder?.state === "recording") {
    state.discardRecording=true;
    state.recorder.stop();
  }
  const previous = state.page;
  state.page=page;
  notice();
  document.querySelectorAll("nav button").forEach(item => {
    item.classList.toggle("active",item.dataset.page === page);
    if (item.dataset.page === page) item.setAttribute("aria-current","page");
    else item.removeAttribute("aria-current");
  });
  $("#builder").hidden=page!=="builder";
  $(".toolbar").hidden=page!=="builder";
  const panel=$("#page");
  panel.hidden=page==="builder";
  if (previous !== page) window.myflowTabTurn?.(previous,page);
  if (page==="builder") {render();return;}
  $("#title").textContent=page[0].toUpperCase()+page.slice(1);
  panel.replaceChildren();
  if (page==="settings") {
    MyFlowMosaic.mount(panel, appearanceLabels[$("#language").value]);
    if (state.member) {
      panel.append(element("h2","Sarvam access"),
        element("p",state.accountLive ? "Live AI is available to this account." : "Live Sarvam is currently offline. The workflow editor and sandbox are available."));
      return;
    }
    if (state.localReviewer) panel.append(element("p","Live reviewer access is enabled on this device."));
    panel.append(element("h2","Sarvam reviewer access"),
      element("p","Offline replay uses a saved example. Live requests send selected text or audio to Sarvam and require a reviewer token and a verified local credit allowance."));
    const fields=element("div",null,"fields");
    const token=field(fields,"Reviewer token",state.token,200);
    token.type="password";
    const ledger=element("div");
    panel.append(fields,button("Use token for this tab",async () => {
      const previous=state.token;
      state.token=token.value.trim();
      try {
        const credit=await api("credits");
        if (credit.mode && state.token) throw new Error("Reviewer token unavailable");
        $("#mode").textContent=live()?"Live Sarvam":"Offline replay";
        ledger.textContent=credit.mode ? "Offline replay" :
          `Last verified balance: ${credit.last_verified_balance ?? "pending"} · ${credit.verified_at ?? "pending"} · Conservative reservations: ${credit.estimated_reserved}`;
      } catch(error) {state.token=previous;throw error;}
    },"primary"),ledger);
    return;
  }
  const cards=element("div",null,"cards");
  panel.append(cards);
  if (page==="templates") cards.append(...state.templates.map(item => workflowCard(item,true)));
  if (page==="workflows") {
    const rows=await api("workflows");
    if (state.page!==page) return;
    const search=element("input");
    search.placeholder="Search saved workflows";search.setAttribute("aria-label","Search saved workflows");
    const upload=element("input");
    upload.type="file";upload.accept=".json";upload.hidden=true;
    upload.onchange=()=>perform(async()=>{
      const file=upload.files?.[0];
      if (!file || file.size>64000) throw new Error("Choose a workflow JSON file under 64 KB");
      const graph=await api("validate",JSON.parse(await file.text()));
      await openPage("builder");
      state.creating=true;
      state.preview={graph,summary:"Validate and review the imported workflow before opening it."};
      inspector();
    });
    panel.prepend(search,button("Import JSON",()=>upload.click()),upload);
    const show=() => cards.replaceChildren(...rows.filter(row => row.graph.title.toLowerCase().includes(search.value.toLowerCase())).map(row => workflowCard(row)));
    search.addEventListener("input",show);
    show();
    if (!rows.length) cards.append(element("p","Save a draft in the builder to see it here."));
  }
  if (page==="runs" || page==="approvals") {
    const rows=await api("runs");
    if (state.page!==page) return;
    const visible=page==="approvals"?rows.filter(run=>run.status==="waiting"):rows;
    panel.prepend(button("Refresh",()=>openPage(page)));
    if (visible.length) cards.append(...visible.map(runCard));
    else cards.append(element("p",page==="approvals"?"No requests awaiting a decision.":"Run a sandbox test from the builder."));
  }
}
async function transcribe(clip, name, mode=$("#voice-mode").value, language=$("#language").value) {
  if (typeof rememberStudioClip === "function") rememberStudioClip(clip,name,language);
  const dictation=mode==="dictate";
  $("#raw-dictation").hidden=true;
  $("#raw-dictation p").textContent="";
  $("#transcript-text").value="";
  $("#transcript-feedback").textContent="Transcribing your recording…";
  $("#transcript-review").hidden=false;
  $("#submit-transcript").disabled=true;
  $("#submit-transcript").setAttribute("aria-busy","true");
  $("#transcript-review").scrollIntoView({block:"nearest"});
  const data=new FormData();
  data.append("clip",clip,name);
  data.append("language",language);
  try {
    const result=await api(dictation?"live/dictate":"live/transcribe",data);
    if (state.page!=="builder" || $("#transcript-review").hidden) return;
    showTranscript(typeof result.transcript==="string"?result.transcript.trim():"");
    if (dictation && result.raw_transcript) {
      $("#raw-dictation p").textContent=result.raw_transcript;
      $("#raw-dictation").hidden=false;
      $("#transcript-feedback").textContent=result.degraded?
        "Dictate returned the original transcript. Review it before submitting.":
        "Review the cleaned procedure before submitting.";
    }
  } catch (error) {
    if (!$("#transcript-review").hidden) $("#transcript-feedback").textContent=error.message;
    throw error;
  } finally {
    $("#submit-transcript").disabled=false;
    $("#submit-transcript").removeAttribute("aria-busy");
  }
}
function showTranscript(text) {
  $("#transcript-text").value=text;
  $("#instruction").value=text;
  $("#transcript-feedback").textContent=text ? "Edit the transcript below, then submit it." :
    "No speech was detected. Check your microphone input, speak for a few seconds, and record again. You can also type the command below.";
  $("#transcript-review").hidden=false;
  $("#transcript-text").focus();
  $("#transcript-review").scrollIntoView({block:"nearest"});
  notice(text ? "Transcript ready." : "No speech detected.");
  if (typeof syncCreate === "function") syncCreate();
}
async function record() {
  if (state.recorder?.state==="recording") {state.recorder.stop();return;}
  if (!live()) throw new Error("Live transcription is unavailable. Try a typed offline example.");
  if (state.member && !state.memberBalance && !state.recorder) throw new Error("Check your balance before recording a live command.");
  if (!navigator.mediaDevices?.getUserMedia || !window.MediaRecorder || !MediaRecorder.isTypeSupported("audio/webm")) {
    throw new Error("WebM microphone capture is unavailable in this browser.");
  }
  audio?.pause();
  window.myflowHush?.();
  const approval=window.confirm("Send this recording to Sarvam for transcription when recording ends? Transcription uses 1 credit. Building from the reviewed transcript uses another.");
  if (!approval) return;
  const mode=$("#voice-mode").value;
  const language=$("#language").value;
  notice("Waiting for microphone permission…");
  const stream=await navigator.mediaDevices.getUserMedia({audio:true});
  if (state.page !== "builder") {stream.getTracks().forEach(track=>track.stop());return;}
  const recorder=new MediaRecorder(stream,{mimeType:"audio/webm"});
  let meter, frame;
  let measured=false, peak=0;
  const started=performance.now();
  if (window.AudioContext) {
    try {
      meter=new AudioContext();
      const analyser=meter.createAnalyser();
      analyser.fftSize=256;
      meter.createMediaStreamSource(stream).connect(analyser);
      const levels=new Float32Array(analyser.fftSize);
      const draw=()=>{
        analyser.getFloatTimeDomainData(levels);
        const rms=Math.sqrt(levels.reduce((total,sample)=>total+sample*sample,0)/levels.length);
        if (typeof drawStudioWave === "function") drawStudioWave(levels);
        if (meter.state==="running") {
          measured=true;
          peak=Math.max(peak,rms);
        }
        $("#mic").style.setProperty("--signal",Math.min(10,rms*35)+"px");
        frame=requestAnimationFrame(draw);
      };
      meter.resume().catch(()=>{});
      draw();
    } catch {
      meter?.close().catch(()=>{});
      meter=null;
    }
  }
  state.recorder=recorder;
  state.discardRecording=false;
  clips=[];
  recorder.ondataavailable=(event)=>{if(event.data.size)clips.push(event.data);};
  recorder.onstop=()=>perform(async()=>{
    stream.getTracks().forEach(track=>track.stop());
    cancelAnimationFrame(frame);
    meter?.close().catch(()=>{});
    clearTimeout(micTimer);
    $("#mic").classList.remove("recording");
    $("#mic").setAttribute("aria-label","Record a voice command");
    if(state.discardRecording) return;
    const clip=new Blob(clips,{type:"audio/webm"});
    clips=[];
    if (performance.now()-started<1000 || clip.size===0 || (measured && peak<0.001)) {
      showTranscript("");
      return;
    }
    await transcribe(clip,"clip.webm",mode,language);
  });
  recorder.start();
  $("#mic").classList.add("recording");
  $("#mic").setAttribute("aria-label","Stop recording");
  notice("Listening · up to 25 seconds");
  micTimer=setTimeout(()=>{if(recorder.state==="recording")recorder.stop();},25000);
}
let compilingInstruction = false;
$("#dock").addEventListener("submit",event=>{
  event.preventDefault();
  perform(async()=>{
    if (compilingInstruction) return;
    const reviewing=!$("#transcript-review").hidden;
    const answer=(reviewing?$("#transcript-text"):$("#instruction")).value.trim();
    if (reviewing && !answer) throw new Error("Enter a transcript before submitting");
    if (state.clarification && !answer) throw new Error("Enter an answer to continue");
    const text=state.clarification ?
      [state.clarification.instruction, "Clarification questions: "+state.clarification.questions.join(" "),
        "My answer: "+answer].join("\n") :
      answer || (state.creating?"Build an event approval workflow":"Add a reminder before approval");
    if (text.length>3000) throw new Error("Keep the instruction and clarification under 3,000 characters");
    if (live() && !window.confirm("Send this instruction and the current graph to Sarvam? This uses 1 credit.")) return;
    const current=state.graph;
    const startsNew=/^\s*(?:please\s+)?(?:create|build|make|design)\b/i.test(text);
    const examRequest=!live() && /\b(?:exam\w*|test scores?)\b/i.test(text)
      && /\bpass\s*[-/– ]\s*fail\b/i.test(text);
    const creating=state.creating || startsNew || examRequest;
    state.creating=creating;
    notice(live()?"Compiling with Sarvam…":"Loading saved replay…");
    compilingInstruction=true;
    const submit=$("#dock button[type=submit], #dock button[aria-label='Preview instruction']");
    submit.disabled=true;
    submit.setAttribute("aria-busy", "true");
    let result;
    try {
      result=await api(live()?"live/compile":"replay",{text,graph:creating?null:current});
    } catch(error) {
      if(error.status!==422 || error.detail?.code!=="unusable_workflow" ||
        !Array.isArray(error.detail.questions) || !error.detail.questions.length) throw error;
      result={status:"needs_clarification",graph:null,questions:error.detail.questions,summary:error.message};
    } finally {
      compilingInstruction=false;
      submit.disabled=false;
      submit.removeAttribute("aria-busy");
    }
    if (current!==state.graph || state.page!=="builder" || creating!==state.creating) return;
    if (reviewing) {
      $("#instruction").value=answer;
      $("#transcript-review").hidden=true;
    }
    if (!result.graph) {
      if (result.status==="needs_clarification" && result.questions?.length) {
        state.clarification={instruction:text,questions:result.questions};
        $("#instruction").value="";
        notice(result.summary ? result.summary+" Answer the question in the Clarify workflow panel." : "Answer the question in the Clarify workflow panel.");
        inspector();
        $("#inspector input")?.focus();
      } else {
        notice(result.summary || "Unsupported workflow");
      }
      return;
    }
    state.clarification=null;
    state.preview=result;
    notice(live()?"Review the proposed workflow changes.":"Offline replay · Review the proposed workflow changes.");
    inspector();
  });
});
$("#submit-transcript").onclick=()=>{
  if (!$("#creation-stage").hidden) $("#creation-submit").click();
  else $("#dock").requestSubmit();
};
$("#discard-transcript").onclick=()=>{
  $("#transcript-review").hidden=true;
  $("#transcript-text").value="";
  $("#instruction").value="";
  $("#instruction").focus();
  notice("Transcript discarded.");
};
$("#mic").onclick=()=>perform(record);
const recordingLanguage=$("#language");
const savedLanguage=preferences.getItem("myflow-language");
if ([...recordingLanguage.options].some(option=>option.value===savedLanguage)) {
  recordingLanguage.value=savedLanguage;
}
recordingLanguage.onchange=()=>{
  const language=recordingLanguage.value;
  preferences.setItem("myflow-language",language);
  $("#transcript-review").lang=language;
  const labels=voiceLabels[language];
  ["#transcript-title","label[for=transcript-text]","#submit-transcript","#discard-transcript"]
    .forEach((selector,index)=>{$(selector).textContent=labels[index];});
};
recordingLanguage.onchange();
$("#review-instruction").onclick=()=>perform(async()=>{
  if (!live()) {
    await api("validate",state.graph);
    $("#prism-result").textContent="Workflow structure checked. Advisory review is available with live reviewer access.";
    return;
  }
  const input=$("#transcript-review").hidden?$("#instruction"):$("#transcript-text");
  const text=input.value.trim();
  if (!text) throw new Error("Enter an instruction for Prism to review.");
  if (!window.confirm("Send this instruction and graph to Sarvam Prism for advisory review? This uses 1 credit.")) return;
  const output=$("#prism-result");
  output.textContent="Reviewing with Prism…";
  $("#review-instruction").disabled=true;
  $("#review-instruction").setAttribute("aria-busy","true");
  try {
    const result=await api("live/review",{text,graph:state.creating?null:state.graph});
    output.textContent=`${result.description} · Model confidence ${Math.round(result.confidence*100)}%. Review the suggestion before acting.`;
  } catch(error) {
    output.textContent=error.message;
  } finally {
    $("#review-instruction").disabled=false;
    $("#review-instruction").removeAttribute("aria-busy");
  }
});
$("#upload-audio").onclick=()=>perform(()=>{
  if (!live()) throw new Error("Audio transcription requires live reviewer access.");
  if (state.recorder?.state==="recording") throw new Error("Stop recording before uploading audio.");
  $("#audio-file").click();
});
$("#audio-file").onchange=()=>perform(async()=>{
  const input=$("#audio-file");
  const clip=input.files?.[0];
  input.value="";
  if (!clip) return;
  const extension=clip.name.toLowerCase().split(".").pop();
  if (!["wav","webm"].includes(extension) || clip.size>2000000) {
    throw new Error("Choose a WAV or WebM clip under 2 MB.");
  }
  if (!window.confirm("Send this audio clip to Sarvam for transcription? This uses 1 credit.")) return;
  await transcribe(new Blob([clip],{type:"audio/"+extension}),"clip."+extension);
});
function legacyCreate() {
return perform(()=>{
  let file;
  dialog("Create a workflow","Use typed instruction",fields=>{
    fields.append(element("p","Describe a procedure or load a procedure file. Live reviewer access also supports a one-page PDF."));
    file=element("input");
    file.type="file";file.accept=live()?".txt,.md,.pdf":".txt,.md";
    file.setAttribute("aria-label","Procedure file");
    fields.append(file,element("p","Text files open locally. PDFs are sent to Sarvam only after you confirm. You can review extracted text before compilation."));
  },async ()=>{
    const source=file.files?.[0];
    const pdf=source && /\.pdf$/i.test(source.name);
    if (pdf && (!live() || source.size>1000000)) {
      throw new Error("PDF import requires live reviewer access and a one-page file under 1 MB.");
    }
    if (source && !pdf && (source.size>12000 || !/\.(txt|md)$/i.test(source.name))) {
      throw new Error("Choose a plain text or Markdown procedure under 12 KB");
    }
    let instruction=source && !pdf ? await source.text() : "";
    let sourceNote=source ? source.name : "";
    if (pdf) {
      if (!window.confirm("Send this PDF to Sarvam Document AI for parsing? This uses 1 credit.")) return;
      const data=new FormData();
      data.append("document",new Blob([source],{type:"application/pdf"}),"procedure.pdf");
      data.append("language",$("#language").value);
      notice("Parsing the PDF with Sarvam…");
      const result=await api("live/parse-document",data);
      instruction=result.text;
      sourceNote+=` · Page ${result.page}${result.truncated?" · excerpt":""}`;
    }
    if (instruction.length>3000) throw new Error("Keep the procedure under 3,000 characters");
    state.creating=true;state.preview=null;state.clarification=null;
    $("#instruction").value=instruction;
    notice(source ? "Source: "+sourceNote+" · Review the extracted text before submitting." :
      "Describe a new workflow. Offline replay loads the saved event example.");
    inspector();
    setTimeout(()=>$("#instruction").focus(),0);
  });
});
}
$("#new").onclick=()=>openCreation();
$("#add").onclick=()=>perform(addStep);
$("#test").onclick=()=>perform(startRun);
$("#publish").onclick=()=>perform(()=>dialog("Publish workflow","Publish revision",
  fields=>fields.append(element("p","Save an immutable revision of this workflow.")),()=>save(true)));
$("#close-dialog").onclick=()=>$("#dialog").close();
$("#undo").onclick=()=>{if(state.past.length){state.future.push(state.graph);state.graph=state.past.pop();state.preview=null;render();}};
$("#redo").onclick=()=>{if(state.future.length){state.past.push(state.graph);state.graph=state.future.pop();state.preview=null;render();}};
$("#fit").onclick=()=>{renderGraph();$("#canvas").scrollTo(0,0);};
document.querySelectorAll("nav button").forEach(item=>item.onclick=()=>perform(()=>openPage(item.dataset.page)));
window.addEventListener("resize",()=>{if(state.graph&&state.page==="builder")renderGraph();});
window.addEventListener("DOMContentLoaded",()=>perform(async()=>{
  const [templates,access,account]=await Promise.all([api("templates"),api("credits"),api("me")]);
  if (!account.legacy) {state.member=account;state.accountLive=access.live_enabled;window.initMemberControls?.(account);}
  if (!Array.isArray(templates) || !templates.length) {
    throw new Error("Workflow templates are unavailable. Refresh MyFlow to try again.");
  }
  state.templates=templates;state.localReviewer=access.local_reviewer===true;
  $("#mode").textContent=live()?"Live Sarvam":"Offline replay";loadGraph(templates[0]);
  if (state.member ? !account.tour_completed : !preferences.getItem("myflow-onboarding-v1")) {
    openCreation();
    $("#welcome").showModal();
  }
}));
