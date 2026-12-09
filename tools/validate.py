"""Structural checks for every .bbmodel in models/ (run from anywhere).

Checks what Blockbench's bbmodel codec relies on: meta/format fields, every element referenced
exactly once by the outliner, unique UUIDs, unique bone (group) names, valid texture indices,
UVs inside the texture, from <= to, finite numbers, embedded PNG decodes at the declared size.
Also reports cube rotations that are not single-axis multiples of 22.5 deg (fine in Blockbench's
Generic Model format, but some Minecraft Java exporters only accept those).
"""
import base64
import glob
import io
import json
import math
import os
import sys

from PIL import Image

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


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
    xs = [v for e in els.values() for v in (e["from"][0], e["to"][0])]
    ys = [v for e in els.values() for v in (e["from"][1], e["to"][1])]
    zs = [v for e in els.values() for v in (e["from"][2], e["to"][2])]
    notes.append(f"bounds x {min(xs):.1f}..{max(xs):.1f}  y {min(ys):.1f}..{max(ys):.1f}  z {min(zs):.1f}..{max(zs):.1f}"
                 f"  (~{(max(xs)-min(xs))/16:.2f} x {(max(ys)-min(ys))/16:.2f} x {(max(zs)-min(zs))/16:.2f} m)")
    return errors, notes


def main():
    files = sorted(glob.glob(os.path.join(ROOT, "models", "**", "*.bbmodel"), recursive=True))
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
