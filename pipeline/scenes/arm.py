"""Chapter 01 — a seven-joint collaborative arm on a plinth (Franka-style kinematics, no branding)."""
import math

from splatgen.scene import Rx, Rz, Scene, T, chain

from ._palette import add_palette, floor

# Modified DH parameters (a, d, alpha) of a common 7-DoF research arm.
DH = [(0, 0.333, 0), (0, 0, -math.pi / 2), (0, 0.316, math.pi / 2), (0.0825, 0, math.pi / 2),
      (-0.0825, 0.384, -math.pi / 2), (0, 0, math.pi / 2), (0.088, 0, math.pi / 2)]
POSE = [0.35, -0.45, -0.1, -2.15, 0.05, 1.95, 1.1]
PLINTH = 0.18


def build():
    s = Scene("arm", target=(0.15, 0.0, 0.55), radius=1.9)
    add_palette(s)
    s.material("rack", (0.12, 0.125, 0.14), roughness=0.5, metallic=0.3)

    # Steel pedestal on the tiled floor, with a thin status light.
    floor(s, n=1, tile=0.5)
    s.box(T(0, 0, PLINTH / 2), 0.36, 0.36, PLINTH, "rack")
    s.box(T(0, 0.181, PLINTH * 0.55), 0.2, 0.004, 0.012, "accent")

    frames = [T(0, 0, PLINTH)]
    m = frames[0]
    for (a, d, alpha), q in zip(DH, POSE):
        m = chain(m, Rx(alpha), T(a, 0, 0), Rz(q), T(0, 0, d))
        frames.append(m)
    flange = chain(m, T(0, 0, 0.107))

    # Base housing.
    s.cylinder(T(0, 0, PLINTH + 0.07), 0.095, 0.14, "armor")
    s.cylinder(T(0, 0, PLINTH + 0.145), 0.098, 0.014, "carbon")
    s.cylinder(T(0, 0, PLINTH + 0.03), 0.097, 0.006, "glow")

    # Links: capsules between consecutive joint origins (skip coincident ones).
    pts = [f[:3, 3] for f in frames] + [flange[:3, 3]]
    for p, q_ in zip(pts[1:], pts[2:]):
        if ((p - q_) ** 2).sum() > 1e-6:
            s.segment(p, q_, 0.058, "armor")
    s.segment(pts[0] + [0, 0, 0.14], pts[1], 0.06, "armor")

    # Joint housings: a white drum along each joint axis with a dark seam ring.
    for i, f in enumerate(frames[1:], start=1):
        r = 0.068 if i < 5 else 0.056
        s.cylinder(f, r, 0.14 if i < 5 else 0.115, "armor")
        s.cylinder(f, r + 0.003, 0.026, "carbon")
        s.cylinder(f, r + 0.004, 0.006, "glow")

    # Hand: flange, gripper body, two fingers and an orange status LED.
    s.cylinder(flange, 0.045, 0.02, "carbon")
    s.cylinder(flange, 0.047, 0.005, "glow")
    hand = chain(flange, Rz(-math.pi / 4), T(0, 0, 0.055))
    s.box(hand, 0.06, 0.2, 0.07, "armor")
    s.box(chain(hand, T(0.031, 0, 0)), 0.004, 0.12, 0.02, "accent")
    for side in (-1, 1):
        s.box(chain(hand, T(0, side * 0.03, 0.065)), 0.022, 0.016, 0.06, "carbon")
    return s
