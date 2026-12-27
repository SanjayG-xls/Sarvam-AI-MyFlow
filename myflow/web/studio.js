"use strict";

const draft = $("#creation-draft");
$("#dock").insertBefore($("#review-instruction"), $("#compact-run"));
$("#advanced-controls").prepend($("#voice-mode"), $("#upload-audio"));
$("#compact-run").onclick = () => perform(startRun);
$("#legacy-import").onclick = legacyCreate;
const moved = new Map();
let method = "speak";
let sample = null;
let tourStep = -1;
let tourReturn = null;
let tourSampleActive = false;
let uploadSequence = 0;
let recordingClock;
let studioClip;
const wave = $("#recording-wave");
for (let index=0;index<16;index++) wave.append(document.createElement("i"));
const waveBars = [...wave.children];

function drawStudioWave(levels) {
  if (wave.hidden) return;
  waveBars.forEach((bar,index)=>{
    const chunk = levels.subarray(index*16,index*16+16);
    const peak = chunk.reduce((max,value)=>Math.max(max,Math.abs(value)),0);
    bar.style.transform = "scaleY("+Math.max(.15,Math.min(1,peak*4))+")";
  });
}

function rememberStudioClip(clip,name,language) {
  if (!$("#creation-stage").hidden) studioClip={clip,name,language};
}

$("#refine-dictation").onclick = () => perform(async()=>{
  if (!studioClip || !window.confirm("Send this recording to Sarvam Dictate to refine it?")) return;
  await transcribe(studioClip.clip,studioClip.name,"dictate",studioClip.language);
});

function moveControl(selector, slot) {
  const control = $(selector);
  const anchor = document.createComment(selector);
  control.before(anchor);
  moved.set(control, anchor);
  $(slot).append(control);
}

function syncCreate() {
  const transcript = !$("#transcript-review").hidden && $("#transcript-text").value.trim();
  $("#creation-submit").disabled = !sample && !(method === "speak" ? transcript : draft.value.trim());
  const recording = state.recorder?.state === "recording";
  $("#speak-label").textContent = recording ? "Listening…" : "Tap to start speaking";
  $("#cancel-recording").hidden = !recording;
  $("#refine-dictation").hidden = !transcript || !studioClip || !live();
  $("#recording-time").hidden = !recording;
  wave.hidden = !recording;
  if (recording && !recordingClock) {
    const start=Date.now();
    const display=()=>{$("#recording-time").textContent=Math.floor((Date.now()-start)/1000)+" / 25 seconds";};
    display();
    recordingClock=setInterval(display,250);
  } else if (!recording && recordingClock) {
    clearInterval(recordingClock);
    recordingClock=null;
  }
}

function chooseMethod(value, clearSample = true) {
  method = value;
  if (clearSample) sample = null;
  for (const button of document.querySelectorAll("[data-method]")) {
    const selected = button.dataset.method === value;
    button.setAttribute("aria-pressed", String(selected));
    $("#method-"+button.dataset.method).hidden = !selected;
  }
  if (value !== "speak" && state.recorder?.state === "recording") {
    state.discardRecording = true;
    state.recorder.stop();
  }
  syncCreate();
}

function openCreation() {
  if (!state.graph) {
    notice("MyFlow is still loading. Try again once the workspace opens.");
    return;
  }
  if (!$("#creation-stage").hidden) return;
  if (state.page !== "builder") openPage("builder");
  moveControl("#language", "#creation-language-slot");
  moveControl("#mic", "#creation-mic-slot");
  moveControl("#voice-mode", "#creation-voice-slot");
  moveControl("#transcript-review", "#creation-transcript-slot");
  $("#creation-stage").hidden = false;
  $("#builder").hidden = true;
  $("main").classList.add("creating-stage");
  chooseMethod(method);
}

function closeCreation() {
  if ($("#creation-stage").hidden) return;
  uploadSequence++;
  studioClip=null;
  $("#creation-stage").hidden = true;
  for (const [control, anchor] of moved) anchor.replaceWith(control);
  moved.clear();
  $("#builder").hidden = state.page !== "builder";
  $("main").classList.remove("creating-stage");
}

