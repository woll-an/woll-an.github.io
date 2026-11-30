// <arm-demo> — an interactive planar three-joint robot arm.
//
//   <arm-demo></arm-demo>                     forward kinematics: sliders set q0..q2
//   <arm-demo lock="q1 q2"></arm-demo>        lock joints (held at 0, or at lock-values)
//   <arm-demo mode="inverse"></arm-demo>      inverse kinematics: sliders set x, y, φ
//   <arm-demo mode="dynamics"></arm-demo>     dynamics: sliders set joint torques, gravity acts
//   <arm-demo trace></arm-demo>               leave a trail behind the end-effector
//
// Ported from github.com/woll-an/robotics-kinematics (two.js + matter.js) to a
// dependency-free SVG component. Units are SI: metres, radians, newton-metres.

const L = [0.15, 0.15, 0.03];           // link lengths
const REACH = L[0] + L[1] + L[2];       // 0.33 m
const COLORS = ["#2a9d8f", "#e8551e", "#e9b949"];
const NS = "http://www.w3.org/2000/svg";
const fmt = (v, d = 2) => (Math.abs(v) < 5e-3 ? 0 : v).toFixed(d);

// ---------- Kinematics ------------------------------------------------------

export function forward(q) {
  const a0 = q[0], a1 = q[0] + q[1], a2 = q[0] + q[1] + q[2];
  const p1 = [L[0] * Math.cos(a0), L[0] * Math.sin(a0)];
  const p2 = [p1[0] + L[1] * Math.cos(a1), p1[1] + L[1] * Math.sin(a1)];
  const ee = [p2[0] + L[2] * Math.cos(a2), p2[1] + L[2] * Math.sin(a2)];
  return { points: [[0, 0], p1, p2, ee], x: ee[0], y: ee[1], phi: a2 };
}

// Geometric IK for the planar 3R arm (elbow-down branch). Returns null if unreachable.
export function inverse(x, y, phi) {
  const wx = x - L[2] * Math.cos(phi), wy = y - L[2] * Math.sin(phi);
  let c1 = (wx * wx + wy * wy - L[0] ** 2 - L[1] ** 2) / (2 * L[0] * L[1]);
  if (Math.abs(c1) > 1 && Math.abs(c1) < 1 + 1e-6) c1 = Math.sign(c1); // rounding at full stretch
  if (c1 < -1 || c1 > 1) return null;
  const q1 = Math.acos(c1);
  const q0 = Math.atan2(wy, wx) - Math.atan2(L[1] * Math.sin(q1), L[0] + L[1] * Math.cos(q1));
  return [q0, q1, phi - q0 - q1];
}

// ---------- Dynamics (uniform rods, gravity along -y) -----------------------

const M_LINK = [1.0, 1.0, 0.2], G = 9.81, DAMP = [0.08, 0.05, 0.01];

function massMatrix(q) {
  const M = [[0, 0, 0], [0, 0, 0], [0, 0, 0]];
  const ang = [q[0], q[0] + q[1], q[0] + q[1] + q[2]];
  for (let i = 0; i < 3; i++) {
    // Jacobian of link i's centre of mass: column j affects it if j <= i.
    const Jv = [[0, 0, 0], [0, 0, 0]];
    for (let j = 0; j <= i; j++) {
      let sx = 0, sy = 0;
      for (let k = j; k <= i; k++) {
        const len = k === i ? L[k] / 2 : L[k];
        sx += -len * Math.sin(ang[k]);
        sy += len * Math.cos(ang[k]);
      }
      Jv[0][j] = sx; Jv[1][j] = sy;
    }
    const I = (M_LINK[i] * L[i] ** 2) / 12;
    for (let r = 0; r < 3; r++)
      for (let c = 0; c < 3; c++)
        M[r][c] += M_LINK[i] * (Jv[0][r] * Jv[0][c] + Jv[1][r] * Jv[1][c]) + (r <= i && c <= i ? I : 0);
  }
  return M;
}

function gravity(q) {
  const ang = [q[0], q[0] + q[1], q[0] + q[1] + q[2]];
  const g = [0, 0, 0];
  for (let i = 0; i < 3; i++)
    for (let j = 0; j <= i; j++) {
      let sx = 0;
      for (let k = j; k <= i; k++) sx += (k === i ? L[k] / 2 : L[k]) * Math.cos(ang[k]);
      g[j] += M_LINK[i] * G * sx;
    }
  return g;
}

