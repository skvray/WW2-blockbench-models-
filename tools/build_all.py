"""Regenerate every model, texture and preview, plus the two overview images.

usage: python tools/build_all.py [model_id ...] [--no-preview]
"""
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
ROOT = os.path.dirname(HERE)

import artillery  # noqa: E402
import planes  # noqa: E402
import tanks  # noqa: E402
from render_preview import overview, sheet  # noqa: E402

CATALOG = [("tanks", tanks.ALL), ("artillery", artillery.ALL), ("fighters", planes.ALL)]
# overview image -> (catalog folders, columns, tile size)
OVERVIEWS = {"overview.png": (("tanks", "artillery"), 4, (600, 380)),
             "overview_fighters.png": (("fighters",), 3, (640, 360))}


def main(argv):
    only = [a for a in argv if not a.startswith("--")]
    preview = "--no-preview" not in argv
    known = {ident for _, builders in CATALOG for ident in builders}
    unknown = [a for a in only if a not in known]
    if unknown:
        print("unknown model id(s): " + ", ".join(unknown) + "\nknown: " + ", ".join(sorted(known)))
        return 2
    for d in ("textures", "previews"):
        os.makedirs(os.path.join(ROOT, d), exist_ok=True)
    titles = {}
    for folder, builders in CATALOG:
        os.makedirs(os.path.join(ROOT, "models", folder), exist_ok=True)
        for ident, build in builders.items():
            bb = os.path.join(ROOT, "models", folder, ident + ".bbmodel")
            if only and ident not in only:
                continue
            m = build()
            titles[bb] = m.title
            tex = os.path.join(ROOT, "textures", ident + ".png")
            n_el, n_bones = m.save(bb, tex)
            extra = f"  ground angle {m.ground_angle:4.1f} deg" if getattr(m, "ground_angle", None) else ""
            print(f"{ident:22s} {n_el:5d} cubes {n_bones:3d} bones {len(m.animations):2d} animations"
                  f" {len(m.hidden):5d} buried faces{extra}")
            if preview:
                sheet(bb, os.path.join(ROOT, "previews", ident + ".png"), m.title)
    if preview and not only:
        for name, (folders, cols, (w, h)) in OVERVIEWS.items():
            paths = [os.path.join(ROOT, "models", f, ident + ".bbmodel")
                     for f, builders in CATALOG if f in folders for ident in builders]
            overview(paths, os.path.join(ROOT, "previews", name), w, h, cols=cols,
                     labels=[titles[p] for p in paths])
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