function chooseExample(kind) {
  const title = {exam:"Examination pass/fail", invoice:"Invoice review", leave:"Event request approval"}[kind];
  const graph = state.templates.find(item => item.title === title);
  if (!graph) return;
  chooseMethod("type");
  sample = clone(graph);
  if (kind === "leave") {
    sample.title = "Leave request approval";
    const labels = {intake:"Leave request submitted",approval:"Manager approval",yes:"Record approved leave",no:"Request leave revisions"};
    for (const node of sample.nodes) {
      if (labels[node.id]) node.label = labels[node.id];
      if (node.id === "intake") node.detail = "Leave request form";
    }
  }
  draft.value = kind === "exam" ? "Check exam marks. Pass at 50% or higher." :
    kind === "invoice" ? "Review the invoice and record the review outcome." :
      "Send a leave request to the manager for approval.";
  syncCreate();
  notice("Offline sample selected. Create it to edit and test the workflow.");
}

async function readDocument(file) {
  if (!file) return;
  const sequence = ++uploadSequence;
  const status = $("#creation-document-status");
  const pdf = /.pdf$/i.test(file.name);
  if (pdf ? (!live() || file.size > 1000000) : (!/.(txt|md)$/i.test(file.name) || file.size > 12000)) {
    status.textContent = "Choose a supported file within the size limit. PDF requires live reviewer access.";
    return;
  }
  if (pdf && !window.confirm("Send this PDF to Sarvam Document AI for parsing?")) return;
  status.textContent = pdf ? "Extracting procedure text…" : "Opening document…";
  try {
    let text;
    if (pdf) {
      const data = new FormData();
      data.append("document", new Blob([file], {type:"application/pdf"}), "procedure.pdf");
      data.append("language", $("#language").value);
      text = (await api("live/parse-document", data)).text;
    } else {
      text = await file.text();
    }
    if (sequence !== uploadSequence || method !== "upload") return;
    if (!text.trim() || text.length > 3000) throw new Error("Use a document with 1 to 3,000 characters of editable text.");
    draft.value = text;
    preferences.setItem("myflow-instruction-draft", text);
    chooseMethod("type");
    notice("Review the extracted instructions from " + file.name + " before creating the workflow.");
    draft.focus();
  } catch (error) {
    if (sequence === uploadSequence) status.textContent = error.message;
  }
}

draft.value = preferences.getItem("myflow-instruction-draft") || "";
function localizeStudio() {
  const language = $("#language").value;
  const labels = typeof studioControls === "undefined" ? null :
    studioControls[language] || studioControls["en-IN"];
  if (!labels) return;
  $("#creation-language-label").textContent = labels[0];
  document.querySelectorAll("[data-method] b").forEach((label,index)=>{
    label.textContent = labels[index+1];
    label.lang = language;
  });
  $("#creation-submit").firstChild.textContent = labels[4]+" ";
  $("#creation-submit").lang = language;
}
$("#language").addEventListener("change", localizeStudio);
localizeStudio();
draft.oninput = () => {
  sample = null;
  preferences.setItem("myflow-instruction-draft", draft.value);
  syncCreate();
};
$("#clear-draft").onclick = () => { draft.value = ""; draft.oninput(); draft.focus(); };
for (const button of document.querySelectorAll("[data-method]")) button.onclick = () => chooseMethod(button.dataset.method);
for (const button of document.querySelectorAll("[data-example]")) button.onclick = () => chooseExample(button.dataset.example);
$("#choose-document").onclick = () => $("#creation-document").click();
$("#creation-document").onchange = event => {
  readDocument(event.currentTarget.files?.[0]);
  event.currentTarget.value = "";
};
const drop = $("#document-drop");
drop.ondragover = event => { event.preventDefault(); drop.classList.add("dragging"); };
drop.ondragleave = () => drop.classList.remove("dragging");
drop.ondrop = event => {
  event.preventDefault();
  drop.classList.remove("dragging");
  readDocument(event.dataTransfer?.files?.[0]);
};
$("#cancel-recording").onclick = () => {
  if (state.recorder?.state !== "recording") return;
  state.discardRecording = true;
  state.recorder.stop();
  notice("Recording canceled.");
};
$("#transcript-text").addEventListener("input", syncCreate);
const recordingObserver = new MutationObserver(syncCreate);
recordingObserver.observe($("#mic"), {attributes:true, attributeFilter:["aria-label"]});
recordingObserver.observe($("#transcript-review"), {attributes:true, attributeFilter:["hidden"]});
$("#creation-submit").onclick = () => {
  if (sample) {
    const text = draft.value;
    loadGraph(sample);
    if (tourStep >= 0) tourSampleActive = true;
    $("#instruction").value = text;
    notice("Offline sample ready to edit and run.");
    return;
  }
  if (method !== "speak") {
    $("#transcript-review").hidden = true;
    $("#instruction").value = draft.value.trim();
  }
  closeCreation();
  state.creating = true;
  $("#dock").requestSubmit();
};

