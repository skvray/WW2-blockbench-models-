"""Render an animated GIF of each model playing all of its animations one after another.

usage: python tools/render_anim.py [model_id ...]
    writes previews/anim/<model_id>.gif, and lite/previews/anim/<model_id>_lite.gif for the
    lightweight models (give a lite id such as tiger_i_lite to render just that one)

Slow (pure numpy software renderer): about a minute per model, so it is not part of
build_all.py or CI. Every animation plays once at real speed, except that loops shorter than
MIN_SEGMENT repeat until they fill it and loops longer than MAX_SEGMENT are played faster
to fit. Animations that stop (once / hold) stay on their last frame for HOLD seconds.
"""
import glob
import os
import sys

import numpy as np
from PIL import Image, ImageDraw

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
ROOT = os.path.dirname(HERE)

from render_preview import animation_pose, load, render, view_bounds  # noqa: E402

W, H = 400, 250
FPS = 10
MIN_SEGMENT, MAX_SEGMENT, HOLD = 2.0, 4.0, 0.6
YAW, PITCH = 215, 22


def frames_for(anim):
    """The animation times to sample for one animation, one per frame."""
    length, loop = float(anim["length"]), anim.get("loop", "once")
    if loop == "loop":
        dur = min(max(length, MIN_SEGMENT), MAX_SEGMENT)
        speed = max(1.0, length / MAX_SEGMENT)
        times = [(i / FPS * speed) % length for i in range(round(dur * FPS))]
    else:
        n = round(length * FPS)
        times = [length * i / n for i in range(n + 1)] + [length] * round(HOLD * FPS)
    return times


def gif(path, out):
    _, _, _, data = load(path)
    title = data["name"]
    plan = []
    for anim in data.get("animations", []):
        label = f"{title}  -  {anim['name']}"
        plan += [(anim["name"], t, label) for t in frames_for(anim)]
    if not plan:
        return 0
    meshes = [load(path, animation_pose(data, name, t)) for name, t, _ in plan]
    bounds = [view_bounds(m[0], YAW, PITCH) for m in meshes]
    lo, hi = np.min([b[0] for b in bounds], 0), np.max([b[1] for b in bounds], 0)
    frames = []
    for (tris, tex, ts, _), (_, _, label) in zip(meshes, plan):
        im = render(tris, tex, ts, YAW, PITCH, W, H, bounds=(lo, hi))
        ImageDraw.Draw(im).text((8, 6), label, fill=(25, 25, 25))
        frames.append(im.convert("P", palette=Image.ADAPTIVE, colors=128))
    os.makedirs(os.path.dirname(out), exist_ok=True)
    frames[0].save(out, save_all=True, append_images=frames[1:], duration=1000 // FPS, loop=0,
                   optimize=True)
    return len(frames)


def main(argv):
    files = (sorted(glob.glob(os.path.join(ROOT, "models", "*", "*.bbmodel")))
             + sorted(glob.glob(os.path.join(ROOT, "lite", "models", "*", "*.bbmodel"))))
    ids = {os.path.basename(f)[:-len(".bbmodel")]: f for f in files}
    unknown = [a for a in argv if a not in ids]
    if unknown:
        print("unknown model id(s): " + ", ".join(unknown))
        return 2
    for ident in argv or ids:
        base = "lite" if ident.endswith("_lite") else ""
        out = os.path.join(ROOT, base, "previews", "anim", ident + ".gif")
        n = gif(ids[ident], out)
        print(f"{ident:27s} {n:4d} frames  {os.path.getsize(out) / 1e6:5.2f} MB")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
