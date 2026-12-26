"""Structural, world-space and animation checks for every .bbmodel in models/ and lite/models/
(run from anywhere).

Checks what Blockbench's bbmodel codec relies on: meta/format fields, every element referenced
exactly once by the outliner, unique UUIDs, unique bone (group) names, valid texture indices,
UVs inside the texture, from <= to, finite numbers, embedded PNG decodes at the declared size.
Also reports cube rotations that are not single-axis multiples of 22.5 deg (fine in Blockbench's
Generic Model format, but some Minecraft Java exporters only accept those).

World-space checks, done with every bone rotation applied:
  * all the animation bones exist (turret, gun, barrel, wheels...; plane, propeller, canopy, gear...),
  * the model stands on the ground (y = 0): it touches it (tanks: tracks, guns: wheels / spades /
    platform, planes: both main wheels and the tail wheel) and nothing is more than GROUND_TOL
    below it,
  * every moving part pivots on itself,
  * (planes) the propeller disc clears the ground at every blade angle,
  * no marking (lettering, insignia, muzzle bore) is sunk into the surface it lies on.

Animation checks: every animator points at an existing bone of the same name, keyframes are
inside the animation, values are numbers, loop modes and channels are valid, UUIDs are unique.

Lightweight models (lite/models/) are checked the same way where their bones allow, and also:
  * every cube rotation is a Minecraft element rotation (none, or 22.5 / 45 deg about one axis),
  * every cube is within DELTA (lite.py; MARK_DELTA for marking plates) of the same cube in the
    full model, in world space, and no marking of the full model is missing,
  * every lite animation is the full model's animation, minus the bones the lite model merged,
  * tank tracks reach the ground, plane wheels and tail wheel touch it.

Exit status 1 if any model has an error (used by the GitHub Actions workflow).
"""
import base64
import glob
import io
import json
import math
import os
import sys

import numpy as np
from PIL import Image

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "tools"))

from lite import DELTA, MARK_DELTA, NORMAL, display_count, legal_rotation  # noqa: E402


# The flicker fix (bbgen.py) moves touching undersides apart by a few hundredths of a unit, so the
# lowest one may sit this far below the ground (0.1 units = 6 mm in game).
GROUND_TOL = 0.1
TANK_BONES = ["hull", "track_left", "track_right", "suspension_left", "suspension_right", "turret", "gun", "barrel"]
TANK_MOVING = ["turret", "gun", "barrel", "hatch_", "wheel_", "sprocket_", "idler_", "roller_"]
GUN_BONES = ["carriage", "gun", "barrel"]
GUN_MOVING = ["carriage", "gun", "barrel", "trail_", "wheel_", "outrigger_"]
REQUIRED_BONES = ["plane", "fuselage", "canopy", "propeller", "wing_left", "wing_right", "aileron_left",
                  "aileron_right", "tail", "elevator", "rudder", "gear_left", "gear_right", "wheel_left",
                  "wheel_right", "tailwheel", "wheel_tail", "seat_pilot"]


def _rot(e):
    x, y, z = (math.radians(a) for a in e)
    Rx = np.array([[1, 0, 0], [0, math.cos(x), -math.sin(x)], [0, math.sin(x), math.cos(x)]])
    Ry = np.array([[math.cos(y), 0, math.sin(y)], [0, 1, 0], [-math.sin(y), 0, math.cos(y)]])
    Rz = np.array([[math.cos(z), -math.sin(z), 0], [math.sin(z), math.cos(z), 0], [0, 0, 1]])
    return Rz @ Ry @ Rx


def _affine(origin, rot):
    M = np.eye(4)
    if rot:
        o = np.array(origin, float)
        R = _rot(rot)
        M[:3, :3] = R
        M[:3, 3] = o - R @ o
    return M


