"""Direct backend: turn a Scene into Gaussians without rendering or training.

Every primitive's surface is sampled uniformly by area. Each sample becomes a
flat Gaussian disc lying in the surface (two large axes, one thin axis along the
normal), coloured by its material with simple baked lighting. It takes seconds,
so it's ideal for iterating on a scene; the render backend gives the final look.
"""
from __future__ import annotations

import colorsys

import numpy as np

from .scene import Scene
from .spz import rgb_to_dc

LIGHT = np.array([0.45, -0.35, 0.82]); LIGHT /= np.linalg.norm(LIGHT)
FILL = np.array([-0.6, 0.5, 0.3]); FILL /= np.linalg.norm(FILL)


def _unit(v):
    return v / np.linalg.norm(v, axis=-1, keepdims=True)


def _sample_sphere_dirs(rng, n):
    return _unit(rng.normal(size=(n, 3)))


def _area(shape, d):
    if shape == "box":
        x, y, z = d
        return 2 * (x * y + y * z + x * z)
    if shape == "sphere":
        return 4 * np.pi * d[0] ** 2
    r, h = d
    if shape == "cylinder":
        return 2 * np.pi * r * h + 2 * np.pi * r * r
    return 2 * np.pi * r * h + 4 * np.pi * r * r  # capsule


def _sample(shape, d, n, rng):
    """Return local points and normals on the surface of one primitive."""
    if shape == "box":
        sx, sy, sz = d
        faces = np.array([sy * sz, sy * sz, sx * sz, sx * sz, sx * sy, sx * sy])
        f = rng.choice(6, n, p=faces / faces.sum())
        u = rng.uniform(-0.5, 0.5, (n, 3)) * d
        axis = f // 2
        sign = np.where(f % 2 == 0, 1.0, -1.0)
        u[np.arange(n), axis] = sign * np.asarray(d)[axis] / 2
        nrm = np.zeros((n, 3)); nrm[np.arange(n), axis] = sign
        return u, nrm
    if shape == "sphere":
        nrm = _sample_sphere_dirs(rng, n)
        return nrm * d[0], nrm
    r, h = d
    side = 2 * np.pi * r * h
    ends = 2 * np.pi * r * r if shape == "cylinder" else 4 * np.pi * r * r
    is_side = rng.uniform(size=n) < side / (side + ends)
    p = np.zeros((n, 3)); nrm = np.zeros((n, 3))
    k = is_side.sum()
    a = rng.uniform(0, 2 * np.pi, k)
    nrm[is_side] = np.stack([np.cos(a), np.sin(a), np.zeros(k)], -1)
    p[is_side] = nrm[is_side] * r + np.stack([np.zeros(k), np.zeros(k), rng.uniform(-h / 2, h / 2, k)], -1)
    m = n - k
    top = rng.uniform(size=m) < 0.5
    if shape == "cylinder":
        rr = r * np.sqrt(rng.uniform(size=m)); a = rng.uniform(0, 2 * np.pi, m)
        cap = np.stack([rr * np.cos(a), rr * np.sin(a), np.where(top, h / 2, -h / 2)], -1)
        cn = np.zeros((m, 3)); cn[:, 2] = np.where(top, 1, -1)
    else:
        cn = _sample_sphere_dirs(rng, m)
        cn[:, 2] = np.abs(cn[:, 2]) * np.where(top, 1, -1)
        cap = cn * r + np.stack([np.zeros(m), np.zeros(m), np.where(top, h / 2, -h / 2)], -1)
    p[~is_side], nrm[~is_side] = cap, cn
    return p, nrm


def _quat_from_z(n):
    """Quaternion (w,x,y,z) rotating +Z onto each normal."""
    z = np.array([0.0, 0.0, 1.0])
    v = np.cross(np.broadcast_to(z, n.shape), n)
    w = 1.0 + n[:, 2]
    q = np.concatenate([w[:, None], v], -1)
    flip = w < 1e-6                                   # normal == -Z
    q[flip] = [0.0, 1.0, 0.0, 0.0]
    return _unit(q)


def _srgb_to_linear(c):
    c = np.asarray(c, float)
    return np.where(c <= 0.04045, c / 12.92, ((c + 0.055) / 1.055) ** 2.4)


def _linear_to_srgb(c):
    c = np.clip(c, 0, 1)
    return np.where(c <= 0.0031308, c * 12.92, 1.055 * c ** (1 / 2.4) - 0.055)


def generate(scene: Scene, count: int = 300_000, seed: int = 0, jitter: float = 0.03):
    rng = np.random.default_rng(seed)
    areas = np.array([_area(p.shape, p.dims) for p in scene.parts])
    counts = np.maximum(16, np.round(areas / areas.sum() * count)).astype(int)
    density = count / areas.sum()                      # samples per m²
    spacing = 1 / np.sqrt(density)

    out = {k: [] for k in ("pos", "nrm", "col", "emit")}
    for part, n in zip(scene.parts, counts):
        mat = scene.materials[part.material]
        lp, ln = _sample(part.shape, part.dims, n, rng)
        m = np.asarray(part.matrix)
        out["pos"].append(lp @ m[:3, :3].T + m[:3, 3])
        out["nrm"].append(_unit(ln @ m[:3, :3].T))
        # Small per-splat colour jitter keeps large flat areas from looking plastic.
        h, l, s = colorsys.rgb_to_hls(*mat.color)
        col = np.array([colorsys.hls_to_rgb(h, np.clip(l + j, 0, 1), s) for j in rng.normal(0, jitter, min(n, 64))])
        out["col"].append(col[rng.integers(0, len(col), n)])
        out["emit"].append(np.full(n, mat.emission))
    pos, nrm, col, emit = (np.concatenate(out[k]) for k in ("pos", "nrm", "col", "emit"))

    # Baked lighting in linear space: key + fill + hemispherical ambient.
    lin = _srgb_to_linear(col)
    key = np.clip(nrm @ LIGHT, 0, 1)
    fill = np.clip(nrm @ FILL, 0, 1)
    sky = 0.5 + 0.5 * nrm[:, 2]
    shade = 0.18 + 0.75 * key + 0.25 * fill + 0.22 * sky
    lit = np.where(emit[:, None] > 0, lin * (1 + emit[:, None]), lin * shade[:, None])
    rgb = _linear_to_srgb(lit)

    n = len(pos)
    s = spacing * 0.75
    scale = np.log(np.stack([np.full(n, s), np.full(n, s), np.full(n, s * 0.12)], -1))
    return dict(
        pos=pos.astype(np.float32),
        scale=scale.astype(np.float32),
        rot=_quat_from_z(nrm).astype(np.float32),
        alpha=np.full(n, 0.92, np.float32),
        dc=rgb_to_dc(rgb).astype(np.float32),
    )
