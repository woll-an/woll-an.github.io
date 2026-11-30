"""Shared materials so all hero scenes read as one family."""


def add_palette(s):
    s.material("shell", (0.80, 0.81, 0.82), roughness=0.32, metallic=0.25)  # satin light-grey metal
    s.material("graphite", (0.14, 0.145, 0.16), roughness=0.4, metallic=0.5)
    s.material("steel", (0.62, 0.63, 0.66), roughness=0.3, metallic=0.9)
    s.material("rubber", (0.07, 0.07, 0.08), roughness=0.8)
    s.material("accent", (0.91, 0.33, 0.12), roughness=0.4, emission=0.9)  # site orange
    s.material("plinth", (0.11, 0.115, 0.13), roughness=0.6)
    # Darker, futuristic robot finish: gunmetal armour, near-black carbon, cool light seams.
    s.material("armor", (0.27, 0.28, 0.31), roughness=0.22, metallic=0.75)
    s.material("carbon", (0.06, 0.062, 0.07), roughness=0.35, metallic=0.4)
    s.material("glow", (0.35, 0.72, 1.0), roughness=0.4, emission=2.2)


def floor(s, cx=0.0, cy=0.0, n=4, tile=0.6):
    """Raised-floor tiles like the data centre, so all hero scenes share one environment."""
    from splatgen.scene import T
    for i in range(-n, n + 1):
        for j in range(-n, n + 1):
            s.box(T(cx + i * tile, cy + j * tile, -0.01), tile - 0.015, tile - 0.015, 0.02, "plinth")