const tour = [
  ["#language","Use the language you know best","Choose your preferred language. You can change it anytime."],
  [".method-row","Start with your own words","Speak, type or upload instructions."],
  ["[data-example=exam]","Let’s try an example","Choose Exam results or continue to load the offline sample."],
  ["#creation-submit","Turn your idea into a workflow","Create this offline sample to see the steps on the canvas."],
  ["#canvas","See how everything connects","Follow the connections from the score to the outcome."],
  ["[data-id=check]","Make it work your way","Select the condition, set Pass percentage to 60, then apply the step edits."],
  ["#compact-run","You’re in control","Run the sample with a score such as 59 or 60 to see the sandbox result."],
  [null,"You created your first workflow!","Keep exploring this example or return to your previous workspace."],
];

function placeTour() {
  const step = tour[tourStep];
  if (!step) return;
  const [selector] = step;
  const target = selector && $(selector);
  $("#inspector").classList.toggle("tour-editor", tourStep === 5 && state.selected === "check");
  const card = $("#tour-card");
  const halo = $("#tour-spotlight");
  const rect = target?.getBoundingClientRect();
  halo.hidden = !rect?.width;
  if (rect?.width) Object.assign(halo.style, {
    left:rect.left-4+"px", top:rect.top-4+"px", width:rect.width+8+"px", height:rect.height+8+"px",
  });
  const left = rect?.width ? rect.left + Math.min(rect.width/2, 160) - card.offsetWidth/2 :
    (innerWidth-card.offsetWidth)/2;
  card.style.left = Math.max(10, Math.min(innerWidth-card.offsetWidth-10,left))+"px";
  const below = rect?.width ? rect.bottom+12 : (innerHeight-card.offsetHeight)/2;
  card.style.top = Math.max(10, Math.min(innerHeight-card.offsetHeight-10,below))+"px";
}

function showTour(index) {
  if (!tour[index] || !state.graph) return;
  tourStep = index;
  if (index < 4) {
    openCreation();
    if (index === 3 && !sample) chooseExample("exam");
  } else if (index < 7) {
    if (!tourSampleActive) {
      chooseExample("exam");
      if (sample) {
        loadGraph(sample);
        tourSampleActive = true;
      }
    } else {
      closeCreation();
      render();
    }
  }
  $("#tour-progress").textContent = "Step "+(index+1)+" of "+tour.length;
  $("#tour-title").textContent = tour[index][1];
  $("#tour-description").textContent = tour[index][2];
  $("#tour-back").hidden = index === 0;
  $("#tour-own").hidden = index !== 7;
  $("#tour-skip").hidden = index === 7;
  $("#tour-next").textContent = index === 7 ? "Keep exploring" : "Next";
  $("#tour-card").hidden = false;
  const selector = tour[index][0];
  const target = selector && $(selector);
  target?.scrollIntoView({block:"nearest"});
  placeTour();
  $("#tour-next").focus();
}

