/* Load as an ordinary blocking script before CSS, or implement the same state
   in the application's existing theme provider. No third-party requests. */
(function () {
  "use strict";
  if (window.MyFlowMosaic) return;
  const root = document.documentElement;
  const options = { appearance: ["light", "dark", "system"], cursors: ["on", "off"], size: ["32", "48"] };
  const defaults = { appearance: root.getAttribute("data-mf-default") || "system", cursors: "on", size: "32" };
  const media = window.matchMedia("(prefers-color-scheme: dark)");
  const key = "myflow.mosaic.v1.";
  const state = Object.create(null);
  const valid = (name, value) => Object.hasOwn(options, name) && options[name].includes(value);
  function read(name) {
    let value;
    try { value = localStorage.getItem(key + name); } catch {}
    return valid(name, value) ? value : valid(name, defaults[name]) ? defaults[name] : options[name][0];
  }
  function sync(parent = document) {
    parent.querySelectorAll("[data-mf-set]").forEach(el => {
      const name = el.dataset.mfSet;
      if (!Object.hasOwn(options, name)) return;
      if (el.tagName === "SELECT") {
        el.value = state[name];
        if (name === "size") el.disabled = state.cursors === "off";
      }
      if (el.tagName === "BUTTON") el.setAttribute("aria-pressed", String(el.dataset.mfValue === state[name]));
      if (el.type === "checkbox" && name === "cursors") el.checked = state.cursors === "on";
    });
  }
  function mount(parent, labels = ["Appearance", "Light", "Dark", "System", "Custom cursors", "Cursor size"]) {
    const field = document.createElement("fieldset");
    field.className = "appearance";
    field.innerHTML = `
      <legend></legend>
      <div class="appearance-options">
        <button type="button" data-mf-set="appearance" data-mf-value="light"><span aria-hidden="true">&#9728;</span></button>
        <button type="button" data-mf-set="appearance" data-mf-value="dark"><span aria-hidden="true">&#9790;</span></button>
        <button type="button" data-mf-set="appearance" data-mf-value="system"><span aria-hidden="true">&#9635;</span></button>
      </div>
      <div class="appearance-pointer">
        <label><input type="checkbox" data-mf-set="cursors"></label>
        <label><span id="mosaic-size-label"></span><select data-mf-set="size" aria-labelledby="mosaic-size-label"><option value="32">32 px</option><option value="48">48 px</option></select></label>
      </div>`;
    const targets = field.querySelectorAll("legend, button, label:first-child, label:last-child span");
    targets.forEach((target, index) => target.append(labels[index]));
    parent.append(field);
    sync(field);
  }
  function render() {
    const theme = state.appearance === "system" ? (media.matches ? "dark" : "light") : state.appearance;
    root.dataset.mfTheme = theme;
    document.querySelector('meta[name="theme-color"]')?.setAttribute("content", theme === "dark" ? "#12245a" : "#1742be");
    root.dataset.mfAppearance = state.appearance;
    root.dataset.mfCursors = state.cursors;
    root.dataset.mfSize = state.size;
    sync();
    window.dispatchEvent(new CustomEvent("myflow:mosaic", { detail: { ...state, theme } }));
  }
  function set(name, value) {
    value = String(value);
    if (!valid(name, value)) return false;
    state[name] = value;
    try { localStorage.setItem(key + name, value); } catch {}
    render();
    return true;
  }
  Object.keys(options).forEach(name => { state[name] = read(name); });
  window.MyFlowMosaic = Object.freeze({ set, sync, mount, get: () => ({ ...state, theme: root.dataset.mfTheme }) });
  render();
  document.addEventListener("DOMContentLoaded", () => {
    document.querySelectorAll("[data-mf-appearance-slot]").forEach(parent => mount(parent));
    sync();
  }, { once: true });
  document.addEventListener("click", event => {
    const button = event.target.closest?.("button[data-mf-set][data-mf-value]");
    if (button && !button.disabled && button.getAttribute("aria-disabled") !== "true") set(button.dataset.mfSet, button.dataset.mfValue);
  });
  document.addEventListener("change", event => {
    const el = event.target;
    if (!el.matches?.("select[data-mf-set], input[type=checkbox][data-mf-set]")) return;
    set(el.dataset.mfSet, el.type === "checkbox" ? (el.checked ? "on" : "off") : el.value);
  });
  const updateMedia = () => { if (state.appearance === "system") render(); };
  if (media.addEventListener) media.addEventListener("change", updateMedia);
  else media.addListener(updateMedia);
  window.addEventListener("storage", e => {
    if (e.key !== null && !e.key.startsWith(key)) return;
    for (const name of Object.keys(options)) if (e.key === null || e.key === key + name) state[name] = read(name);
    render();
  });
})();
