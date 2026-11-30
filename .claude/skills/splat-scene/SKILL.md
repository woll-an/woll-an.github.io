---
name: splat-scene
description: Model a 3D scene in code and turn it into a Gaussian splat for the website hero (arm, cloud, legs, or a new scene). Use when asked to create, change, restyle or re-pose a hero scene, add a new splat, or rebuild/publish splats.
---

# Model → splat loop

Everything lives in `pipeline/` (Python, run with `uv run` from that folder). Read `pipeline/README.md` once.

1. **Model.** Edit or create `pipeline/scenes/<name>.py` with a `build() -> Scene` function. Use the primitives in
   `splatgen/scene.py` (`box`, `cylinder`, `sphere`, `capsule`, `segment`) and the shared materials in
   `scenes/_palette.py`. Units are metres, Z is up, and the floor is z = 0. Keep scenes about 1–3 m across.
2. **Look.** `uv run splat look <name>`, then Read `pipeline/out/<name>.look.png`. It's a 2×2 contact sheet of
   Blender renders from four angles. Check proportions, contact with the floor, intersections, and whether the
   silhouette reads at a glance. Iterate on steps 1–2 until it looks right. Each look takes seconds.
3. **Preview splat.** `uv run splat preview <name>` writes a direct, untrained splat in about 1 s.
   `uv run splat publish <name> --preview` copies it to `assets/splats/`. To see it in the hero, serve the site
   (`python3 -m http.server` from the repo root) and open `/?hero=1` (legs), `/?hero=2` (cloud) or `/?hero=3` (arm). The story runs newest job first.
4. **Final splat.** `uv run splat build <name>` renders about 100 views in Blender, trains with Brush, and exports
   SPZ. It takes minutes, so run it in the background. Then `uv run splat publish <name>`. Check the size: keep
   each `.spz` under about 8 MB, and lower `--max-splats` if it's bigger.
5. **Framing.** Camera framing per scene is in `assets/js/hero-splats.js` (`SCENES`: `target` in scene
   coordinates, `dist`, `elev`, `side`). Adjust it if a new scene is a different size.

Rules: keep the hero palette (dark gunmetal `armor`, near-black `carbon`, cool `glow` light seams, a little orange `accent`). Model generic robots: no logos,
and no copies of a specific commercial product's look. A new hero chapter also needs a `<article class="chapter">`
in `index.html` and an entry in `SCENES`.