function endTour(keep = false) {
  tourStep = -1;
  preferences.setItem("myflow-onboarding-v1","done");
  $("#tour-card").hidden = true;
  $("#inspector").classList.remove("tour-editor");
  $("#tour-spotlight").hidden = true;
  if (!keep && tourReturn) Object.assign(state, tourReturn);
  if (!keep && tourReturn) {
    closeCreation();
    openPage("builder");
    if (tourReturn.expanded) openCreation();
  }
  tourReturn = null;
}

function startTour() {
  if (!state.graph) {
    notice("MyFlow is still loading. Try Help again once the workspace opens.");
    return;
  }
  if ($("#welcome").open) $("#welcome").close();
  tourReturn = {graph:state.graph,saved:state.saved,selected:state.selected,past:state.past,
    future:state.future,preview:state.preview,clarification:state.clarification,creating:state.creating,
    expanded:!$("#creation-stage").hidden};
  tourSampleActive = false;
  showTour(0);
}
$("#welcome-tour").onclick = startTour;
$("#welcome-dismiss").onclick = () => { $("#welcome").close(); preferences.setItem("myflow-onboarding-v1","done"); };
$("#welcome").addEventListener("cancel",()=>preferences.setItem("myflow-onboarding-v1","done"));
$("#tour-help").onclick = startTour;
$("#tour-close").onclick = () => endTour();
$("#tour-skip").onclick = () => endTour();
$("#tour-own").onclick = () => {
  endTour();
  openCreation();
  chooseMethod("type");
  draft.focus();
};
$("#tour-next").onclick = () => tourStep === 7 ? endTour(true) : showTour(tourStep+1);
$("#tour-back").onclick = () => showTour(tourStep-1);
window.addEventListener("resize", placeTour);
window.addEventListener("myflow:node-selected", placeTour);
window.addEventListener("scroll", placeTour, true);
window.addEventListener("keydown", event => {
  if (event.key === "Escape" && tourStep >= 0 && !$("#dialog").open) endTour();
});

let feedbackAudio;
const soundSwitch = element("button");
soundSwitch.type = "button";
function soundPreference() {
  const enabled = preferences.getItem("myflow-sound-v1") === "on";
  soundSwitch.textContent = enabled ? "Mute UI sounds" : "Enable UI sounds";
  soundSwitch.setAttribute("aria-pressed", String(enabled));
  return enabled;
}
soundSwitch.onclick = () => {
  preferences.setItem("myflow-sound-v1", soundPreference() ? "off" : "on");
  soundPreference();
};
$("#advanced-controls").append(soundSwitch);
soundPreference();
function tapFeedback() {
  if (preferences.getItem("myflow-sound-v1") !== "on" || !window.AudioContext
      || state.recorder?.state === "recording") return;
  try {
    feedbackAudio ??= new AudioContext();
    feedbackAudio.resume().then(() => {
      const oscillator = feedbackAudio.createOscillator();
      const volume = feedbackAudio.createGain();
      const now = feedbackAudio.currentTime;
      oscillator.type = "sine";
      oscillator.frequency.setValueAtTime(360, now);
      oscillator.frequency.exponentialRampToValueAtTime(140, now+.05);
      volume.gain.setValueAtTime(.025, now);
      volume.gain.exponentialRampToValueAtTime(.001, now+.065);
      oscillator.connect(volume).connect(feedbackAudio.destination);
      oscillator.start(now);
      oscillator.stop(now+.07);
      oscillator.onended = () => { oscillator.disconnect(); volume.disconnect(); };
    }).catch(()=>{});
  } catch { /* Feedback is optional. */ }
}
document.addEventListener("click", event => {
  if (event.target.closest("[data-method], [data-example], #creation-submit, #tour-next")) tapFeedback();
});
window.addEventListener("pagehide", () => feedbackAudio?.close().catch(()=>{}));
