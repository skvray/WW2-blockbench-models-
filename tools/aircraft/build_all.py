"""Regenerate every aircraft model, texture and preview, and the aircraft overview image.

usage: python tools/aircraft/build_all.py [model_id ...] [--no-preview]
"""
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
ROOT = os.path.dirname(os.path.dirname(HERE))

import planes  # noqa: E402
from render_preview import overview, sheet  # noqa: E402

CATALOG = [("fighters", planes.ALL)]


def main(argv):
    only = [a for a in argv if not a.startswith("--")]
    preview = "--no-preview" not in argv
    built = []
    for folder, builders in CATALOG:
        os.makedirs(os.path.join(ROOT, "models", folder), exist_ok=True)
        os.makedirs(os.path.join(ROOT, "textures"), exist_ok=True)
        os.makedirs(os.path.join(ROOT, "previews"), exist_ok=True)
        for ident, build in builders.items():
            bb = os.path.join(ROOT, "models", folder, ident + ".bbmodel")
            built.append(bb)
            if only and ident not in only:
                continue
            m = build()
            tex = os.path.join(ROOT, "textures", ident + ".png")
            n_el, n_bones = m.save(bb, tex)
            print(f"{ident:24s} {n_el:5d} cubes {n_bones:4d} bones  ground angle {m.ground_angle:5.1f} deg"
                  f"  -> {os.path.relpath(bb, ROOT)}")
            if preview:
                sheet(bb, os.path.join(ROOT, "previews", ident + ".png"), m.title)
    if preview and not only:
        overview(built, os.path.join(ROOT, "previews", "overview_fighters.png"))


if __name__ == "__main__":
    main(sys.argv[1:])