def world_points(d, skip=()):
    """{bone name: (N, 3) world-space corner points of every cube inside it (recursively)},
    plus {bone name: 4x4 world transform of the bone}. Cubes whose names start with one of
    `skip` are left out."""
    els = {e["uuid"]: e for e in d["elements"] if not e["name"].startswith(tuple(skip))}
    pts, mats = {}, {}

    def corners(e, M):
        lo, hi = np.array(e["from"], float), np.array(e["to"], float)
        Me = M @ _affine(e["origin"], e.get("rotation"))
        out = []
        for i in range(8):
            p = np.array([hi[k] if (i >> k) & 1 else lo[k] for k in range(3)] + [1.0])
            out.append((Me @ p)[:3])
        return out

    def walk(items, M, path):
        acc = []
        for it in items:
            if isinstance(it, str):
                if it in els:
                    acc += corners(els[it], M)
            else:
                Mg = M @ _affine(it["origin"], it.get("rotation"))
                mats[it["name"]] = Mg
                sub = walk(it.get("children", []), Mg, path + [it["name"]])
                pts[it["name"]] = np.array(sub) if sub else np.zeros((0, 3))
                acc += sub
        return acc
    allp = walk(d["outliner"], np.eye(4), [])
    return np.array(allp), pts, mats


def element_corners(d):
    """{element uuid: (name, (8, 3) world-space corners)} with every bone rotation applied."""
    els = {e["uuid"]: e for e in d["elements"]}
    out = {}

    def walk(items, M):
        for it in items:
            if isinstance(it, str):
                e = els[it]
                lo, hi = np.array(e["from"], float), np.array(e["to"], float)
                Me = M @ _affine(e["origin"], e.get("rotation"))
                P = np.array([[hi[k] if (i >> k) & 1 else lo[k] for k in range(3)] + [1.0] for i in range(8)])
                out[it] = (e["name"], (P @ Me.T)[:, :3])
            else:
                walk(it.get("children", []), M @ _affine(it["origin"], it.get("rotation")))
    walk(d["outliner"], np.eye(4))
    return out


def marking_face(e):
    """The visible face of a marking plate (thin cube, every other face on one clear pixel): the
    lettering, insignia and black muzzle bores. None for any other cube."""
    uv = {f: tuple(v["uv"]) for f, v in e["faces"].items() if v.get("texture") is not None}
    vals = list(uv.values())
    if len(vals) == 6:
        common = max(set(vals), key=vals.count)
        face = next((f for f in uv if uv[f] != common), None)
        if vals.count(common) != 5:
            return None
    elif len(vals) == 1:
        face = next(iter(uv))
    else:
        return None
    ax = NORMAL[face][0]
    return face if e["to"][ax] - e["from"][ax] <= 0.35 else None


def check_markings(d, errors, limit=0.25):
    """No marking may be sunk into the surface it lies on: at most `limit` of its face covered
    (a fitting may stand on a marking)."""
    els = {e["uuid"]: e for e in d["elements"]}
    cubes = []

    def walk(items, M):
        for it in items:
            if isinstance(it, str):
                cubes.append((els[it], M @ _affine(els[it]["origin"], els[it].get("rotation"))))
            else:
                walk(it.get("children", []), M @ _affine(it["origin"], it.get("rotation")))
    walk(d["outliner"], np.eye(4))
    inv = np.linalg.inv(np.array([M for _, M in cubes]))
    lo = np.array([e["from"] for e, _ in cubes], float)[:, None] + 1e-4
    hi = np.array([e["to"] for e, _ in cubes], float)[:, None] - 1e-4
    g = np.linspace(0.05, 0.95, 12)
    for e, M in cubes:
        face = marking_face(e)
        if face is None:
            continue
        ax, sgn = NORMAL[face]
        u, v = [a for a in range(3) if a != ax]
        a, b = np.array(e["from"], float), np.array(e["to"], float)
        P = np.ones((len(g) ** 2, 4))
        P[:, ax] = (b[ax] if sgn > 0 else a[ax]) + sgn * 0.003
        P[:, u] = np.repeat(a[u] + g * (b - a)[u], len(g))
        P[:, v] = np.tile(a[v] + g * (b - a)[v], len(g))
        L = np.einsum("nij,pj->npi", inv @ M, P)[:, :, :3]
        covered = np.all((L > lo) & (L < hi), 2).any(0).mean()
        if covered > limit:
            errors.append(f"marking {e['name']} is {covered:.0%} hidden inside other cubes")