const quad = (M, v) => M.reduce((s, row, r) => s + v[r] * row.reduce((t, m, c) => t + m * v[c], 0), 0);
const matVec = (M, v) => M.map((row) => row.reduce((s, m, c) => s + m * v[c], 0));

// Coriolis/centrifugal term c(q, q̇) = Ṁ q̇ − ½ ∂(q̇ᵀ M q̇)/∂q, by finite differences.
function coriolis(q, qd) {
  const e = 1e-6, M0 = massMatrix(q);
  const Mdot = massMatrix(q.map((v, i) => v + e * qd[i])).map((row, r) => row.map((m, c) => (m - M0[r][c]) / e));
  const base = quad(M0, qd);
  const grad = q.map((_, k) => (quad(massMatrix(q.map((v, i) => (i === k ? v + e : v))), qd) - base) / e);
  return matVec(Mdot, qd).map((v, i) => v - 0.5 * grad[i]);
}

function solve3(A, b) {
  const m = A.map((row, i) => [...row, b[i]]);
  for (let c = 0; c < 3; c++) {
    let p = c;
    for (let r = c + 1; r < 3; r++) if (Math.abs(m[r][c]) > Math.abs(m[p][c])) p = r;
    [m[c], m[p]] = [m[p], m[c]];
    for (let r = c + 1; r < 3; r++) {
      const f = m[r][c] / m[c][c];
      for (let k = c; k < 4; k++) m[r][k] -= f * m[c][k];
    }
  }
  const x = [0, 0, 0];
  for (let r = 2; r >= 0; r--) x[r] = (m[r][3] - m[r].slice(r + 1, 3).reduce((s, v, k) => s + v * x[r + 1 + k], 0)) / m[r][r];
  return x;
}

function step(state, tau, dt) {
  const { q, qd } = state;
  const M = massMatrix(q), c = coriolis(q, qd), g = gravity(q);
  const rhs = tau.map((t, i) => t - c[i] - g[i] - DAMP[i] * qd[i]);
  const qdd = solve3(M, rhs);
  for (let i = 0; i < 3; i++) { qd[i] += qdd[i] * dt; q[i] += qd[i] * dt; }
}

// ---------- Component ------------------------------------------------------

const STYLE = `
  :host { display: block; margin: 1.1rem 0; font-family: var(--mono, ui-monospace, monospace); }
  .frame { border: 1px solid var(--rule, #d6cfc0); border-radius: 8px; overflow: hidden; background: var(--paper-2, #e9e3d6); }
  svg { display: block; width: 100%; height: auto; max-height: 300px; touch-action: none; }
  .grid { stroke: var(--rule, #d6cfc0); stroke-width: .0015; }
  .axis { stroke: var(--ink-3, #807b86); stroke-width: .002; }
  .reach { fill: none; stroke: var(--ink-3, #807b86); stroke-width: .0015; stroke-dasharray: .006 .006; opacity: .6; }
  .base { fill: var(--ink, #17161a); }
  .pin { fill: var(--paper, #f3efe6); }
  .trail { fill: none; stroke: var(--accent, #e8551e); stroke-width: .002; opacity: .55; }
  .target { fill: none; stroke: var(--ink, #17161a); stroke-width: .002; }
  .controls { display: grid; grid-template-columns: repeat(3, 1fr); gap: .5rem 1.25rem; padding: .7rem .9rem; border-top: 1px solid var(--rule, #d6cfc0); background: var(--paper, #f3efe6); }
  label { display: grid; gap: .45rem; font-size: .78rem; color: var(--ink-2, #4a4750); }
  label span { display: flex; justify-content: space-between; }
  label b { font-weight: 500; color: var(--ink, #17161a); }
  input[type=range] { width: 100%; accent-color: var(--c); margin: 0; }
  input:disabled { opacity: .35; }
  .readout { grid-column: 1 / -1; display: flex; flex-wrap: wrap; gap: .3rem 1.5rem; padding-top: .45rem; border-top: 1px dashed var(--rule, #d6cfc0); font-size: .78rem; color: var(--ink-3, #807b86); }
  .readout b { color: var(--ink, #17161a); font-weight: 500; }
  .warn { color: var(--accent-ink, #b8400f); }
  button { justify-self: start; font: inherit; font-size: .75rem; padding: .35rem .7rem; border: 1px solid var(--rule, #d6cfc0); border-radius: 999px; background: transparent; color: var(--ink-2, #4a4750); cursor: pointer; }
  button:hover { border-color: var(--accent, #e8551e); color: var(--ink, #17161a); }
  @media (max-width: 560px) { .controls { grid-template-columns: 1fr; } }
`;

