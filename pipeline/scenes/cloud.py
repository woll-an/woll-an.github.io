"""Chapter 02 — infrastructure: two rows of server racks with status LEDs and a cable tray."""
import numpy as np

from splatgen.scene import Scene, T

from ._palette import add_palette

RACK_W, RACK_D, RACK_H = 0.6, 0.9, 2.0


def rack(s, x, y, facing, rng):
    s.box(T(x, y, RACK_H / 2), RACK_W, RACK_D, RACK_H, "rack")
    front = y + facing * (RACK_D / 2 + 0.004)
    s.box(T(x, front, RACK_H / 2), RACK_W * 0.92, 0.006, RACK_H * 0.96, "door")
    # Server units with LEDs.
    for u in range(14):
        z = 0.12 + u * 0.13
        s.box(T(x, front + facing * 0.004, z), RACK_W * 0.84, 0.006, 0.1, "unit")
        for k in range(rng.integers(2, 6)):
            mat = rng.choice(["led_blue", "led_blue", "led_green", "accent"], p=[0.45, 0.2, 0.3, 0.05])
            s.box(T(x - RACK_W * 0.36 + k * 0.035, front + facing * 0.009, z + 0.025), 0.016, 0.004, 0.008, str(mat))


def build():
    s = Scene("cloud", target=(0, 0, 1.0))
    add_palette(s)
    s.material("rack", (0.12, 0.125, 0.14), roughness=0.5, metallic=0.3)
    s.material("door", (0.18, 0.19, 0.21), roughness=0.35, metallic=0.6)
    s.material("unit", (0.08, 0.085, 0.09), roughness=0.6)
    s.material("led_blue", (0.35, 0.6, 1.0), emission=3.0)
    s.material("led_green", (0.35, 0.95, 0.55), emission=3.0)
    s.material("cable", (0.91, 0.33, 0.12), roughness=0.5, emission=0.25)
    rng = np.random.default_rng(7)

    aisle = 0.7  # half-width of the cold aisle
    for i in range(4):
        x = (i - 1.5) * (RACK_W + 0.02)
        rack(s, x, aisle + RACK_D / 2, -1, rng)
        rack(s, x, -aisle - RACK_D / 2, 1, rng)

    # Overhead cable trays with bundled cables running down the aisle.
    span = 4 * (RACK_W + 0.02) + 0.4
    for y in (aisle + RACK_D / 2, -aisle - RACK_D / 2):
        s.box(T(0, y, RACK_H + 0.25), span, 0.32, 0.03, "steel")
        for k in range(5):
            s.segment((-span / 2, y - 0.1 + k * 0.05, RACK_H + 0.29), (span / 2, y - 0.1 + k * 0.05, RACK_H + 0.29),
                      0.014, "cable" if k == 2 else "graphite", shape="cylinder")
    # Floor tiles hint (thin slabs) so the aisle reads as a room.
    for i in range(-3, 4):
        for j in range(-3, 4):
            s.box(T(i * 0.6, j * 0.6, -0.01), 0.585, 0.585, 0.02, "plinth")
    return s
