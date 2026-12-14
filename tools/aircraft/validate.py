"""Structural and aircraft checks for every .bbmodel in models/fighters/ (run from anywhere).

Checks what Blockbench's bbmodel codec relies on: meta/format fields, every element referenced
exactly once by the outliner, unique UUIDs, unique bone (group) names, valid texture indices,
UVs inside the texture, from <= to, finite numbers, embedded PNG decodes at the declared size.
Also reports cube rotations that are not single-axis multiples of 22.5 deg (fine in Blockbench's
Generic Model format, but some Minecraft Java exporters only accept those).

Aircraft checks, done in world space with every bone rotation applied:
  * all the animation bones exist (plane, propeller, canopy, ailerons, elevator, rudder, gear, wheels...),
  * both main wheels and the tail wheel touch the ground (y = 0) and nothing is below it,
  * the propeller disc clears the ground at every blade angle.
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

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))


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


def world_points(d):
    """{bone name: (N, 3) world-space corner points of every cube inside it (recursively)},
    plus {bone name: 4x4 world transform of the bone}."""
    els = {e["uuid"]: e for e in d["elements"]}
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
    if low < -0.02:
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
    bones = {b["name"]: b for b in _bones(d["outliner"])}
    for name in ("canopy", "propeller", "aileron_left", "aileron_right", "elevator", "rudder", "gear_left",
                 "gear_right", "wheel_left", "wheel_right", "tailwheel", "wheel_tail"):
        P = pts[name]
        piv = (mats[name] @ np.append(np.array(bones[name]["origin"], float), 1.0))[:3]
        lo, hi = P.min(0) - 1.5, P.max(0) + 1.5
        if not np.all((lo <= piv) & (piv <= hi)):
            errors.append(f"{name} pivot {np.round(piv, 1).tolist()} is away from its own geometry")
    # spinner centred on the propeller axis
    off = np.linalg.norm(radial.mean(0))
    if off > 0.2:
        errors.append(f"propeller is off its spin axis by {off:.2f} units")
    notes.append(f"world: span {np.ptp(allp[:, 0]) / 16:.2f} m, length {np.ptp(allp[:, 2]) / 16:.2f} m, "
                 f"height {allp[:, 1].max() / 16:.2f} m; prop ground clearance {disc_low / 16:.2f} m")


def _bones(items):
    for it in items:
        if isinstance(it, dict):
            yield it
            yield from _bones(it.get("children", []))


def check(path):
    errors, notes = [], []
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
    if not errors:
        check_aircraft(d, errors, notes)
    return errors, notes


def main():
    files = sorted(glob.glob(os.path.join(ROOT, "models", "fighters", "*.bbmodel")))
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
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