def check_lite(d, kind, full_path, errors, notes):
    """World-space, fidelity and animation checks of a lightweight model against its full model."""
    names = [b["name"] for b in _bones(d["outliner"])]
    required = {"tanks": ["hull", "turret", "gun", "barrel"], "artillery": ["carriage", "gun", "barrel"],
                "fighters": ["plane", "fuselage", "canopy", "propeller", "aileron_left", "aileron_right",
                             "elevator", "rudder", "gear_left", "gear_right", "seat_pilot"]}[kind]
    missing = [b for b in required if b not in names]
    if missing:
        errors.append(f"missing bones: {', '.join(missing)}")
        return
    allp, pts, mats = world_points(d, skip=("spade",))
    corners = element_corners(d)
    low = allp[:, 1].min()
    if low < -GROUND_TOL:
        errors.append(f"geometry {low:.2f} units below the ground")
    if low > 0.3:
        errors.append(f"model floats {low:.2f} units above the ground")
    if kind == "tanks":
        for side, sgn in (("left", -1), ("right", 1)):
            ys = [P[:, 1].min() for n, P in corners.values() if n.startswith("link_") and sgn * P[:, 0].mean() > 0]
            if not ys or abs(min(ys)) > 0.3:
                errors.append(f"{side} track does not reach the ground")
    if kind == "fighters":
        for g in ("gear_left", "gear_right"):
            if abs(pts[g][:, 1].min()) > 0.05:
                errors.append(f"{g} wheel does not touch the ground")
        tail = [P[:, 1].min() for n, P in corners.values() if n.startswith("tailwheel_tyre")]
        if not tail or abs(min(tail)) > 0.05:
            errors.append("tail wheel does not touch the ground")
    animated = sorted({an["name"] for a in d.get("animations", []) for an in a["animators"].values()})
    check_pivots(d, animated, pts, mats, errors)

    # against the full model
    with open(full_path) as fh:
        full = json.load(fh)
    fc = element_corners(full)
    worst, worst_mark, missing_el = 0.0, 0.0, 0
    marks = {e["uuid"] for e in d["elements"] if marking_face(e)}
    lost = {e["uuid"]: e["name"] for e in full["elements"] if marking_face(e) and e["uuid"] not in marks}
    if lost:
        errors.append(f"markings missing: {', '.join(sorted(lost.values()))}")
    for u, (n, P) in corners.items():
        if u not in fc:
            missing_el += 1
            continue
        Q = fc[u][1]
        dist = np.linalg.norm(P[:, None, :] - Q[None, :, :], axis=2)
        far = max(dist.min(1).max(), dist.min(0).max())
        if u in marks:
            worst_mark = max(worst_mark, far)
        else:
            worst = max(worst, far)
    if missing_el:
        errors.append(f"{missing_el} cubes are not in the full model")
    if worst > DELTA + 0.01:
        errors.append(f"a cube is {worst:.2f} units away from the full model's (limit {DELTA})")
    if worst_mark > MARK_DELTA + 0.01:
        errors.append(f"a marking is {worst_mark:.2f} units away from the full model's (limit {MARK_DELTA})")
    full_anims = {a["name"]: a for a in full.get("animations", [])}
    kept = {b["name"] for b in _bones(d["outliner"])}
    for a in d.get("animations", []):
        fa = full_anims.get(a["name"])
        if fa is None:
            errors.append(f"animation {a['name']!r} is not in the full model")
            continue
        def keys(an):
            return [{k: v for k, v in kf.items() if k != "uuid"} for kf in an["keyframes"]]
        want = {an["name"]: keys(an) for an in fa["animators"].values() if an["name"] in kept}
        have = {an["name"]: keys(an) for an in a["animators"].values()}
        if want != have or (a["length"], a["loop"]) != (fa["length"], fa["loop"]):
            errors.append(f"animation {a['name']!r} differs from the full model's")
    dropped = sorted(set(full_anims) - {a["name"] for a in d.get("animations", [])})
    notes.append(f"lite: {display_count(d)} display bones, cubes within {worst:.2f} units of the full model"
                 + (f"; animations not kept: {', '.join(dropped)}" if dropped else ""))