class ArmDemo extends HTMLElement {
  connectedCallback() {
    if (this.shadowRoot) return;
    this.mode = this.getAttribute("mode") || "forward";
    const locked = new Set((this.getAttribute("lock") || "").split(/[\s,]+/).filter(Boolean));
    const lockValues = (this.getAttribute("lock-values") || "").split(/[\s,]+/).filter(Boolean).map(Number);
    this.q = [0, 0, 0];
    this.trail = [];

    const root = this.attachShadow({ mode: "open" });
    root.innerHTML = `<style>${STYLE}</style><div class="frame"><svg viewBox="-0.6 -0.36 1.2 0.72" role="img"></svg><div class="controls"></div></div>`;
    this.svg = root.querySelector("svg");
    this.controls = root.querySelector(".controls");
    this.svg.setAttribute("aria-label", `Interactive planar robot arm, ${this.mode} mode`);
    this.buildScene();

    const specs = {
      forward: [0, 1, 2].map((i) => ({ key: `q${i}`, label: `q${i}`, unit: "rad", min: -Math.PI, max: Math.PI, value: 0 })),
      inverse: [
        { key: "x", label: "x", unit: "m", min: -REACH, max: REACH, value: 0.25 },
        { key: "y", label: "y", unit: "m", min: -REACH, max: REACH, value: 0.1 },
        { key: "phi", label: "φ", unit: "rad", min: -Math.PI, max: Math.PI, value: 0 },
      ],
      dynamics: [
        { key: "t0", label: "τ0", unit: "Nm", min: -5, max: 5, value: 0 },
        { key: "t1", label: "τ1", unit: "Nm", min: -2, max: 2, value: 0 },
        { key: "t2", label: "τ2", unit: "Nm", min: -0.2, max: 0.2, value: 0 },
      ],
    }[this.mode];

    this.inputs = specs.map((s, i) => {
      const el = document.createElement("label");
      el.style.setProperty("--c", COLORS[i]);
      el.innerHTML = `<span>${s.label}<b></b></span><input type="range" min="${s.min}" max="${s.max}" step="${(s.max - s.min) / 400}" value="${s.value}">`;
      const input = el.querySelector("input"), out = el.querySelector("b");
      const k = Number(s.key.replace(/\D/g, ""));
      if (this.mode === "forward" && locked.has(s.key)) {
        input.disabled = true;
        input.value = lockValues[k] ?? 0;
      }
      input.setAttribute("aria-label", `${s.label} in ${s.unit}`);
      const sync = () => { out.textContent = `${fmt(+input.value)} ${s.unit}`; };
      input.addEventListener("input", () => { sync(); this.update(); });
      sync();
      this.controls.append(el);
      return input;
    });
    this.readout = document.createElement("div");
    this.readout.className = "readout";
    this.controls.append(this.readout);

    if (this.mode === "dynamics") {
      this.state = { q: [-Math.PI / 2, 0, 0], qd: [0, 0, 0] };
      const reset = document.createElement("button");
      reset.textContent = "Reset";
      reset.addEventListener("click", () => {
        this.state = { q: [-Math.PI / 2, 0, 0], qd: [0, 0, 0] };
        this.inputs.forEach((i) => { i.value = 0; i.dispatchEvent(new Event("input")); });
        this.trail = [];
      });
      this.controls.append(reset);
      this.running = false;
      new IntersectionObserver(([e]) => {
        this.running = e.isIntersecting;
        if (this.running) this.loop(performance.now());
      }).observe(this);
    }
    this.update();
  }

  el(tag, attrs, parent = this.svg) {
    const n = document.createElementNS(NS, tag);
    for (const [k, v] of Object.entries(attrs)) n.setAttribute(k, v);
    parent.append(n);
    return n;
  }

