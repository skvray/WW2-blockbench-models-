"""Regenerate every model, texture and preview.

usage: python tools/build_all.py [model_id ...] [--no-preview]
"""
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
ROOT = os.path.dirname(HERE)

import tanks  # noqa: E402
import artillery  # noqa: E402
from render_preview import sheet  # noqa: E402

CATALOG = [("tanks", tanks.ALL), ("artillery", artillery.ALL)]


def main(argv):
    only = [a for a in argv if not a.startswith("--")]
    preview = "--no-preview" not in argv
    for folder, builders in CATALOG:
        os.makedirs(os.path.join(ROOT, "models", folder), exist_ok=True)
        os.makedirs(os.path.join(ROOT, "textures"), exist_ok=True)
        os.makedirs(os.path.join(ROOT, "previews"), exist_ok=True)
        for ident, build in builders.items():
            if only and ident not in only:
                continue
            m = build()
            bb = os.path.join(ROOT, "models", folder, ident + ".bbmodel")
            tex = os.path.join(ROOT, "textures", ident + ".png")
            n_el, n_bones = m.save(bb, tex)
            print(f"{ident:24s} {n_el:5d} cubes {n_bones:4d} bones  -> {os.path.relpath(bb, ROOT)}")
            if preview:
                sheet(bb, os.path.join(ROOT, "previews", ident + ".png"), m.title)


if __name__ == "__main__":
    main(sys.argv[1:])