def check_aircraft(d, errors, notes):
    names = set()

    def walk(items):
        for it in items:
            if isinstance(it, dict):
                names.add(it["name"])
                walk(it.get("children", []))
    walk(d["outliner"])
    missing = [b for b in REQUIRED_BONES if b not in names]
    if missing:
        errors.append(f"missing bones: {', '.join(missing)}")
        return
    allp, pts, mats = world_points(d)
    low = allp[:, 1].min()
    if low < -GROUND_TOL:
        errors.append(f"geometry {low:.2f} units below the ground")
    for w in ("wheel_left", "wheel_right", "wheel_tail"):
        h = pts[w][:, 1].min()
        if abs(h) > 0.05:
            errors.append(f"{w} does not touch the ground (lowest point y={h:.2f})")
    # propeller: radius about the spin axis, lowest point of the disc at any blade angle
    Mp = mats["propeller"]
    o = np.array(next(b for b in _bones(d["outliner"]) if b["name"] == "propeller")["origin"], float)
    hub = (Mp @ np.append(o, 1.0))[:3]
    axis = Mp[:3, :3] @ np.array([0.0, 0.0, 1.0])
    rel = pts["propeller"] - hub
    radial = rel - np.outer(rel @ axis, axis)
    R = np.linalg.norm(radial, axis=1).max()
    # lowest point of a circle of radius R perpendicular to `axis`
    disc_low = hub[1] - R * math.sqrt(max(0.0, 1 - axis[1] ** 2))
    if disc_low < 2.0:
        errors.append(f"propeller disc comes within {disc_low:.2f} units of the ground")
    # every moving part pivots on itself (hinge inside or touching its own geometry)
    check_pivots(d, ("canopy", "propeller", "aileron_left", "aileron_right", "elevator", "rudder", "gear_left",
                     "gear_right", "wheel_left", "wheel_right", "tailwheel", "wheel_tail"), pts, mats, errors)
    # spinner centred on the propeller axis
    off = np.linalg.norm(radial.mean(0))
    if off > 0.2:
        errors.append(f"propeller is off its spin axis by {off:.2f} units")
    notes.append(f"world: span {np.ptp(allp[:, 0]) / 16:.2f} m, length {np.ptp(allp[:, 2]) / 16:.2f} m, "
                 f"height {allp[:, 1].max() / 16:.2f} m; prop ground clearance {disc_low / 16:.2f} m")


PIVOT_MARGIN = {"gun": 8.0}   # tank guns pivot on trunnions inside the turret, behind the mantlet


def check_pivots(d, names, pts, mats, errors, margin=1.5):
    """Every moving bone pivots on (or within `margin` of, PIVOT_MARGIN for some) its own geometry."""
    bones = {b["name"]: b for b in _bones(d["outliner"])}
    for name in names:
        P = pts[name]
        if not len(P):
            errors.append(f"{name} has no geometry")
            continue
        piv = (mats[name] @ np.append(np.array(bones[name]["origin"], float), 1.0))[:3]
        mg = PIVOT_MARGIN.get(name, margin)
        lo, hi = P.min(0) - mg, P.max(0) + mg
        if not np.all((lo <= piv) & (piv <= hi)):
            errors.append(f"{name} pivot {np.round(piv, 1).tolist()} is away from its own geometry")


def check_vehicle(d, kind, errors, notes):
    """kind: 'tanks' or 'artillery'."""
    names = [b["name"] for b in _bones(d["outliner"])]
    required, moving = (TANK_BONES, TANK_MOVING) if kind == "tanks" else (GUN_BONES, GUN_MOVING)
    missing = [b for b in required if b not in names]
    if missing:
        errors.append(f"missing bones: {', '.join(missing)}")
        return
    # trail spades are dug into the ground on purpose
    allp, pts, mats = world_points(d, skip=("spade",))
    low = allp[:, 1].min()
    if low < -GROUND_TOL:
        errors.append(f"geometry {low:.2f} units below the ground")
    if low > 0.3:
        errors.append(f"model floats {low:.2f} units above the ground")
    if kind == "tanks":
        for t in ("track_left", "track_right"):
            h = pts[t][:, 1].min()
            if abs(h) > 0.3:
                errors.append(f"{t} does not reach the ground (lowest point y={h:.2f})")
    check_pivots(d, [n for n in names if n.startswith(tuple(moving))], pts, mats, errors)
    notes.append(f"world: width {np.ptp(allp[:, 0]) / 16:.2f} m, length {np.ptp(allp[:, 2]) / 16:.2f} m, "
                 f"height {allp[:, 1].max() / 16:.2f} m; lowest point y={low:.2f}")


