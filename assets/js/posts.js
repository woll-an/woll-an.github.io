// Single source of truth for the writing: standalone posts and the "How robot arms move" series.
// Used by the home page, the writing index and each post's pager.

// Standalone posts, newest first.
export const posts = [
  { slug: "newton-on-metal", title: "Running Newton physics on a Mac's GPU", desc: "Porting a CUDA-only robot simulator to Apple's GPU, and what it took to make it fast.", date: "2026-11", minutes: 7 },
];

export const series = [
  { slug: "robot-pose", title: "Where is the robot?", desc: "Cartesian space, coordinate frames and what a pose really is.", minutes: 6 },
  { slug: "transformation-matrices", title: "Transformation matrices", desc: "Rotating and translating with a single matrix, and chaining frames together.", minutes: 8 },
  { slug: "forward-kinematics", title: "Forward kinematics", desc: "From joint angles to the pose of the end-effector.", minutes: 7 },
  { slug: "inverse-kinematics", title: "Inverse kinematics", desc: "From a goal pose back to joint angles, solved algebraically and geometrically.", minutes: 8 },
  { slug: "jacobian", title: "The robot Jacobian", desc: "How joint velocities turn into end-effector velocities.", minutes: 6 },
  { slug: "singularities", title: "Singularities", desc: "Configurations where a robot loses a degree of freedom, and how to find them.", minutes: 5 },
  { slug: "dynamics", title: "Dynamics", desc: "Mass, gravity, Coriolis forces and the torques that actually move a robot.", minutes: 7 },
  { slug: "impedance-control", title: "Impedance control", desc: "Making a robot behave like a spring when it touches the world.", minutes: 8 },
];

export function renderPostList(ol, base = "") {
  if (!ol) return;
  ol.innerHTML = series.map((p) => `
    <li><a href="${base}${p.slug}/">
      <span><span class="post-list__title">${p.title}</span><span class="post-list__desc">${p.desc}</span></span>
      <span class="post-list__meta">${p.minutes} min</span>
    </a></li>`).join("");
}

const month = (d) => new Date(`${d}-01T12:00:00`).toLocaleDateString("en-US", { month: "short", year: "numeric" });

export function renderPosts(ol, base = "") {
  if (!ol) return;
  ol.innerHTML = posts.map((p) => `
    <li><a href="${base}${p.slug}/">
      <span><span class="post-list__title">${p.title}</span><span class="post-list__desc">${p.desc}</span></span>
      <span class="post-list__meta">${month(p.date)} · ${p.minutes} min</span>
    </a></li>`).join("");
}

export function renderPager(el, slug) {
  const i = series.findIndex((p) => p.slug === slug);
  if (!el || i < 0) return;
  const prev = series[i - 1], next = series[i + 1];
  el.innerHTML =
    (prev ? `<a class="prev" href="../${prev.slug}/"><small>← Previous</small><strong>${prev.title}</strong></a>` : `<a class="prev" href="../../#writing"><small>← Series</small><strong>All parts</strong></a>`) +
    (next ? `<a class="next" href="../${next.slug}/"><small>Next →</small><strong>${next.title}</strong></a>` : `<a class="next" href="../../#writing"><small>Series →</small><strong>All parts</strong></a>`);
}
