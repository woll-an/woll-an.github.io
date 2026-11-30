// Hero splat stage: three Gaussian-splat scenes (legs → cloud → arm, newest first) that
// dissolve into one another as the visitor scrolls through the chapters.
// Requires the importmap in index.html (three + @sparkjsdev/spark).
import * as THREE from "three";
import { SparkRenderer, SplatMesh, dyno } from "@sparkjsdev/spark";

// Scenes are modelled Z-up (see pipeline/); three.js is Y-up.
// `target` and `dist` frame each scene; `side` puts it opposite the chapter card.
const SCENES = [
  { key: "legs", target: [0.15, 0, 0.65], dist: 4.3, elev: 0.16, side: 1 },
  { key: "cloud", target: [0, 0, 1.0], dist: 7.0, elev: 0.32, side: -1 },
  { key: "arm", target: [0.1, 0.0, 0.5], dist: 2.7, elev: 0.2, side: 1 },
];
const reduced = matchMedia("(prefers-reduced-motion: reduce)").matches;
const clamp01 = (v) => Math.min(1, Math.max(0, v));
const smooth = (a, b, v) => { const t = clamp01((v - a) / (b - a)); return t * t * (3 - 2 * t); };
const lerp = (a, b, t) => a + (b - a) * t;
const zup = ([x, y, z]) => new THREE.Vector3(x, z, -y);

// Dissolve modifier: t = 0 assembled, 1 scattered & transparent.
function dissolvable(mesh) {
  const t = dyno.dynoFloat(0);
  mesh.objectModifier = dyno.dynoBlock({ gsplat: dyno.Gsplat }, { gsplat: dyno.Gsplat }, ({ gsplat }) => {
    const d = new dyno.Dyno({
      inTypes: { gsplat: dyno.Gsplat, t: "float" },
      outTypes: { gsplat: dyno.Gsplat },
      globals: () => [dyno.unindent(`
        vec3 hero_hash(vec3 p) { p = fract(p * vec3(443.897, 441.423, 437.195)); p += dot(p, p.yzx + 19.19); return fract((p.xxy + p.yzz) * p.zyx); }
      `)],
      statements: ({ inputs, outputs }) => dyno.unindentLines(`
        ${outputs.gsplat} = ${inputs.gsplat};
        vec3 h = hero_hash(${inputs.gsplat}.center);
        float delay = h.x * 0.5;
        float k = clamp((${inputs.t} - delay) / 0.5, 0.0, 1.0);
        k = k * k;
        vec3 dir = normalize(h * 2.0 - 1.0 + vec3(0.0, 0.0, 0.6));
        ${outputs.gsplat}.center += dir * k * (0.6 + h.y * 1.4);
        ${outputs.gsplat}.scales *= mix(1.0, 0.25, k);
        ${outputs.gsplat}.rgba.a *= 1.0 - k;
      `),
    });
    return { gsplat: d.apply({ gsplat, t }).gsplat };
  });
  mesh.updateGenerator();
  return t;
}

