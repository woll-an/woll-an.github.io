"""Scene description shared by both splat backends.

A scene is a flat list of primitive parts (box, cylinder, sphere, capsule), each
with a world transform and a named material. Scenes are written as small Python
modules in `pipeline/scenes/` that call the helpers here, so an agent can model
something by editing code, preview it in seconds (direct backend), then produce
the final splat with Blender + Brush (render backend).

Conventions: metres, right-handed, Z up (as in Blender and in robotics).
"""
from __future__ import annotations

import json
import math
from dataclasses import asdict, dataclass, field

import numpy as np


# ---------- transforms --------------------------------------------------------

def T(x=0.0, y=0.0, z=0.0) -> np.ndarray:
    m = np.eye(4)
    m[:3, 3] = (x, y, z)
    return m


def _rot(axis: int, a: float) -> np.ndarray:
    c, s = math.cos(a), math.sin(a)
    m = np.eye(4)
    i, j = [(1, 2), (2, 0), (0, 1)][axis]
    m[i, i], m[i, j], m[j, i], m[j, j] = c, -s, s, c
    return m


def Rx(a): return _rot(0, a)
def Ry(a): return _rot(1, a)
def Rz(a): return _rot(2, a)


def chain(*ms) -> np.ndarray:
    out = np.eye(4)
    for m in ms:
        out = out @ m
    return out


# ---------- materials & parts -------------------------------------------------

@dataclass
class Material:
    color: tuple[float, float, float]          # sRGB 0..1
    roughness: float = 0.5
    metallic: float = 0.0
    emission: float = 0.0                      # >0 makes it glow in its own color


@dataclass
class Part:
    shape: str                                 # box | cylinder | sphere | capsule
    dims: tuple[float, ...]                    # box: (sx, sy, sz); cylinder/capsule: (r, h); sphere: (r,)
    matrix: list                               # 4x4 world transform, row-major
    material: str


@dataclass
class Scene:
    name: str
    materials: dict[str, Material] = field(default_factory=dict)
    parts: list[Part] = field(default_factory=list)
    # Camera rig hints for the render backend.
    target: tuple[float, float, float] = (0.0, 0.0, 0.5)
    radius: float | None = None                # camera distance; default from bounds
    ground: bool = False                       # add a shadow-catching floor at z=0

    def material(self, name, color, **kw):
        self.materials[name] = Material(tuple(color), **kw)
        return name

    def _add(self, shape, dims, m, mat):
        self.parts.append(Part(shape, tuple(float(d) for d in dims), np.asarray(m, float).tolist(), mat))

    # Primitives are centred on the given frame; cylinders/capsules run along its local Z.
    def box(self, m, sx, sy, sz, mat): self._add("box", (sx, sy, sz), m, mat)
    def cylinder(self, m, r, h, mat): self._add("cylinder", (r, h), m, mat)
    def sphere(self, m, r, mat): self._add("sphere", (r,), m, mat)
    def capsule(self, m, r, h, mat): self._add("capsule", (r, h), m, mat)

    def segment(self, a, b, r, mat, shape="capsule"):
        """A cylinder/capsule between two world points."""
        a, b = np.asarray(a, float), np.asarray(b, float)
        d = b - a
        h = float(np.linalg.norm(d))
        z = d / h
        x = np.cross(z, [0, 0, 1] if abs(z[2]) < 0.9 else [1, 0, 0])
        x /= np.linalg.norm(x)
        y = np.cross(z, x)
        m = np.eye(4)
        m[:3, 0], m[:3, 1], m[:3, 2], m[:3, 3] = x, y, z, (a + b) / 2
        getattr(self, shape)(m, r, h, mat)

    def bounds(self):
        pts = []
        for p in self.parts:
            m = np.asarray(p.matrix)
            ext = max(p.dims) if p.shape != "box" else max(p.dims) / 2
            pts += [m[:3, 3] - ext, m[:3, 3] + ext]
        pts = np.array(pts)
        return pts.min(0), pts.max(0)

    def to_json(self) -> str:
        d = asdict(self)
        lo, hi = self.bounds()
        d["bounds"] = [lo.tolist(), hi.tolist()]
        return json.dumps(d)
