"""Write server-plugin copies of every model into plugin/<plugin>/<category>/, and of every
lightweight model into lite/plugin/<plugin>/<category>/.

usage: python tools/export_plugin.py [--check]

The models in models/ stay plugin-neutral. This script copies each one and renames bones to the
tags the plugins read, so the copy can go straight into the plugin's model folder:

  BetterModel  (plugins/BetterModel/models/)
      controlling seat  seat_driver -> p_seat_driver     ("p" = seat the rider steers from)
      other seats       seat_loader -> sp_seat_loader    ("sp" = passenger seat)
  ModelEngine R4  (plugins/ModelEngine/blueprints/)
      controlling seat  seat_driver -> mount             (the driver seat)
      other seats       seat_loader -> p_seat_loader     (passenger seat)
      + a `hitbox` bone holding one hidden cube: its X/Z size is the entity's hitbox width
        (the narrower side of the model's footprint), its Y size the model's height (aerials
        left out), and the bone's pivot height is the eye height (the controlling seat + 10 px).

Planes are also moved back so that the model's origin, which is where the entity stands, is
under the cockpit instead of in front of the propeller.

Bone uuids and animations are unchanged, so the animations play the same in both plugins.
The controlling seat is the driver in tanks, the pilot in planes and the gun layer in
artillery. --check rebuilds the copies in memory and exits 1 if plugin/ is out of date.

It also prints an estimate of how many display entities BetterModel needs per model: it uses
one item display per bone and per group of cubes whose rotations differ only by a vanilla
element rotation (0, +-22.5 or +-45 degrees about one axis). Cubes at other angles need extra
displays, so the curved fighters are heavy (~200-260) and the tanks and guns light (~15-110).
"""
import copy
import glob
import json
import os
import sys
import uuid

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
ROOT = os.path.dirname(HERE)

from bbgen import euler_to_mat  # noqa: E402
from lite import display_count  # noqa: E402
from validate import world_points  # noqa: E402

CONTROL_SEATS = ("seat_driver", "seat_pilot", "seat_gunner_traverse", "seat_gunner")
# Bone-name prefixes either plugin treats as a tag (the text before the first "_", any case).
TAG_PREFIXES = {"h", "hi", "b", "ob", "p", "sp", "tag", "mtag", "ptag", "glow", "li", "ri",
                "pli", "pri", "ih", "ir", "il", "l", "g", "seg", "segf", "tl", "tlf", "jig", "ik", "limb",
                "phead", "prarm", "plarm", "pbody", "prleg", "plleg", "shadow", "mount", "hitbox"}
EYE_ABOVE_SEAT = 10.0
PILOT_BEHIND_ORIGIN = 8.0
PLUGINS = ("bettermodel", "modelengine")


def bones(items):
    for it in items:
        if isinstance(it, dict):
            yield it
            yield from bones(it.get("children", []))


def control_seat(d):
    names = {b["name"] for b in bones(d["outliner"])}
    for seat in CONTROL_SEATS:
        if seat in names:
            return seat
    raise ValueError("no controlling seat (one of %s)" % ", ".join(CONTROL_SEATS))


def check_names(d, path):
    bad = [b["name"] for b in bones(d["outliner"])
           if not b["name"].startswith("seat_") and b["name"].split("_")[0].lower() in TAG_PREFIXES]
    if bad:
        raise ValueError(f"{path}: bone names read as plugin tags: {', '.join(bad)}")


def rename_seats(d, control, ctrl_name, other_prefix):
    renamed = {}
    for b in bones(d["outliner"]):
        if b["name"].startswith("seat_"):
            new = ctrl_name if b["name"] == control else other_prefix + b["name"]
            renamed[b["uuid"]] = new
            b["name"] = new
    for anim in d.get("animations", []):
        for key, animator in anim.get("animators", {}).items():
            if key in renamed:
                animator["name"] = renamed[key]


def add_hitbox(d, ident, control):
    """ModelEngine's main hitbox: a `hitbox` bone at the top of the outliner with one cube."""
    allp, _, mats = world_points(d, skip=("aerial",))
    lo, hi = allp.min(0), allp.max(0)
    seat = next(b for b in bones(d["outliner"]) if b["name"] == control)
    seat_y = (mats[control] @ np.array(list(seat["origin"]) + [1.0]))[1]
    width = round(float(min(hi[0] - lo[0], hi[2] - lo[2])), 1)
    height = round(float(hi[1]), 1)
    eye = round(min(float(seat_y) + EYE_ABOVE_SEAT, height), 1)
    ns = uuid.uuid5(uuid.NAMESPACE_URL, "ww2-blockbench-models/" + ident)
    cube_id, bone_id = str(uuid.uuid5(ns, "hitbox_cube")), str(uuid.uuid5(ns, "hitbox"))
    face = {"uv": [0, 0, 0, 0], "texture": None}
    d["elements"].append({
        "name": "hitbox", "box_uv": False, "rescale": False, "locked": False,
        "light_emission": 0, "render_order": "default", "allow_mirror_modeling": True,
        "from": [-width / 2, 0.0, -width / 2], "to": [width / 2, height, width / 2],
        "autouv": 0, "color": 1, "origin": [0.0, 0.0, 0.0], "visibility": False,
        "faces": {f: dict(face) for f in ("north", "east", "south", "west", "up", "down")},
        "type": "cube", "uuid": cube_id})
    d["outliner"].append({
        "name": "hitbox", "origin": [0.0, eye, 0.0], "color": 1, "uuid": bone_id,
        "export": True, "mirror_uv": False, "isOpen": False, "locked": False,
        "visibility": True, "autouv": 0, "children": [cube_id]})
    return width, height, eye


