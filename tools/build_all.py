"""Regenerate every model, texture and preview, plus the overview images, in both versions:
the full models (models/, textures/, previews/) and the lightweight ones (lite/models/, ...).

usage: python tools/build_all.py [model_id ...] [--no-preview]
"""
import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
ROOT = os.path.dirname(HERE)

import artillery  # noqa: E402
import planes  # noqa: E402
import tanks  # noqa: E402
from lite import display_count, make_lite  # noqa: E402
from render_preview import overview, sheet  # noqa: E402

CATALOG = [("tanks", tanks.ALL), ("artillery", artillery.ALL), ("fighters", planes.ALL)]
# overview image -> (catalog folders, columns, tile size)
OVERVIEWS = {"overview.png": (("tanks", "artillery"), 4, (600, 380)),
             "overview_fighters.png": (("fighters",), 3, (640, 360))}
# version -> (folder under the repo, suffix of the model id)
VERSIONS = {"full": ("", ""), "lite": ("lite", "_lite")}


def main(argv):
    only = [a for a in argv if not a.startswith("--")]
    preview = "--no-preview" not in argv
    known = {ident for _, builders in CATALOG for ident in builders}
    unknown = [a for a in only if a not in known]
    if unknown:
        print("unknown model id(s): " + ", ".join(unknown) + "\nknown: " + ", ".join(sorted(known)))
        return 2
    titles = {}
    for folder, builders in CATALOG:
        for ident, build in builders.items():
            if only and ident not in only:
                continue
            full = build()
            full.nudged = full.fix_coplanar()   # the lite model starts from the flicker-free geometry
            lite, report = make_lite(full, folder)
            for version, m in (("full", full), ("lite", lite)):
                base, suffix = VERSIONS[version]
                for d in ("textures", "previews", os.path.join("models", folder)):
                    os.makedirs(os.path.join(ROOT, base, d), exist_ok=True)
                name = ident + suffix
                bb = os.path.join(ROOT, base, "models", folder, name + ".bbmodel")
                titles[bb] = m.title
                tex = os.path.join(ROOT, base, "textures", name + ".png")
                n_el, n_bones = m.save(bb, tex)
                extra = f"  ground angle {m.ground_angle:4.1f} deg" if getattr(m, "ground_angle", None) else ""
                if version == "lite":
                    with open(bb) as fh:
                        extra = f"  {display_count(json.load(fh)):3d} displays, {report['_removed']} hidden cubes removed"
                print(f"{name:27s} {n_el:5d} cubes {n_bones:3d} bones {len(m.animations):2d} animations"
                      f" {len(m.hidden):5d} buried faces{extra}")
                if preview:
                    sheet(bb, os.path.join(ROOT, base, "previews", name + ".png"), m.title)
    if preview and not only:
        for version, (base, suffix) in VERSIONS.items():
            for name, (folders, cols, (w, h)) in OVERVIEWS.items():
                paths = [os.path.join(ROOT, base, "models", f, ident + suffix + ".bbmodel")
                         for f, builders in CATALOG if f in folders for ident in builders]
                overview(paths, os.path.join(ROOT, base, "previews", name), w, h, cols=cols,
                         labels=[titles[p] for p in paths])
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
