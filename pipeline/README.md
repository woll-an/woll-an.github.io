# Model → splat pipeline

Turns a scene written in Python into a Gaussian splat (`.spz`) for the hero on the home page.

```
scenes/<name>.py ──► splat look      Blender contact sheet (seconds)        out/<name>.look.png
        │        ──► splat preview   direct backend: surface-sampled         out/<name>.preview.spz
        │                            Gaussians, baked lighting (~1 s)
        └──────────► splat render    Blender/Cycles, ~100 RGBA views         work/<name>/dataset/
                     splat train     Brush (Metal), photometric training     work/<name>/brush/*.ply
                     splat export    PLY → SPZ v2 (SH degree 1, pruned)      out/<name>.spz
                     splat publish   copy into the site                      ../assets/splats/<name>.spz
```

`splat build <name>` runs render + train + export in one go.

## Setup

- [uv](https://docs.astral.sh/uv/), then run `uv sync` in this folder.
- Blender 4.2 or newer on `PATH` (`brew install --cask blender`). The first Cycles render compiles Metal
  kernels, which takes a few minutes once.
- Brush (<https://github.com/ArthurBrussee/brush>): put the `brush_app` release binary at `bin/brush`.

## Writing a scene

A scene module exposes `build() -> Scene`. Units are metres, Z is up, and the floor is z = 0.

```python
from splatgen.scene import Scene, T, Rz, chain
from ._palette import add_palette

def build():
    s = Scene("demo", target=(0, 0, 0.5))      # target: where cameras look
    add_palette(s)                             # armor, carbon, glow, accent, shell, graphite, steel, rubber, plinth
    s.cylinder(T(0, 0, 0.1), 0.2, 0.2, "plinth")
    s.segment((0, 0, 0.2), (0.3, 0, 0.8), 0.05, "armor")   # capsule between two points
    return s
```

Primitives: `box(m, sx, sy, sz, mat)`, `cylinder(m, r, h, mat)`, `sphere(m, r, mat)`, `capsule(m, r, h, mat)`,
`segment(a, b, r, mat)`. `m` is a 4×4 frame built with `T`, `Rx`, `Ry`, `Rz` and `chain`, so kinematic chains
can be written exactly like forward kinematics (see `scenes/arm.py`, which uses DH parameters).

To model with an agent, Claude Code picks up the project skill in `.claude/skills/splat-scene/`. Describe the
scene you want, and it iterates using `splat look` until the scene looks right, then builds and publishes it.

## Formats

`splatgen/spz.py` writes SPZ v2: gzip, 24-bit fixed-point positions, 8-bit alpha, colour, log-scale and
quaternion xyz, and quantised SH. It also reads standard 3DGS PLY files, so a splat from any trainer (Brush,
gsplat, Postshot, a phone capture) can be converted with `ply_to_spz`.