export async function start({ canvas, hero, story }) {
  const renderer = new THREE.WebGLRenderer({ canvas, antialias: false, alpha: true });
  renderer.setPixelRatio(Math.min(devicePixelRatio, 1.5));
  const scene = new THREE.Scene();
  const camera = new THREE.PerspectiveCamera(38, 1, 0.05, 100);
  scene.add(new SparkRenderer({ renderer }));

  const items = SCENES.map((cfg) => {
    const mesh = new SplatMesh({ url: new URL(`../splats/${cfg.key}.spz`, import.meta.url).href });
    mesh.rotation.x = -Math.PI / 2;
    mesh.visible = false;
    const t = dissolvable(mesh);
    t.value = 1;
    scene.add(mesh);
    return { cfg, mesh, t, ready: false };
  });
  // Load the first scene before revealing; the rest stream in behind it.
  items.forEach((it) => it.mesh.initialized.then(() => { it.ready = true; }));
  await items[0].mesh.initialized;
  hero.classList.add("has-splat");

  function resize() {
    const w = canvas.clientWidth, h = canvas.clientHeight;
    renderer.setSize(w, h, false);
    camera.aspect = w / h;
    camera.updateProjectionMatrix();
  }
  addEventListener("resize", resize);
  resize();

  // Mouse parallax.
  const pointer = { x: 0, y: 0, sx: 0, sy: 0 };
  addEventListener("pointermove", (e) => {
    pointer.x = (e.clientX / innerWidth) * 2 - 1;
    pointer.y = (e.clientY / innerHeight) * 2 - 1;
  }, { passive: true });

  // f runs 0 → 3 as the three chapters scroll in; see chapterFloat().
  const chapters = [...hero.querySelectorAll(".chapter[data-scene]")];
  function chapterFloat() {
    return chapters.reduce((s, c) => s + clamp01((innerHeight - c.getBoundingClientRect().top) / innerHeight), 0);
  }

  // ?hero=<0..3> pins the story position (used by the splat pipeline for screenshots).
  const q = new URLSearchParams(location.search).get("hero");
  const debugF = q === null ? null : Number(q);
  const intro = performance.now() - (debugF === null ? 0 : 1e5);
  let visible = true;
  new IntersectionObserver(([e]) => { visible = e.isIntersecting; }).observe(hero);

  const target = new THREE.Vector3(), pos = new THREE.Vector3();
  renderer.setAnimationLoop((now) => {
    if (!visible) return;
    const f = debugF ?? chapterFloat();
    const time = (now - intro) / 1000;

    // Visibility weight of each scene (1 = assembled). Transitions straddle the chapter boundaries.
    const assembleIntro = reduced ? 1 : smooth(0, 2.2, time);
    // Cross-dissolve around the chapter boundaries (f = 1.5 and 2.5), overlapping slightly.
    const out = (b) => 1 - smooth(b - 0.3, b + 0.05, f), inn = (b) => smooth(b - 0.05, b + 0.3, f);
    const w = [Math.min(assembleIntro, out(1.5)), inn(1.5) * out(2.5), inn(2.5)];
    items.forEach((it, i) => {
      const tv = it.ready ? 1 - w[i] : 1;
      if (Math.abs(it.t.value - tv) > 1e-4) { it.t.value = tv; it.mesh.updateVersion(); }
      it.mesh.visible = it.ready && tv < 0.999;
    });

    // Camera: blend framings across each transition window.
    const k1 = smooth(1.2, 1.8, f), k2 = smooth(2.2, 2.8, f);
    const blend = (key) => {
      const a = SCENES[0][key], b = SCENES[1][key], c = SCENES[2][key];
      if (Array.isArray(a)) return a.map((_, j) => lerp(lerp(a[j], b[j], k1), c[j], k2));
      return lerp(lerp(a, b, k1), c, k2);
    };
    target.copy(zup(blend("target")));
    const dist = blend("dist"), elev = blend("elev"), side = blend("side");

    pointer.sx += (pointer.x - pointer.sx) * 0.05;
    pointer.sy += (pointer.y - pointer.sy) * 0.05;
    const orbit = (reduced ? 0 : time * 0.06) + f * 0.9 + pointer.sx * 0.12 - 0.6;
    const el = elev + pointer.sy * 0.05;
    pos.set(Math.sin(orbit) * Math.cos(el), Math.sin(el), Math.cos(orbit) * Math.cos(el)).multiplyScalar(dist).add(target);
    camera.position.copy(pos);
    camera.lookAt(target);
    // Shift the framing so the scene sits opposite the chapter card (desktop only).
    const wide = innerWidth > 760;
    camera.setViewOffset(innerWidth, innerHeight, wide ? -side * innerWidth * 0.18 : 0, wide ? 0 : innerHeight * 0.16, innerWidth, innerHeight);

    renderer.render(scene, camera);
  });
}
