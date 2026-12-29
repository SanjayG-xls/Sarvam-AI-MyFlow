/* MyFlow Mosaic • dependency-free chapter navigation, browser ES module.
   One stage, each direct [data-page] child owns its own native overflow. */
export function mountScenes(stage, options = {}) {
  const pages = [...stage.querySelectorAll(":scope > [data-page]")];
  const keys = pages.map((p) => p.id);
  if (!pages.length || keys.some((k) => !k) || keys.length !== new Set(keys).size)
    throw Error("Use unique chapter ids");
  const media = matchMedia("(prefers-reduced-motion: reduce)");
  const listen = (el, name, fn, passive = true) => el.addEventListener(name, fn, { passive });
  const reduced = () => media.matches || Boolean(options.quiet?.());
  const nameIndex = (hash) => {
    const name = hash.replace(/^#/, "");
    return keys.indexOf(name === "home" ? "top" : name === "try" ? "example" : name);
  };
  let index = Math.max(0, nameIndex(location.hash));
  let busy = false,
    running = [],
    lastWheel = -1e6,
    sum = 0,
    blockMomentum = false,
    scrolling = false,
    touch = null,
    version = 0;
  const canScroll = (el, dir) =>
    dir > 0 ? el.scrollHeight - el.clientHeight - el.scrollTop > 2 : el.scrollTop > 2;
  const interactive =
    'button,a,input,textarea,select,summary,video,audio,[contenteditable],[role="slider"],[role="tab"],[role="button"],[data-no-page-swipe]';
  function settle() {
    version++;
    running.forEach((anim) => anim.cancel());
    running = [];
    pages.forEach((p, i) => {
      p.hidden = i !== index;
      p.inert = i !== index;
      p.style.removeProperty("z-index");
      p.style.removeProperty("transform-origin");
    });
    busy = false;
    stage.removeAttribute("data-moving");
  }
  function render(previous, initial = false, trigger = null) {
    const current = pages[index];
    current.hidden = false;
    current.inert = false;
    if (!initial) current.scrollTop = 0;
    stage.dataset.active = current.id;
    document.querySelectorAll("[data-to]").forEach((el) => {
      if (el.dataset.to === current.id) el.setAttribute("aria-current", "page");
      else el.removeAttribute("aria-current");
    });
    document.querySelectorAll("[data-step]").forEach((el) => {
      const dest = index + Number(el.dataset.step);
      el.disabled = dest < 0 || dest >= pages.length;
    });
    options.onPage?.(current, index, previous, trigger);
    if (!initial) {
      const heading = current.querySelector("h1,h2,[data-page-title]");
      if (heading) {
        heading.tabIndex = -1;
        heading.focus({ preventScroll: true });
      }
    }
  }
  function run(el, frames, duration, delay = 0, easing = "cubic-bezier(.22,.76,.2,1)") {
    running.push(el.animate(frames, { duration, delay, easing, fill: "both" }));
  }
  function go(dest, mode = "push", trigger = null) {
    const target = typeof dest === "string" ? nameIndex(dest) : dest;
    if (!Number.isInteger(target) || target < 0 || target >= pages.length || target === index) return false;
    if (busy) settle();
    const previous = pages[index],
      current = pages[target],
      dir = target > index ? 1 : -1;
    const oldAnchor = previous.querySelector("[data-bridge]");
    const from = oldAnchor?.getBoundingClientRect();
    index = target;
    if (mode === "push") {
      try {
        history.pushState(history.state, "", "#" + current.id);
      } catch {
        location.hash = current.id;
      }
    }
    render(previous, false, trigger);
    previous.inert = true;
    if (reduced() || !current.animate) {
      settle();
      options.onSettled?.(current);
      return true;
    }
    const n = ++version;
    busy = true;
    stage.dataset.moving = dir > 0 ? "next" : "back";
    previous.style.zIndex = "1";
    current.style.zIndex = "2";
    previous.style.transformOrigin = dir > 0 ? "46% 12%" : "54% 88%";
    current.style.transformOrigin = dir > 0 ? "55% 90%" : "45% 10%";
    try {
      const to = current.querySelector("[data-bridge]")?.getBoundingClientRect();
      const small = stage.clientWidth < 710;
      const t = small ? 560 : 760;
      // The entire printed sheet recedes while a second sheet covers it.
      run(
        previous,
        [
          { transform: "none", opacity: 1, borderRadius: "0px" },
          {
            transform:
              "perspective(1500px) translateY(" + -5 * dir + "%) rotateX(" + 7 * dir + "deg) scale(.92)",
            opacity: 1,
            borderRadius: "32px",
            offset: 0.48,
          },
          {
            transform:
              "perspective(1500px) translateY(" + -21 * dir + "%) rotateX(" + 12 * dir + "deg) scale(.83)",
            opacity: 0.38,
            borderRadius: "36px",
          },
        ],
        t,
      );
      run(
        current,
        [
          {
            transform:
              "perspective(1600px) translateY(" +
              111 * dir +
              "%) rotate(" +
              4 * dir +
              "deg) rotateX(" +
              -7 * dir +
              "deg) scale(.90)",
            borderRadius: "44px",
          },
          {
            transform:
              "perspective(1600px) translateY(" +
              2.6 * dir +
              "%) rotate(" +
              0.55 * dir +
              "deg) rotateX(0deg) scale(.986)",
            borderRadius: "24px",
            offset: 0.81,
          },
          { transform: "none", borderRadius: "0px" },
        ],
        t,
        0,
        "cubic-bezier(.63,.02,.18,1)",
      );
      current.querySelectorAll("[data-enter]").forEach((part, k) => {
        run(
          part,
          [
            { transform: "translateY(" + 26 * dir + "px)", opacity: 0.62 },
            { transform: "none", opacity: 1 },
          ],
          t * 0.43,
          t * (0.42 + 0.048 * Math.min(k, 4)),
        );
      });
      const tile = stage.querySelector(":scope > [data-tile]");
      if (
        from &&
        to &&
        tile &&
        from.width &&
        to.width &&
        from.bottom > 0 &&
        from.top < innerHeight &&
        to.top < innerHeight
      ) {
        const box = stage.getBoundingClientRect();
        const x = (r) => r.left - box.left + r.width / 2 - tile.offsetWidth / 2;
        const y = (r) => r.top - box.top + r.height / 2 - tile.offsetHeight / 2;
        const at = (a, b, r, k) => "translate(" + a + "px," + b + "px) rotate(" + r + "deg) scale(" + k + ")";
        run(
          tile,
          [
            { opacity: 0, transform: at(x(from), y(from), 0, 0.4) },
            { opacity: 1, transform: at(x(from), y(from), 14 * dir, 1), offset: 0.14 },
            {
              opacity: 1,
              transform: at(box.width * 0.51, box.height * 0.39, 135 * dir, small ? 1.55 : 2.2),
              offset: 0.49,
            },
            { opacity: 1, transform: at(x(to), y(to), 265 * dir, 1), offset: 0.88 },
            { opacity: 0, transform: at(x(to), y(to), 270 * dir, 0.5) },
          ],
          t * 1.05,
          0,
          "cubic-bezier(.42,0,.4,1)",
        );
      }
      Promise.all(running.map((a) => a.finished.catch(() => {}))).then(() => {
        if (n !== version) return;
        settle();
        options.onSettled?.(current);
      });
    } catch (error) {
      settle();
      options.onSettled?.(current);
      console.warn("Skipped page animation", error);
    }
    return true;
  }
  const move = (delta) => go(index + delta);
  listen(
    document,
    "click",
    (ev) => {
      const el = ev.target.closest("[data-to],[data-step]");
      if (
        !el ||
        !document.body.contains(el) ||
        ev.defaultPrevented ||
        ev.button !== 0 ||
        ev.ctrlKey ||
        ev.metaKey ||
        ev.altKey ||
        ev.shiftKey
      )
        return;
      if (el.hasAttribute("data-to") && nameIndex(el.dataset.to) < 0) return;
      ev.preventDefault();
      if (el.dataset.to) go(el.dataset.to, "push", el);
      else move(Number(el.dataset.step));
    },
    false,
  );
  const sync = () => {
    const dest = nameIndex(location.hash || keys[0]);
    if (dest >= 0) go(dest, "pop");
  };
  listen(window, "popstate", sync);
  listen(window, "hashchange", sync);
  listen(
    document,
    "keydown",
    (ev) => {
      if (
        ev.defaultPrevented ||
        ev.metaKey ||
        ev.ctrlKey ||
        ev.altKey ||
        ev.shiftKey ||
        ev.target.closest(interactive) ||
        options.suspended?.()
      )
        return;
      const key = ev.key;
      const d = ["ArrowDown", "ArrowRight", "PageDown"].includes(key)
        ? 1
        : ["ArrowUp", "ArrowLeft", "PageUp"].includes(key)
          ? -1
          : 0;
      if (!d) return;
      if (key !== "ArrowRight" && key !== "ArrowLeft" && canScroll(pages[index], d)) {
        // The document itself is locked. Even before first focus, let keys read a tall page.
        ev.preventDefault();
        const distance = key.startsWith("Page") ? pages[index].clientHeight * 0.85 : 48;
        pages[index].scrollBy(0, d * distance);
        return;
      }
      ev.preventDefault();
      if (!ev.repeat && !busy) move(d);
    },
    false,
  );
  listen(
    document,
    "wheel",
    (ev) => {
      if (
        ev.ctrlKey ||
        ev.metaKey ||
        ev.shiftKey ||
        Math.abs(ev.deltaY) <= Math.abs(ev.deltaX) ||
        options.suspended?.() ||
        ev.target.closest("select,input,textarea,[contenteditable],[data-no-page-swipe]")
      )
        return;
      const now = performance.now(),
        dir = Math.sign(ev.deltaY);
      if (now - lastWheel > 190) {
        sum = 0;
        blockMomentum = false;
        scrolling = false;
      }
      lastWheel = now;
      if (busy || blockMomentum) {
        if (ev.cancelable) ev.preventDefault();
        return;
      }
      const pixels = ev.deltaY * (ev.deltaMode === 1 ? 18 : ev.deltaMode === 2 ? stage.clientHeight : 1);
      // Don't turn a page with leftover trackpad momentum from reading it.
      if (scrolling || canScroll(pages[index], dir)) {
        scrolling = true;
        if (!pages[index].contains(ev.target)) {
          ev.preventDefault();
          pages[index].scrollBy(0, pixels);
        }
        return;
      }
      ev.preventDefault();
      if (sum * dir < 0) sum = 0;
      sum += pixels;
      if (Math.abs(sum) >= 50) {
        sum = 0;
        blockMomentum = true;
        move(dir);
      }
    },
    false,
  );
  listen(stage, "touchstart", (ev) => {
    touch = null;
    // A swipe can start on the large linked mascot. A plain tap still plays the demo.
    if (busy || ev.touches.length !== 1 || options.suspended?.()) return;
    if (ev.target.closest(interactive) && !ev.target.closest(".hero-art")) return;
    const p = ev.touches[0];
    touch = {
      x: p.clientX,
      y: p.clientY,
      start: index,
      up: !canScroll(pages[index], 1),
      down: !canScroll(pages[index], -1),
    };
  });
  listen(stage, "touchcancel", () => (touch = null));
  listen(stage, "touchend", (ev) => {
    const start = touch;
    touch = null;
    if (!start || busy || start.start !== index || ev.touches.length) return;
    const p = ev.changedTouches[0],
      dy = start.y - p.clientY,
      dx = start.x - p.clientX;
    if (Math.abs(dy) > 64 && Math.abs(dy) > Math.abs(dx) * 1.45 && (dy > 0 ? start.up : start.down))
      move(Math.sign(dy));
  });
  function syncMotion() {
    if (busy && reduced()) {
      settle();
      options.onSettled?.(pages[index]);
    }
  }
  listen(media, "change", syncMotion);
  listen(window, "storage", syncMotion);
  listen(document, "visibilitychange", () => {
    if (document.hidden) settle();
  });
  render(null, true);
  settle();
  return { sync, syncMotion, settle };
}