def check_animations(d, errors, notes):
    groups = {b["uuid"]: b["name"] for b in _bones(d["outliner"])}
    seen = set()
    anims = d.get("animations", [])
    for a in anims:
        tag = f"animation {a.get('name')!r}"
        for key in ("uuid", "name", "loop", "length", "animators"):
            if key not in a:
                errors.append(f"{tag}: missing {key}")
                return
        if a["uuid"] in seen:
            errors.append(f"{tag}: duplicate uuid")
        seen.add(a["uuid"])
        if a["loop"] not in ("loop", "once", "hold"):
            errors.append(f"{tag}: bad loop mode {a['loop']!r}")
        if not (isinstance(a["length"], (int, float)) and a["length"] > 0):
            errors.append(f"{tag}: bad length")
        for uid, an in a["animators"].items():
            if uid not in groups:
                errors.append(f"{tag}: animator {an.get('name')!r} points at no bone")
                continue
            if an.get("name") != groups[uid] or an.get("type") != "bone":
                errors.append(f"{tag}: animator {an.get('name')!r} does not match bone {groups[uid]!r}")
            times = {}
            for kf in an.get("keyframes", []):
                if kf.get("channel") not in ("rotation", "position", "scale"):
                    errors.append(f"{tag}: bad channel {kf.get('channel')!r}")
                if kf.get("uuid") in seen:
                    errors.append(f"{tag}: duplicate keyframe uuid")
                seen.add(kf.get("uuid"))
                t = kf.get("time")
                if not (isinstance(t, (int, float)) and -1e-6 <= t <= a["length"] + 1e-6):
                    errors.append(f"{tag}: keyframe time {t} outside 0..{a['length']}")
                if (kf.get("channel"), t) in times:
                    errors.append(f"{tag}: two {kf.get('channel')} keyframes at {t} on {an.get('name')}")
                times[(kf.get("channel"), t)] = 1
                if kf.get("interpolation") not in ("linear", "catmullrom", "bezier", "step"):
                    errors.append(f"{tag}: bad interpolation {kf.get('interpolation')!r}")
                for dp in kf.get("data_points", []):
                    for ax in "xyz":
                        try:
                            v = float(dp[ax])
                        except (KeyError, TypeError, ValueError):
                            errors.append(f"{tag}: non-numeric keyframe value on {an.get('name')}")
                            break
                        if not math.isfinite(v):
                            errors.append(f"{tag}: non-finite keyframe value on {an.get('name')}")
    notes.append(f"{len(anims)} animations: " + ", ".join(a.get("name", "?") for a in anims))


def _bones(items):
    for it in items:
        if isinstance(it, dict):
            yield it
            yield from _bones(it.get("children", []))


