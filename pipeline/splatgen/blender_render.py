"""Render backend, part 1: runs INSIDE Blender (no numpy/project imports).

    blender -b -P splatgen/blender_render.py -- scene.json out_dir [views] [res] [samples]

Builds the scene from JSON, lights it, renders RGBA views from cameras spread
over a sphere around the target, and writes a NeRF-synthetic / nerfstudio
dataset (transforms.json + images/) that Brush can train on.
"""
import json
import math
import os
import sys

import bpy
from mathutils import Matrix, Vector

argv = sys.argv[sys.argv.index("--") + 1:]
scene_path, out_dir = argv[0], argv[1]
views = int(argv[2]) if len(argv) > 2 else 120
res = int(argv[3]) if len(argv) > 3 else 768
samples = int(argv[4]) if len(argv) > 4 else 96

spec = json.load(open(scene_path))
os.makedirs(os.path.join(out_dir, "images"), exist_ok=True)

# ---------- reset -------------------------------------------------------------
bpy.ops.wm.read_factory_settings(use_empty=True)
scn = bpy.context.scene


def srgb_to_linear(c):
    return c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4


# ---------- materials ---------------------------------------------------------
mats = {}
for name, m in spec["materials"].items():
    mat = bpy.data.materials.new(name)
    mat.use_nodes = True
    bsdf = mat.node_tree.nodes.get("Principled BSDF")
    rgba = [srgb_to_linear(c) for c in m["color"]] + [1.0]
    bsdf.inputs["Base Color"].default_value = rgba
    bsdf.inputs["Roughness"].default_value = m["roughness"]
    bsdf.inputs["Metallic"].default_value = m["metallic"]
    if m["emission"] > 0:
        bsdf.inputs["Emission Color"].default_value = rgba
        bsdf.inputs["Emission Strength"].default_value = m["emission"] * 4
    mats[name] = mat

# ---------- geometry ----------------------------------------------------------
def add(shape, dims):
    if shape == "box":
        bpy.ops.mesh.primitive_cube_add(size=1)
        o = bpy.context.object
        o.scale = dims
        bpy.ops.object.transform_apply(scale=True)
        bev = o.modifiers.new("bevel", "BEVEL")
        bev.width = min(dims) * 0.08
        bev.segments = 3
        return [o]
    if shape == "sphere":
        bpy.ops.mesh.primitive_uv_sphere_add(radius=dims[0], segments=48, ring_count=24)
        return [bpy.context.object]
    r, h = dims
    bpy.ops.mesh.primitive_cylinder_add(radius=r, depth=h, vertices=64)
    objs = [bpy.context.object]
    if shape == "capsule":
        for z in (h / 2, -h / 2):
            bpy.ops.mesh.primitive_uv_sphere_add(radius=r, segments=48, ring_count=24, location=(0, 0, z))
            objs.append(bpy.context.object)
    return objs


for part in spec["parts"]:
    M = Matrix(part["matrix"])
    for o in add(part["shape"], part["dims"]):
        o.matrix_world = M @ o.matrix_world
        o.data.materials.append(mats[part["material"]])
        for poly in o.data.polygons:
            poly.use_smooth = part["shape"] != "box"

lo, hi = Vector(spec["bounds"][0]), Vector(spec["bounds"][1])
target = Vector(spec["target"])
extent = (hi - lo).length / 2
radius = spec["radius"] or extent * 1.9

if spec.get("ground"):
    bpy.ops.mesh.primitive_plane_add(size=extent * 8, location=(target.x, target.y, 0))
    g = bpy.context.object
    g.is_shadow_catcher = True

# ---------- lighting ----------------------------------------------------------
world = bpy.data.worlds.new("world")
scn.world = world
world.use_nodes = True
world.node_tree.nodes["Background"].inputs["Color"].default_value = (0.045, 0.05, 0.06, 1)
world.node_tree.nodes["Background"].inputs["Strength"].default_value = 1.0

def area_light(name, loc, energy, size, color=(1, 1, 1)):
    d = bpy.data.lights.new(name, "AREA")
    d.energy, d.size, d.color = energy, size, color
    o = bpy.data.objects.new(name, d)
    scn.collection.objects.link(o)
    o.location = target + Vector(loc) * radius
    o.rotation_euler = (target - o.location).to_track_quat("-Z", "Y").to_euler()

s = radius ** 2
area_light("key", (0.6, -0.5, 0.8), 70 * s, radius * 0.6, (1.0, 0.95, 0.88))
area_light("fill", (-0.8, 0.4, 0.3), 25 * s, radius * 0.9, (0.85, 0.9, 1.0))
area_light("rim", (-0.2, 0.9, 0.6), 50 * s, radius * 0.4, (1.0, 0.55, 0.35))

# ---------- render settings ---------------------------------------------------
scn.render.engine = "CYCLES"
prefs = bpy.context.preferences.addons["cycles"].preferences
try:
    prefs.compute_device_type = "METAL"
    prefs.get_devices()
    for dev in prefs.devices:
        dev.use = True
    scn.cycles.device = "GPU"
except Exception as e:  # noqa: BLE001
    print("GPU unavailable, using CPU:", e)
scn.cycles.samples = samples
scn.cycles.use_denoising = True
scn.render.film_transparent = True
scn.render.resolution_x = scn.render.resolution_y = res
scn.render.image_settings.file_format = "PNG"
scn.render.image_settings.color_mode = "RGBA"
scn.view_settings.view_transform = "AgX" if "AgX" in [i.identifier for i in scn.view_settings.bl_rna.properties["view_transform"].enum_items] else "Filmic"

cam_data = bpy.data.cameras.new("cam")
cam_data.lens = 40
cam_data.sensor_width = 36
cam = bpy.data.objects.new("cam", cam_data)
scn.collection.objects.link(cam)
scn.camera = cam

# ---------- cameras on a sphere (Fibonacci), mostly upper hemisphere ---------
frames = []
golden = math.pi * (3 - math.sqrt(5))
for i in range(views):
    z = 0.92 - 1.17 * (i + 0.5) / views          # elevation from ~67° down to ~-15°
    rr = math.sqrt(max(0.0, 1 - z * z))
    a = golden * i
    jitter = 1 + 0.12 * math.sin(i * 1.7)          # vary distance for multi-scale detail
    cam.location = target + Vector((rr * math.cos(a), rr * math.sin(a), z)) * radius * jitter
    cam.rotation_euler = (target - cam.location).to_track_quat("-Z", "Y").to_euler()
    bpy.context.view_layer.update()
    name = f"r_{i:03d}"
    scn.render.filepath = os.path.join(out_dir, "images", name + ".png")
    bpy.ops.render.render(write_still=True)
    frames.append({"file_path": f"images/{name}.png", "transform_matrix": [list(r) for r in cam.matrix_world]})
    print(f"[render] {i + 1}/{views}", flush=True)

json.dump(
    {"camera_angle_x": cam_data.angle_x, "w": res, "h": res, "frames": frames},
    open(os.path.join(out_dir, "transforms.json"), "w"),
    indent=1,
)
print("[render] done", out_dir)
