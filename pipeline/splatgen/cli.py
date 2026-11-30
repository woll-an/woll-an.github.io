"""Model → splat pipeline.

    uv run splat look    <scene>        quick Blender contact sheet → out/<scene>.look.png (the agent's eyes)
    uv run splat preview <scene>        direct backend, seconds   → out/<scene>.preview.spz
    uv run splat render  <scene>        Blender multi-view render → work/<scene>/dataset
    uv run splat train   <scene>        Brush training            → work/<scene>/brush/*.ply
    uv run splat export  <scene>        trained PLY → SPZ          → out/<scene>.spz
    uv run splat build   <scene>        render + train + export
    uv run splat publish <scene>        copy the best SPZ into the website

Scenes are Python modules in pipeline/scenes/ exposing build() -> Scene.
"""
from __future__ import annotations

import argparse
import importlib
import shutil
import subprocess
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
OUT, WORK = ROOT / "out", ROOT / "work"
SITE_SPLATS = ROOT.parent / "assets" / "splats"
BRUSH = ROOT / "bin" / "brush"


def load(name):
    sys.path.insert(0, str(ROOT))
    return importlib.import_module(f"scenes.{name}").build()


def preview(a):
    from .direct import generate
    from .spz import write_spz
    t = time.time()
    s = generate(load(a.scene), count=a.count)
    OUT.mkdir(exist_ok=True)
    path = OUT / f"{a.scene}.preview.spz"
    write_spz(path, **s)
    print(f"{path.relative_to(ROOT)}: {len(s['pos']):,} splats, {path.stat().st_size / 1e6:.1f} MB, {time.time() - t:.1f}s")


def render(a):
    scene = load(a.scene)
    d = WORK / a.scene
    d.mkdir(parents=True, exist_ok=True)
    (d / "scene.json").write_text(scene.to_json())
    ds = d / "dataset"
    shutil.rmtree(ds, ignore_errors=True)
    subprocess.run(["blender", "-b", "-noaudio", "-P", str(ROOT / "splatgen" / "blender_render.py"), "--",
                    str(d / "scene.json"), str(ds), str(a.views), str(a.res), str(a.samples)], check=True)


def train(a):
    d = WORK / a.scene
    out = d / "brush"
    shutil.rmtree(out, ignore_errors=True)
    out.mkdir(parents=True)
    subprocess.run([str(BRUSH), str(d / "dataset"), "--total-steps", str(a.steps), "--export-every", str(a.steps),
                    "--export-path", str(out), "--max-splats", str(a.max_splats), "--sh-degree", "1",
                    # Grow more, and keep growing for most of the run: thin robot parts need many small splats.
                    "--growth-grad-threshold", str(a.growth), "--growth-select-fraction", "0.2",
                    "--growth-stop-iter", str(int(a.steps * 0.75))], check=True)


def export(a):
    from .spz import ply_to_spz
    plys = sorted((WORK / a.scene / "brush").glob("*.ply"), key=lambda p: p.stat().st_mtime)
    if not plys:
        sys.exit("no trained .ply found; run `splat train` first")
    OUT.mkdir(exist_ok=True)
    path = OUT / f"{a.scene}.spz"
    n = ply_to_spz(plys[-1], path, max_sh_degree=1)
    print(f"{path.relative_to(ROOT)}: {n:,} splats, {path.stat().st_size / 1e6:.1f} MB")


def look(a):
    """Render 4 quick views and tile them into one PNG an agent (or you) can inspect."""
    from PIL import Image
    scene = load(a.scene)
    d = WORK / a.scene / "look"
    shutil.rmtree(d, ignore_errors=True)
    d.mkdir(parents=True)
    (d / "scene.json").write_text(scene.to_json())
    subprocess.run(["blender", "-b", "-noaudio", "-P", str(ROOT / "splatgen" / "blender_render.py"), "--",
                    str(d / "scene.json"), str(d), "4", "384", "16"], check=True, stdout=subprocess.DEVNULL)
    tiles = [Image.open(p).convert("RGBA") for p in sorted((d / "images").glob("*.png"))]
    sheet = Image.new("RGBA", (384 * 2, 384 * 2), (24, 25, 30, 255))
    for i, t in enumerate(tiles):
        sheet.alpha_composite(t, (384 * (i % 2), 384 * (i // 2)))
    OUT.mkdir(exist_ok=True)
    path = OUT / f"{a.scene}.look.png"
    sheet.convert("RGB").save(path)
    print(path.relative_to(ROOT))


def build(a):
    render(a); train(a); export(a)


def publish(a):
    src = OUT / f"{a.scene}.spz"
    if not src.exists() or a.preview:
        src = OUT / f"{a.scene}.preview.spz"
    SITE_SPLATS.mkdir(parents=True, exist_ok=True)
    shutil.copy(src, SITE_SPLATS / f"{a.scene}.spz")
    print(f"published {src.name} → assets/splats/{a.scene}.spz")


def main():
    p = argparse.ArgumentParser(prog="splat", description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = p.add_subparsers(dest="cmd", required=True)
    for name, fn in [("look", look), ("preview", preview), ("render", render), ("train", train), ("export", export), ("build", build), ("publish", publish)]:
        c = sub.add_parser(name)
        c.add_argument("scene")
        c.add_argument("--count", type=int, default=300_000, help="preview: number of splats")
        c.add_argument("--views", type=int, default=140)
        c.add_argument("--res", type=int, default=768)
        c.add_argument("--samples", type=int, default=48)
        c.add_argument("--steps", type=int, default=20_000)
        c.add_argument("--growth", type=float, default=2e-5, help="train: growth gradient threshold (lower grows more)")
        c.add_argument("--max-splats", type=int, default=400_000)
        c.add_argument("--preview", action="store_true", help="publish: use the preview splat")
        c.set_defaults(fn=fn)
    a = p.parse_args()
    a.fn(a)


if __name__ == "__main__":
    main()
