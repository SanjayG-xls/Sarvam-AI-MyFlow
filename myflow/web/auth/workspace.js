import { paperTurn } from "../mosaic/paper.js";
import { mountCreditMeter } from "./credit-meter.js";
import { mountSoundSwitch } from "./mosaic-audio.js";

const $account = selector => document.querySelector(selector);
const sound = mountSoundSwitch($account("[data-sound-switch]"), {welcome:false});
let meter;
function cue(kind, direction = 1) {
  if (state.recorder?.state === "recording") return;
  sound.cue(kind,direction).catch(()=>{});
}
window.myflowCue = cue;
window.myflowTabTurn = (previous, next) => {
  const tabs = Array.from(document.querySelectorAll("nav [data-page]"), tab => tab.dataset.page);
  const direction = tabs.indexOf(next) >= tabs.indexOf(previous) ? 1 : -1;
  cue("tab", direction);
  paperTurn($account(next === "builder" ? "#builder" : "#page"), direction);
};
window.myflowHush = () => sound.hush();
window.initMemberControls = member => {
  if (member.legacy) return;
  const account = $account("#member-controls");
  const stamp = $account("#credit-stamp");
  account.hidden = false;
  requestAnimationFrame(() => paperTurn(document.querySelector(".top")));
  $account("#member-email").textContent = member.email;
  $account("#member-avatar").textContent = Array.from(member.email.split("@")[0]).slice(0,2).join("").toLocaleUpperCase();
  $account("#member-settings").onclick = () => { account.open = false; void perform(() => openPage("settings")); };
  $account("#member-sound").onclick = () => {
    account.open = false;
    if (state.page !== "builder") void perform(() => openPage("builder"));
    const settings = $account("#advanced-options");
    if (settings) settings.open = true;
    $account("[data-sound-switch]").focus();
  };
  const invalidations = "BroadcastChannel" in window ? new BroadcastChannel("myflow-member") : null;
  const leave = () => {
    meter?.destroy();
    sound.hush();
    document.body.hidden = true;
    location.replace("/auth?reason=expired");
  };
  invalidations?.addEventListener("message", event => {
    if (event.data === "logout") leave();
    else if (event.data === "credit") void meter.refresh();
  });
  meter = mountCreditMeter({
    read: async () => {
      const snapshot = await api("credits");
      state.accountLive = snapshot.live_enabled === true;
      const statuses = {ready:"Live Sarvam AI", member_empty:"Credits used up",
        rate_limited:"AI is busy. Try again in a minute.",
        budget_exhausted:"Shared AI allowance used up. You can still edit and test workflows.",
        disabled:"Live AI paused", unavailable:"Live AI temporarily unavailable"};
      $account("#member-ai-status").textContent = statuses[snapshot.live_status] || "Live AI paused";
      $account("#mode").textContent = state.accountLive ? "Live Sarvam AI" : "Offline replay";
      return snapshot;
    },
    onExpired: leave,
    render(data) {
      state.memberBalance = data.state === "ready" ? data.remaining : null;
      $account("#credit-retry").hidden = data.state !== "unavailable";
      if (data.state !== "ready"){
        stamp.textContent = data.state === "checking" ? "Checking credits…" : "Credits unavailable";
        $account("#credit-time").textContent = "";
        return;
      }
      const label = `${data.remaining} / ${data.limit} credits`;
      if (stamp.textContent !== label) stamp.textContent = label;
      account.dataset.balance = data.remaining === 0 ? "empty" : data.remaining <= 5 ? "low"
        : data.remaining <= 15 ? "medium" : "high";
      $account("#credit-empty").hidden = data.remaining !== 0;
      $account("#credit-progress").value = data.remaining;
      $account("#credit-time").textContent = `Refills in ${data.countdown} · ${new Date(data.nextRefillAt).toLocaleTimeString([], {hour:"numeric",minute:"2-digit"})}`;
    },
  });
  window.refreshMemberCredits = () => {
    invalidations?.postMessage("credit");
    return meter.refresh();
  };
  $account("#credit-retry").onclick = () => void meter.refresh();
  $account("#member-logout").onclick = async () => {
    try {
      await api("auth/logout",{});
      meter.destroy();
      invalidations?.postMessage("logout");
      document.body.hidden = true;
      location.replace("/");
    } catch (error) { notice(error.message); }
  };
  window.addEventListener("pageshow", async event => {
    if (!event.persisted) return;
    try { if ((await api("me")).id !== member.id) leave(); } catch { leave(); }
  });
  window.addEventListener("pagehide", () => { sound.hush(); });
};
