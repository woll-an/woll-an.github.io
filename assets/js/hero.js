// Hero scroll story: activates chapter cards, drives the progress dots and the
// header state. Splat scenes plug in via the `scenes` hook in hero-splats.js;
// without them the CSS fallback backdrop is shown.
const hero = document.getElementById("hero");
const header = document.querySelector(".site-header--overlay");
const chapters = [...document.querySelectorAll(".chapter[data-scene]")];
const dots = [...document.querySelectorAll(".hero__progress i")];
const intro = document.getElementById("hero-intro");

export const story = { progress: 0, chapter: -1, listeners: new Set() };

function update() {
  const rect = hero.getBoundingClientRect();
  const total = hero.offsetHeight - window.innerHeight;
  story.progress = Math.min(1, Math.max(0, -rect.top / Math.max(1, total)));

  const mid = window.innerHeight * 0.55;
  let active = -1;
  chapters.forEach((c, i) => {
    const r = c.getBoundingClientRect();
    if (r.top < mid && r.bottom > mid * 0.6) active = i;
  });
  if (active !== story.chapter) {
    story.chapter = active;
    chapters.forEach((c, i) => c.classList.toggle("is-active", i === active));
    dots.forEach((d, i) => d.classList.toggle("is-on", i === active));
  }
  const introOpacity = Math.max(0, 1 - story.progress * 5);
  intro.style.opacity = String(introOpacity);
  intro.style.pointerEvents = introOpacity > 0.1 ? "" : "none";
  header?.classList.toggle("is-solid", rect.bottom < 64);
  story.listeners.forEach((fn) => fn(story));
}

addEventListener("scroll", update, { passive: true });
addEventListener("resize", update);
update();

// Load splats only when WebGL is available and the visitor hasn't asked for less data.
const saveData = navigator.connection?.saveData;
if (!saveData && document.createElement("canvas").getContext("webgl2")) {
  import("./hero-splats.js")
    .then((m) => m.start({ canvas: document.getElementById("hero-canvas"), hero, story }))
    .catch((err) => console.info("[hero] splats unavailable, using fallback:", err.message));
}

// Deep links (e.g. /#about) jump before fonts and the hero settle; jump again once they have.
if (location.hash.length > 1) {
  const target = document.getElementById(decodeURIComponent(location.hash.slice(1)));
  if (target) document.fonts.ready.then(() => requestAnimationFrame(() => target.scrollIntoView({ behavior: "instant" })));
}