  buildScene() {
    const g = this.el("g", {});
    for (let v = -0.6; v <= 0.601; v += 0.05) {
      this.el("line", { x1: v, y1: -0.36, x2: v, y2: 0.36, class: "grid" }, g);
      if (Math.abs(v) <= 0.36) this.el("line", { x1: -0.6, y1: v, x2: 0.6, y2: v, class: "grid" }, g);
    }
    this.el("line", { x1: -0.6, y1: 0, x2: 0.6, y2: 0, class: "axis" }, g);
    this.el("line", { x1: 0, y1: -0.36, x2: 0, y2: 0.36, class: "axis" }, g);
    this.el("circle", { cx: 0, cy: 0, r: REACH, class: "reach" }, g);
    // World frame: y up. Flip the arm group.
    this.world = this.el("g", { transform: "scale(1,-1)" });
    this.trailPath = this.el("path", { class: "trail" }, this.world);
    this.targetMark = this.el("circle", { r: 0.008, class: "target", visibility: "hidden" }, this.world);
    this.links = [0, 1].map((i) =>
      this.el("line", { stroke: COLORS[i], "stroke-width": 0.018, "stroke-linecap": "round" }, this.world));
    // End-effector: a wedge from the last joint to the tool tip (3 cm).
    this.ee = this.el("g", {}, this.world);
    this.el("path", { d: `M0,-0.013 L${L[2]},0 L0,0.013 Z`, fill: COLORS[2] }, this.ee);
    this.el("rect", { x: -0.022, y: -0.022, width: 0.044, height: 0.012, rx: 0.003, class: "base", transform: "translate(0,0)" }, this.world).setAttribute("y", -0.026);
    this.joints = [0, 1, 2].map(() => {
      const j = this.el("g", {}, this.world);
      this.el("circle", { r: 0.009, class: "base" }, j);
      this.el("circle", { r: 0.003, class: "pin" }, j);
      return j;
    });
  }

  vals() { return this.inputs.map((i) => +i.value); }

  update() {
    let q, warn = "";
    if (this.mode === "forward") q = this.vals();
    else if (this.mode === "inverse") {
      const [x, y, phi] = this.vals();
      const sol = inverse(x, y, phi);
      if (sol) this.q = sol; else warn = "Out of reach: the arm stays at its last solution.";
      q = this.q;
      this.targetMark.setAttribute("cx", x);
      this.targetMark.setAttribute("cy", y);
      this.targetMark.setAttribute("visibility", "visible");
    } else q = this.state.q;

    const fk = forward(q);
    const P = fk.points;
    this.links.forEach((ln, i) => {
      ln.setAttribute("x1", P[i][0]); ln.setAttribute("y1", P[i][1]);
      ln.setAttribute("x2", P[i + 1][0]); ln.setAttribute("y2", P[i + 1][1]);
    });
    this.ee.setAttribute("transform", `translate(${P[2][0]},${P[2][1]}) rotate(${(fk.phi * 180) / Math.PI})`);
    this.joints.forEach((j, i) => j.setAttribute("transform", `translate(${P[i][0]},${P[i][1]})`));

    if (this.hasAttribute("trace") || this.mode === "dynamics") {
      this.trail.push(`${fk.x.toFixed(4)},${fk.y.toFixed(4)}`);
      if (this.trail.length > 240) this.trail.shift();
      this.trailPath.setAttribute("d", "M" + this.trail.join("L"));
    }

    const wrap = (a) => Math.atan2(Math.sin(a), Math.cos(a));
    const qs = q.map((v, i) => `q${i} <b>${fmt(wrap(v))}</b>`).join(" · ");
    const pose = `x <b>${fmt(fk.x)}</b> m · y <b>${fmt(fk.y)}</b> m · φ <b>${fmt(wrap(fk.phi))}</b> rad`;
    this.readout.innerHTML = this.mode === "forward"
      ? `<span>End-effector pose: ${pose}</span>`
      : `<span>Joints: ${qs} rad</span>${this.mode === "dynamics" ? `<span>${pose}</span>` : ""}${warn ? `<span class="warn">${warn}</span>` : ""}`;
  }

  loop(t) {
    if (!this.running) return;
    const tau = this.vals();
    for (let i = 0; i < 16; i++) step(this.state, tau, 1 / 960);
    this.update();
    requestAnimationFrame((n) => this.loop(n));
  }
}

customElements.define("arm-demo", ArmDemo);