def check(path):
    errors, notes = [], []
    kind = os.path.basename(os.path.dirname(path))
    lite = os.path.basename(os.path.dirname(os.path.dirname(os.path.dirname(path)))) == "lite"
    d = json.load(open(path))
    meta = d.get("meta", {})
    if meta.get("model_format") != "free":
        errors.append("model_format is not 'free'")
    if not meta.get("format_version"):
        errors.append("missing format_version")
    res = d["resolution"]
    texs = d["textures"]
    if not 1 <= len(texs) <= 2:
        errors.append("expected one or two textures")
    tsize = []
    for t in texs:
        img = Image.open(io.BytesIO(base64.b64decode(t["source"].split(",", 1)[1])))
        if img.size != (t["width"], t["height"]):
            errors.append(f"texture {t['name']} size mismatch {img.size}")
        tsize.append((t.get("uv_width", img.width), t.get("uv_height", img.height)))
    if tsize[0] != (res["width"], res["height"]):
        errors.append("main texture does not match project resolution")

    uuids = set()
    els = {}
    for e in d["elements"]:
        if e["uuid"] in uuids:
            errors.append(f"duplicate uuid {e['uuid']}")
        uuids.add(e["uuid"])
        els[e["uuid"]] = e
        nums = e["from"] + e["to"] + e["origin"] + e.get("rotation", [])
        if not all(isinstance(v, (int, float)) and math.isfinite(v) for v in nums):
            errors.append(f"non-finite number in {e['name']}")
        if any(a > b for a, b in zip(e["from"], e["to"])):
            errors.append(f"from > to in {e['name']}")
        if set(e["faces"]) != {"north", "east", "south", "west", "up", "down"}:
            errors.append(f"faces incomplete in {e['name']}")
        for fn, f in e["faces"].items():
            if f["texture"] is not None and not (0 <= f["texture"] < len(texs)):
                errors.append(f"bad texture index in {e['name']}.{fn}")
            u1, v1, u2, v2 = f["uv"]
            uvw, uvh = tsize[f["texture"]] if f["texture"] is not None and f["texture"] < len(tsize) else tsize[0]
            if min(u1, u2) < 0 or max(u1, u2) > uvw or min(v1, v2) < 0 or max(v1, v2) > uvh:
                errors.append(f"uv out of range in {e['name']}.{fn}: {f['uv']}")
            cu, cv = int(min(u1, u2) // 32), int(min(v1, v2) // 32)
            if f["texture"] == 0 and (max(u1, u2) > (cu + 1) * 32 + 1e-6 or max(v1, v2) > (cv + 1) * 32 + 1e-6):
                errors.append(f"uv window crosses a material swatch in {e['name']}.{fn}: {f['uv']}")
        rot = e.get("rotation")
        if lite and not legal_rotation(rot):
            errors.append(f"{e['name']}: rotation {rot} is not a Minecraft element rotation")
        if rot:
            nz = [r for r in rot if abs(r) > 1e-6]
            if len(nz) > 1 or any(abs(r / 22.5 - round(r / 22.5)) > 1e-6 for r in nz):
                e["_free_rot"] = True

    seen = {}
    bone_names = set()

    def walk(items, depth):
        for it in items:
            if isinstance(it, str):
                if it not in els:
                    errors.append(f"outliner references unknown element {it}")
                seen[it] = seen.get(it, 0) + 1
            else:
                if it["uuid"] in uuids:
                    errors.append(f"duplicate uuid {it['uuid']}")
                uuids.add(it["uuid"])
                if it["name"] in bone_names:
                    errors.append(f"duplicate bone name {it['name']}")
                bone_names.add(it["name"])
                walk(it.get("children", []), depth + 1)
    walk(d["outliner"], 0)
    for u in els:
        if seen.get(u, 0) != 1:
            errors.append(f"element {els[u]['name']} referenced {seen.get(u, 0)} times")
    free = sum(1 for e in els.values() if e.get("_free_rot"))
    notes.append(f"{len(els)} cubes, {len(bone_names)} bones, {free} cubes with free (non-22.5 / multi-axis) rotation")
    if not errors and lite:
        if kind not in ("tanks", "artillery", "fighters"):
            errors.append(f"unknown model folder {kind!r}")
        else:
            name = os.path.basename(path)[:-len("_lite.bbmodel")] + ".bbmodel"
            check_lite(d, kind, os.path.join(ROOT, "models", kind, name), errors, notes)
        check_animations(d, errors, notes)
    elif not errors:
        if kind == "fighters":
            check_aircraft(d, errors, notes)
        elif kind in ("tanks", "artillery"):
            check_vehicle(d, kind, errors, notes)
        else:
            errors.append(f"unknown model folder {kind!r}")
        check_animations(d, errors, notes)
    if not errors:
        check_markings(d, errors)
    return errors, notes


def main():
    files = (sorted(glob.glob(os.path.join(ROOT, "models", "*", "*.bbmodel")))
             + sorted(glob.glob(os.path.join(ROOT, "lite", "models", "*", "*.bbmodel"))))
    bad = 0
    for f in files:
        errors, notes = check(f)
        print(("FAIL " if errors else "ok   ") + os.path.relpath(f, ROOT))
        for n in notes:
            print("       " + n)
        for e in errors[:20]:
            print("   !! " + e)
        bad += bool(errors)
    print(f"\n{len(files)} files, {bad} with errors")
    return 1 if bad or not files else 0


if __name__ == "__main__":
    sys.exit(main())
