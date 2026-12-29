import { mountSoundSwitch } from "../auth/mosaic-audio.js";
const motionSetting = "myflow-home-reduce-v1";
export const read = key => { try { return localStorage.getItem(key); } catch { return null; } };
const write = (key, value) => { try { localStorage.setItem(key, value); } catch {} };

export function createEffects(sound, reduce, marker, fragments) {
  const os = matchMedia("(prefers-reduced-motion: reduce)");
  const animations = new Set();
  let frame = 0;
  const audio = mountSoundSwitch(sound);
  const enabled = () => !document.hidden && !os.matches && !reduce.checked;
  function cancel(stopSound = true) {
    cancelAnimationFrame(frame);
    marker.setAttribute("visibility", "hidden");
    for (const animation of animations) animation.cancel();
    animations.clear();
    fragments.replaceChildren();
    if (stopSound) audio.hush();
  }
  const sync = () => {
    reduce.checked = read(motionSetting) === "on";
    document.documentElement.toggleAttribute("data-home-reduce", reduce.checked);
  };
  sync();
  reduce.addEventListener("change", () => {
    write(motionSetting, reduce.checked ? "on" : "off");
    document.documentElement.toggleAttribute("data-home-reduce", reduce.checked);
    cancel();
  });
  window.addEventListener("storage", event => {
    if (event.key === null || event.key === motionSetting) { sync(); cancel(); }
  });
  os.addEventListener?.("change", cancel);
  document.addEventListener("visibilitychange", cancel);
  window.addEventListener("pagehide", cancel);
  function tone(kind, direction = 1) { audio.cue(kind,direction).catch(()=>{}); }
  function animate(element, keyframes, duration, delay = 0) {
    if (!enabled() || !element?.animate) return;
    const animation = element.animate(keyframes, { duration, delay, easing: "cubic-bezier(.2,.75,.25,1)" });
    animations.add(animation);
    animation.finished.then(() => animations.delete(animation), () => animations.delete(animation));
    return animation;
  }
  function trace(paths, input, result, celebrate, playSound) {
    cancel();
    if (playSound) tone("press");
    if (!enabled() || paths.some(path => !path.hasAttribute("d"))) return;
    animate(input, [{ transform: "translateY(-4px)" }, { transform: "none" }], 160);
    marker.setAttribute("visibility", "visible");
    const start = performance.now();
    let ticked = false;
    const draw = now => {
      const elapsed = now - start;
      const branch = elapsed >= 340;
      const path = paths[Number(branch)];
      const progress = Math.min(1, branch ? (elapsed - 340) / 380 : elapsed / 340);
      const point = path.getPointAtLength(path.getTotalLength() * progress);
      marker.setAttribute("transform", `translate(${point.x - 6} ${point.y - 6}) rotate(45 6 6)`);
      if (branch && !ticked) { ticked = true; if (playSound) tone("tick"); }
      if (elapsed < 720) { frame = requestAnimationFrame(draw); return; }
      marker.setAttribute("visibility", "hidden");
      animate(result, [{ transform: "scale(.985)" }, { transform: "none" }], 180);
      if (playSound) tone("result");
      if (!celebrate) return;
      for (let index = 0; index < 5; index++) {
        const tile = document.createElement("i");
        fragments.append(tile);
        animate(tile, [{ transform: "none", opacity: 1 }, {
          transform: `translate(${-8 - index * 9}px,${(index - 2) * 10}px) rotate(${index * 21}deg)`, opacity: 0,
        }], 280)?.finished.then(() => tile.remove(), () => {});
      }
    };
    frame = requestAnimationFrame(draw);
  }
  return { animate, cancel, enabled, tone, trace };
}
