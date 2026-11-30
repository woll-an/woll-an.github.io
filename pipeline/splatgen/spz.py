"""Read/write Gaussian splats: SPZ v2 (Niantic's compressed format) and 3DGS PLY.

Internal representation (all float32 numpy arrays, N splats):
  pos    (N,3)  world position
  scale  (N,3)  log-scale
  rot    (N,4)  quaternion (w, x, y, z), normalised
  alpha  (N,)   opacity in 0..1 (NOT logit)
  dc     (N,3)  SH degree-0 coefficients
  sh     (N,K,3) higher-order SH coefficients (K = 0, 3, 8 or 15)

SPZ v2 layout (after gzip): 16-byte header (magic "NGSP", version, count,
sh degree, fractional bits, flags, reserved), then per-attribute blocks:
positions (24-bit fixed point), alphas, colours, scales, rotations (xyz), SH.
Verified against a real capture by decoding it.
"""
from __future__ import annotations

import gzip
import struct

import numpy as np

SH_C0 = 0.28209479177387814
COLOR_SCALE = 0.15
SH_DIM = {0: 0, 1: 3, 2: 8, 3: 15}


def rgb_to_dc(rgb):
    return (np.asarray(rgb, np.float32) - 0.5) / SH_C0


def write_spz(path, pos, scale, rot, alpha, dc, sh=None, fractional_bits=12):
    n = len(pos)
    sh = np.zeros((n, 0, 3), np.float32) if sh is None else sh
    degree = {v: k for k, v in SH_DIM.items()}[sh.shape[1]]

    fixed = np.round(np.asarray(pos, np.float64) * (1 << fractional_bits)).astype(np.int64)
    lim = (1 << 23) - 1
    fixed = np.clip(fixed, -lim, lim) & 0xFFFFFF
    pos_b = np.stack([(fixed >> s) & 0xFF for s in (0, 8, 16)], -1).astype(np.uint8)  # (N,3,3)

    q = np.asarray(rot, np.float32)
    q = q / np.linalg.norm(q, axis=1, keepdims=True)
    q = np.where(q[:, :1] < 0, -q, q)                         # w >= 0, store xyz
    u8 = lambda v: np.clip(np.round(v), 0, 255).astype(np.uint8)

    body = b"".join([
        pos_b.tobytes(),
        u8(np.asarray(alpha) * 255).tobytes(),
        u8((np.asarray(dc) * COLOR_SCALE + 0.5) * 255).tobytes(),
        u8((np.asarray(scale) + 10) * 16).tobytes(),
        u8(q[:, 1:] * 127.5 + 127.5).tobytes(),
        u8(sh.reshape(n, -1) * 128 + 128).tobytes(),
    ])
    header = struct.pack("<IIIBBBB", 0x5053474E, 2, n, degree, fractional_bits, 0, 0)
    with open(path, "wb") as f:
        f.write(gzip.compress(header + body, compresslevel=9))


def read_ply(path, max_sh_degree=3):
    """Read a standard 3DGS PLY (as exported by Brush, gsplat, Inria 3DGS)."""
    with open(path, "rb") as f:
        props, n = [], 0
        assert f.readline().strip() == b"ply"
        fmt = f.readline().split()[1]
        assert fmt == b"binary_little_endian", fmt
        while (line := f.readline().strip()) != b"end_header":
            parts = line.split()
            if parts[0] == b"element" and parts[1] == b"vertex":
                n = int(parts[2])
            elif parts[0] == b"property":
                props.append((parts[2].decode(), {b"float": "<f4", b"double": "<f8", b"uchar": "u1"}[parts[1]]))
        data = np.frombuffer(f.read(), dtype=np.dtype(props), count=n)
    g = lambda *k: np.stack([data[x].astype(np.float32) for x in k], -1)
    rest = sorted((p for p, _ in props if p.startswith("f_rest_")), key=lambda s: int(s[7:]))
    k = len(rest) // 3
    sh = g(*rest).reshape(n, 3, k).transpose(0, 2, 1) if k else np.zeros((n, 0, 3), np.float32)
    keep = SH_DIM[min(max_sh_degree, {v: d for d, v in SH_DIM.items()}[k])]
    return dict(
        pos=g("x", "y", "z"),
        scale=g("scale_0", "scale_1", "scale_2"),
        rot=g("rot_0", "rot_1", "rot_2", "rot_3"),
        alpha=1 / (1 + np.exp(-data["opacity"].astype(np.float32))),
        dc=g("f_dc_0", "f_dc_1", "f_dc_2"),
        sh=sh[:, :keep],
    )


def prune(s, min_alpha=0.02):
    keep = s["alpha"] >= min_alpha
    return {k: v[keep] for k, v in s.items()}


def ply_to_spz(ply_path, spz_path, max_sh_degree=1, min_alpha=0.02):
    s = prune(read_ply(ply_path, max_sh_degree), min_alpha)
    write_spz(spz_path, **s)
    return len(s["pos"])