def center_plane(d, control):
    """Move a plane so that the model's origin is on the ground just ahead of the pilot. The origin
    is where the server's entity stands: the hitbox is centred on it and the model turns about
    it. In models/ it is in front of the propeller."""
    _, _, mats = world_points(d)
    seat = next(b for b in bones(d["outliner"]) if b["name"] == control)
    dz = float(round((mats[control] @ np.array(list(seat["origin"]) + [1.0]))[2] - PILOT_BEHIND_ORIGIN))
    for e in d["elements"]:
        for k in ("from", "to", "origin"):
            e[k][2] = round(e[k][2] - dz, 4)
    for b in bones(d["outliner"]):
        b["origin"][2] = round(b["origin"][2] - dz, 4)


def export(d, ident, plugin):
    out = copy.deepcopy(d)
    control = control_seat(out)
    if control == "seat_pilot":
        center_plane(out, control)
    info = {}
    if plugin == "modelengine":
        info["hitbox"] = add_hitbox(out, ident, control)
        rename_seats(out, control, "mount", "p_")
    else:
        rename_seats(out, control, "p_" + control, "sp_")
    return out, control, info


# ---- BetterModel display estimate -------------------------------------------------------------
_VANILLA = [np.eye(3)] + [euler_to_mat(v) for a in (22.5, -22.5, 45, -45)
                          for v in ((a, 0, 0), (0, a, 0), (0, 0, a))]


def _vanilla(R):
    return any(np.abs(R - E).max() < 1e-3 for E in _VANILLA)


def _rotation_groups(rots):
    left = [euler_to_mat(r) for r in sorted({tuple(np.round(r, 4)) for r in rots})]
    n = 0
    while left:
        first = left.pop(0)
        n += 1
        best = max(([i for i, R in enumerate(left) if _vanilla((first @ E.T).T @ R)] for E in _VANILLA),
                   key=len)
        left = [R for i, R in enumerate(left) if i not in set(best)]
    return n


def display_estimate(d):
    els = {e["uuid"]: e for e in d["elements"]}
    total = 0

    def walk(items):
        nonlocal total
        rots = [els[i].get("rotation", [0, 0, 0]) for i in items if isinstance(i, str) and i in els]
        if rots:
            total += _rotation_groups(rots)
        for it in items:
            if isinstance(it, dict):
                walk(it.get("children", []))
    walk(d["outliner"])
    return total


def dumps(d):
    return json.dumps(d, separators=(",", ":"))


def main(argv):
    check = "--check" in argv
    trees = [("", "plugin"), ("lite", os.path.join("lite", "plugin"))]
    files = [(src, dst, f) for src, dst in trees
             for f in sorted(glob.glob(os.path.join(ROOT, src, "models", "*", "*.bbmodel")))]
    if not files:
        print("no models found")
        return 1
    stale = []
    for src, dst, path in files:
        folder, name = os.path.split(path)
        cat, ident = os.path.basename(folder), name[:-len(".bbmodel")]
        with open(path, encoding="utf-8") as fh:
            d = json.load(fh)
        check_names(d, path)
        line = f"{ident:27s}"
        for plugin in PLUGINS:
            out, control, info = export(d, ident, plugin)
            dest = os.path.join(ROOT, dst, plugin, cat, name)
            text = dumps(out)
            if check:
                old = open(dest, encoding="utf-8").read() if os.path.exists(dest) else None
                if old != text:
                    stale.append(os.path.relpath(dest, ROOT))
            else:
                os.makedirs(os.path.dirname(dest), exist_ok=True)
                with open(dest, "w", encoding="utf-8") as fh:
                    fh.write(text)
            if "hitbox" in info:
                w, h, eye = info["hitbox"]
                line += f"  ME hitbox {w / 16:4.1f} x {h / 16:3.1f} m, eye {eye / 16:3.1f} m"
        if src == "lite":
            # every cube rotation is a Minecraft one: exactly one display per bone with cubes
            est, n = display_estimate(d), display_count(d)
            if est != n:
                print(f"{ident}: display estimate {est} != bones with cubes {n}")
                return 1
            line = f"{line}  control seat {control:22s} BetterModel  {n:3d} displays"
        else:
            line = f"{line}  control seat {control:22s} BetterModel ~{display_estimate(d):3d} displays"
        print(line)
    if stale:
        print("out of date (run python tools/export_plugin.py): " + ", ".join(stale))
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
