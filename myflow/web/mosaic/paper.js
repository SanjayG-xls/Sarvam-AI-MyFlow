const motion = matchMedia("(prefers-reduced-motion: reduce)");
let running;

export function cancelPaperTurn() {
  running?.cancel();
  running = undefined;
}

export function paperTurn(target, direction = 1) {
  cancelPaperTurn();
  if (!target?.animate || document.hidden || motion.matches) return;
  try {
    if (localStorage.getItem("myflow-home-reduce-v1") === "on") return;
  } catch { /* System preference still applies. */ }
  running = target.animate([
    { transform: `perspective(1100px) translateX(${direction * 11}px) rotateY(${direction * -3}deg)`, opacity: .76 },
    { transform: "none", opacity: 1 },
  ], { duration: 240, easing: "cubic-bezier(.2,.75,.25,1)" });
}
motion.addEventListener("change", cancelPaperTurn);
document.addEventListener("visibilitychange", () => { if (document.hidden) cancelPaperTurn(); });
window.addEventListener("pagehide", cancelPaperTurn);
window.addEventListener("storage", event => {
  if (event.key === "myflow-home-reduce-v1") cancelPaperTurn();
});
