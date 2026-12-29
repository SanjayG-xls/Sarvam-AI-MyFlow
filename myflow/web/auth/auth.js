import { paperTurn } from "../mosaic/paper.js";
import { mountSoundSwitch } from "./mosaic-audio.js";

const byId = id => document.getElementById(id);
const form = byId("account-form");
const password = byId("password");
const code = byId("code");
const confirmPassword = byId("confirm-password");
const status = byId("auth-status");
const modes = {
  signin: ["Welcome back", "Sign in to open your MyFlow workspace.", "Sign in"],
  signup: ["Make it flow", "Use your email to create a MyFlow account.", "Create account"],
  verify: ["Check your email", "Enter the six-digit verification code.", "Verify email"],
  forgot: ["Reset your password", "We’ll send a code if this address has an account.", "Request reset code"],
  reset: ["Choose a new password", "Enter the email code and a new password.", "Reset password"],
};
const audio = mountSoundSwitch(document.querySelector("[data-sound-switch]"), { welcome: false });
let mode = "signin";
let busy = false;
let csrf;
let cooldown;
try {
  document.documentElement.toggleAttribute("data-home-reduce",localStorage.getItem("myflow-home-reduce-v1") === "on");
} catch {}
function message(text, error = false) {
  status.textContent = text;
  status.toggleAttribute("data-error", error);
}
function select(next, effect = true) {
  if (next === mode && effect) return;
  const direction = next === "signin" ? -1 : 1;
  mode = next;
  const [title, description, action] = modes[mode];
  byId("form-title").textContent = title;
  byId("form-description").textContent = description;
  byId("auth-submit").textContent = action;
  password.disabled = !["signin","signup","reset"].includes(mode);
  password.autocomplete = mode === "signin" ? "current-password" : "new-password";
  password.value = "";
  password.type = "password";
  byId("show-password").textContent = "Show";
  byId("show-password").setAttribute("aria-pressed","false");
  byId("password-row").hidden = password.disabled;
  confirmPassword.value = "";
  confirmPassword.setCustomValidity("");
  confirmPassword.disabled = mode !== "signup";
  confirmPassword.required = !confirmPassword.disabled;
  byId("confirm-row").hidden = confirmPassword.disabled;
  code.disabled = !["verify","reset"].includes(mode);
  code.required = !code.disabled;
  code.value = "";
  byId("code-row").hidden = code.disabled;
  byId("forgot").hidden = mode !== "signin";
  byId("verify-existing").hidden = mode !== "signin";
  byId("auth-new").hidden = mode !== "signin";
  byId("resend").hidden = mode !== "verify" && mode !== "reset";
  byId("change-email").hidden = mode !== "verify" && mode !== "reset";
  for (const tab of document.querySelectorAll("[data-mode]")) {
    tab.setAttribute("aria-pressed", String(mode === tab.dataset.mode || (mode === "verify" && tab.dataset.mode === "signup")));
  }
  message("");
  if (effect) { paperTurn(document.querySelector(".auth-card"),direction); audio.cue("tab").catch(()=>{}); byId("form-title").focus(); }
}
async function send(operation, payload) {
  if (!csrf) {
    const res = await fetch("/api/auth/csrf", {cache:"no-store"});
    if (!res.ok) throw Error("Refresh the page and try again.");
    csrf = (await res.json()).csrf;
  }
  const response = await fetch("/api/auth/" + operation, {
    method:"POST", headers:{"Content-Type":"application/json","X-MyFlow-CSRF":csrf}, body:JSON.stringify(payload),
  });
  const result = await response.json();
  if (!response.ok) {
    if (response.status === 403) csrf = undefined;
    if (response.status === 429 && ["resend", "forgot"].includes(operation)) startCooldown();
    throw Error(typeof result.detail === "string" ? result.detail : "Try again.");
  }
  return result;
}
function startCooldown() {
  clearTimeout(cooldown);
  byId("resend").disabled = true;
  cooldown = setTimeout(() => { byId("resend").disabled = false; }, 60000);
}
async function act(operation) {
  if (busy) return;
  busy = true;
  byId("auth-submit").disabled = true;
  form.setAttribute("aria-busy","true");
  message("Working…");
  try {
    const payload = {email:byId("email").value};
    if (["signup","signin","reset"].includes(operation)) payload.password=password.value;
    if (["verify","reset"].includes(operation)) payload.code=code.value;
    const result = await send(operation,payload);
    if (result.authenticated) {
      message("Verified. Opening your workspace?");
      audio.cue("result").catch(()=>{});
      location.replace("/app");
      return;
    }
    if (operation === "signup") { select("verify"); startCooldown(); }
    if (operation === "forgot" && mode !== "reset") { select("reset"); startCooldown(); return; }
    if (operation === "verify") { select("signin"); message("Email verified. Sign in to continue."); }
    if (operation === "reset") { select("signin"); message("Password reset. Sign in with your new password."); }
    if (operation === "resend" || operation === "forgot" && mode === "reset") {
      startCooldown(); message("If the address can receive a code, check your inbox.");
    }
  } catch (error) {
    if (operation === "signin" && error.message === "Verify your email to continue.") select("verify");
    message(error instanceof TypeError ? "You appear to be offline. Reconnect and try again." : error.message, true);
  } finally {
    password.value = "";
    confirmPassword.value = "";
    code.value = "";
    busy = false;
    byId("auth-submit").disabled = false;
    form.removeAttribute("aria-busy");
  }
}
function matchPasswords() {
  confirmPassword.setCustomValidity(!confirmPassword.disabled && confirmPassword.value
    && password.value !== confirmPassword.value ? "The passwords need to match." : "");
}
password.addEventListener("input",matchPasswords);
confirmPassword.addEventListener("input",matchPasswords);
code.addEventListener("input", () => { code.value = code.value.replace(/[^0-9]/g, "").slice(0,6); });
form.addEventListener("submit", event => {
  event.preventDefault();
  matchPasswords();
  if (form.reportValidity()) void act(mode);
});
for (const button of document.querySelectorAll("[data-mode]")) button.onclick = () => { if (!busy) select(button.dataset.mode); };
byId("verify-existing").onclick = () => select("verify");
byId("auth-new").onclick = () => select("signup");
byId("forgot").onclick = () => select("forgot");
byId("change-email").onclick = () => { select(mode === "verify" ? "signup" : "forgot"); byId("email").focus(); };
byId("resend").onclick = () => { if (byId("email").reportValidity()) void act(mode === "verify" ? "resend" : "forgot"); };
byId("show-password").onclick = () => {
  const show = password.type === "password";
  password.type = show ? "text" : "password";
  byId("show-password").textContent = show ? "Hide" : "Show";
  byId("show-password").setAttribute("aria-pressed",String(show));
};
window.addEventListener("pagehide", () => { audio.hush(); clearTimeout(cooldown); });
window.addEventListener("pageshow", event => { if (event.persisted) location.reload(); });
select("signin",false);
if (new URLSearchParams(location.search).get("reason") === "expired") message("Your session ended. Sign in to reopen your workspace.");
paperTurn(document.querySelector(".auth-card"));
