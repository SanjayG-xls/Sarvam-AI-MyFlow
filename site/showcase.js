"use strict";

const byId = id => document.getElementById(id);
const timeline = byId("timeline");
const outputs = byId("outputs");
let waiting = false;
let hasReminder = false;
let eventName = "";

function addItem(list, text) {
    const item = document.createElement("li");
    item.textContent = text;
    list.append(item);
}

function showStage(active) {
    for (const id of ["intake", "review", "yes", "no"]) {
        byId(id).classList.toggle("active", active === id);
    }
}

byId("add-reminder").addEventListener("click", () => {
    hasReminder = !hasReminder;
    byId("reminder").hidden = !hasReminder;
    byId("add-reminder").textContent = hasReminder ? "Remove reminder" : "Add reminder before approval";
    byId("reset").hidden = false;
});

byId("run").addEventListener("submit", event => {
    event.preventDefault();
    if (waiting) return;
    eventName = byId("request").value.trim();
    if (!eventName) {
        byId("status").textContent = "Enter a sample event.";
        return;
    }
    waiting = true;
    timeline.replaceChildren();
    outputs.replaceChildren();
    byId("outbox").hidden = true;
    addItem(timeline, "Form submitted: " + eventName);
    if (hasReminder) {
        addItem(timeline, "Reminder recorded before coordinator approval");
        addItem(outputs, "Coordinator reminder");
        byId("outbox").hidden = false;
    }
    addItem(timeline, "Waiting for coordinator approval");
    byId("controls").hidden = false;
    byId("run").querySelector("button").disabled = true;
    byId("request").disabled = true;
    byId("add-reminder").disabled = true;
    byId("reset").hidden = false;
    byId("status").textContent = "Waiting for your decision.";
    showStage("review");
    byId("approve").focus();
});

function resolve(approved) {
    if (!waiting) return;
    waiting = false;
    const label = approved ? "Send confirmation" : "Send revision request";
    addItem(timeline, approved ? "Coordinator approved" : "Coordinator requested revisions");
    addItem(timeline, label + " recorded in the sandbox outbox");
    addItem(outputs, label + " · " + eventName);
    byId("outbox").hidden = false;
    byId("controls").hidden = true;
    byId("run").querySelector("button").disabled = false;
    byId("request").disabled = false;
    byId("add-reminder").disabled = false;
    byId("status").textContent = "Sandbox run completed.";
    showStage(approved ? "yes" : "no");
    byId("run").querySelector("button").focus();
}

byId("approve").addEventListener("click", () => resolve(true));
byId("revise").addEventListener("click", () => resolve(false));

byId("reset").addEventListener("click", () => {
    waiting = false;
    hasReminder = false;
    eventName = "";
    byId("run").reset();
    byId("run").querySelector("button").disabled = false;
    byId("request").disabled = false;
    byId("add-reminder").disabled = false;
    byId("add-reminder").textContent = "Add reminder before approval";
    for (const id of ["controls", "outbox", "reminder", "reset"]) byId(id).hidden = true;
    timeline.replaceChildren();
    outputs.replaceChildren();
    showStage(null);
    byId("status").textContent = "Ready to test.";
    byId("request").focus();
});
