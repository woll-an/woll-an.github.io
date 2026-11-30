"""Chapter 01 — legged robots: a lean quadruped mid-trot next to a slim humanoid.

Proportions are inspired by today's agile research robots (long, flat quadruped body with thin rear-bending
legs; an athletic, narrow-waisted humanoid), but the design is generic: no logos, our own palette.
"""
import math

import numpy as np

from splatgen.scene import Rx, Rz, Scene, T, chain

from ._palette import add_palette, floor


def leg(s, hip, thigh, shin, hip_pitch, knee, side_offset, r, foot=False, thigh_mat="armor"):
    """Two-segment leg in the x-z plane starting at `hip` (world point).

    Angles are measured from straight down; positive pitch swings forward (+x).
    r = (hip, thigh, knee, shin, foot) radii; foot=True adds a flat humanoid foot.
    """
    r_hip, r_thigh, r_knee, r_shin, r_foot = r
    hip = np.asarray(hip, float) + [0, side_offset, 0]
    k = hip + thigh * np.array([math.sin(hip_pitch), 0, -math.cos(hip_pitch)])
    a = hip_pitch + knee
    f = k + shin * np.array([math.sin(a), 0, -math.cos(a)])
    s.sphere(T(*hip), r_hip, "carbon")
    s.segment(hip, k, r_thigh, thigh_mat)
    s.sphere(T(*k), r_knee, "carbon")
    s.cylinder(chain(T(*k), Rx(math.pi / 2)), r_knee + 0.003, 0.006, "glow")     # knee light ring
    s.segment(k, f, r_shin, "carbon")
    if foot:
        s.box(T(f[0] + 0.035, f[1], f[2] - 0.012), 0.2, 0.075, 0.035, "carbon")
        s.box(T(f[0] + 0.035, f[1], f[2] + 0.007), 0.17, 0.077, 0.004, "glow")
    else:
        s.sphere(T(*f), r_foot, "carbon")
    return f


def drop(thigh, shin, pitch, knee):
    """Vertical distance from hip to foot."""
    return thigh * math.cos(pitch) + shin * math.cos(pitch + knee)


def quadruped(s, origin):
    """Long, flat, narrow body; thin legs whose knees all point backwards; mid-trot."""
    ox, oy = origin
    L, W, H = 0.86, 0.2, 0.12
    thigh = shin = 0.3
    stance, swing = (-0.42, 0.95), (-0.8, 1.55)
    foot_r = 0.025
    z = drop(thigh, shin, *stance) + foot_r + 0.05      # hips sit 5 cm under the body centre
    body = T(ox, oy, z)
    s.box(body, L, W, H, "armor")
    s.box(chain(body, T(0, 0, H / 2 + 0.004)), L * 0.8, W * 0.8, 0.008, "carbon")  # top deck
    s.box(chain(body, T(0, 0, H / 2 + 0.009)), L * 0.7, 0.008, 0.003, "glow")      # spine light
    for dy in (-1, 1):
        s.box(chain(body, T(0, dy * (W / 2 + 0.002), -0.01)), L * 0.78, 0.004, 0.008, "glow")  # side seams
    # Tapered nose and tail.
    for dx in (-1, 1):
        end = chain(body, T(dx * (L / 2 + 0.035), 0, -0.005))
        s.box(end, 0.07, W * 0.86, H * 0.8, "carbon")
    nose = chain(body, T(L / 2 + 0.072, 0, 0))
    s.box(nose, 0.004, W * 0.6, 0.018, "glow")                                      # sensor light bar
    for dy in (-0.045, 0.045):
        s.box(chain(nose, T(0, dy, -0.03)), 0.004, 0.025, 0.016, "accent")          # stereo cameras
    # Trot: diagonal pairs in phase.
    gait = {(1, 1): stance, (-1, -1): stance, (1, -1): swing, (-1, 1): swing}
    for (fx, fy), (pitch, knee) in gait.items():
        hip = (ox + fx * (L / 2 - 0.08), oy, z - 0.05)
        s.box(T(hip[0], oy + fy * 0.085, hip[2]), 0.09, 0.05, 0.07, "carbon")     # hip motor
        leg(s, hip, thigh, shin, pitch, knee, fy * 0.13, r=(0.04, 0.03, 0.03, 0.017, foot_r))


def humanoid(s, origin):
    """Slim, athletic humanoid mid-stride."""
    ox, oy = origin
    thigh = shin = 0.4
    legs = ((-1, (0.3, -0.42)), (1, (-0.22, -0.08)))
    pelvis = np.array([ox, oy, max(drop(thigh, shin, *pk) for _, pk in legs) + 0.04])
    for side, (pitch, knee) in legs:
        leg(s, pelvis, thigh, shin, pitch, knee, side * 0.09, r=(0.05, 0.045, 0.042, 0.034, 0.03), foot=True)
    s.box(T(*(pelvis + [0, 0, 0.04])), 0.14, 0.24, 0.1, "carbon")                    # hips
    s.segment(pelvis + [0, 0, 0.08], pelvis + [0, 0, 0.24], 0.06, "carbon", shape="cylinder")  # waist
    s.cylinder(T(*(pelvis + [0, 0, 0.16])), 0.063, 0.006, "glow")                   # waist ring
    torso = T(*(pelvis + [0, 0, 0.38]))
    s.box(torso, 0.17, 0.3, 0.24, "armor")                                          # chest
    s.box(chain(torso, T(0, 0, -0.14)), 0.13, 0.2, 0.06, "armor")                   # lower ribcage
    s.box(chain(torso, T(0.087, 0, 0.05)), 0.004, 0.2, 0.01, "glow")                # chest light bar
    s.box(chain(torso, T(0.087, 0, -0.03)), 0.004, 0.035, 0.035, "accent")          # core light
    neck = pelvis + [0, 0, 0.53]
    s.cylinder(T(*neck), 0.03, 0.06, "carbon")
    head = T(*(neck + [0, 0, 0.1]))
    s.capsule(head, 0.072, 0.04, "armor")                                           # rounded head
    s.cylinder(head, 0.074, 0.012, "glow")                                          # halo light ring
    s.box(chain(head, T(0.062, 0, 0.0)), 0.02, 0.1, 0.04, "carbon")                 # face plate
    for side, (sh, el) in ((-1, (0.5, 1.1)), (1, (-0.35, 0.7))):
        shoulder = pelvis + [0, side * 0.2, 0.46]
        s.sphere(T(*shoulder), 0.055, "carbon")
        e = shoulder + 0.27 * np.array([math.sin(sh), 0, -math.cos(sh)])
        s.segment(shoulder, e, 0.038, "armor")
        s.sphere(T(*e), 0.038, "carbon")
        s.cylinder(chain(T(*e), Rx(math.pi / 2)), 0.041, 0.006, "glow")             # elbow ring
        a = sh + el
        w = e + 0.25 * np.array([math.sin(a), 0, -math.cos(a)])
        s.segment(e, w, 0.03, "carbon")
        s.sphere(T(*w), 0.034, "armor")


def build():
    s = Scene("legs", target=(0.2, 0, 0.6), radius=2.9)
    add_palette(s)
    quadruped(s, (0.45, -0.45))
    humanoid(s, (-0.15, 0.45))
    floor(s, cx=0.15, n=1, tile=0.62)
    return s
