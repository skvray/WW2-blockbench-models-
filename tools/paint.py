"""
Per-face "panel" painting, in the chunky hand-painted style used by Minecraft server vehicle packs.

Cubes marked with Model.paint() get every face its own area of a second texture at
1 px per unit, painted with:
  * the material's colour (taken from the main texture's swatch) with light pixel noise,
  * a 1 px darker outline around the face, and a lighter top edge on side faces,
  * sparse rivet / weld pixels on larger faces,
  * camouflage evaluated in 3D model space, so the blotches continue across neighbouring faces.
"""
import math

import numpy as np
from PIL import Image

from bbgen import SW, euler_to_mat, swatch_origin

FACE_CORNERS = {  # TL, TR, BL, BR as 0/1 = min/max per axis (Blockbench / three.js BoxGeometry)
    "north": [(1, 1, 0), (0, 1, 0), (1, 0, 0), (0, 0, 0)],
    "south": [(0, 1, 1), (1, 1, 1), (0, 0, 1), (1, 0, 1)],
    "east": [(1, 1, 1), (1, 1, 0), (1, 0, 1), (1, 0, 0)],
    "west": [(0, 1, 0), (0, 1, 1), (0, 0, 0), (0, 0, 1)],
    "up": [(0, 1, 0), (1, 1, 0), (0, 1, 1), (1, 1, 1)],
    "down": [(0, 0, 1), (1, 0, 1), (0, 0, 0), (1, 0, 0)],
}
NOT_PAINTED = {"decal_a", "decal_b", "decal_c", "clear", "bore", "track", "link_top", "lamp", "fan"}
FLAT = {"glass", "vision", "rubber", "tread", "cable"}  # no highlight / rivets


def face_dims(c, face):
    sx, sy, sz = (c.to[i] - c.frm[i] for i in range(3))
    return {"north": (sx, sy), "south": (sx, sy), "east": (sz, sy), "west": (sz, sy),
            "up": (sx, sz), "down": (sx, sz)}[face]


def face_corners_world(c, face, group_mats):
    lo, hi = np.array(c.frm, float), np.array(c.to, float)
    pts = [np.array([hi[i] if k[i] else lo[i] for i in range(3)]) for k in FACE_CORNERS[face]]
    if c.rotation:
        R = euler_to_mat(c.rotation)
        o = np.array(c.origin, float)
        pts = [o + R @ (p - o) for p in pts]
    return pts


class Camo:
    """Blobs in 3D model space; a texel takes the colour of the first blob containing it."""

    def __init__(self, colours, bounds, seed, n=40, rmin=2.5, rmax=5.5):
        self.colours = colours
        rng = np.random.default_rng(seed)
        lo, hi = np.array(bounds[0], float), np.array(bounds[1], float)
        self.c = lo + rng.random((n, 3)) * (hi - lo)
        self.r = rng.uniform(rmin, rmax, n)
        self.k = rng.integers(0, max(1, len(colours)), n)
        self.stretch = rng.uniform(0.6, 1.6, (n, 3))

    def at(self, P):
        """P: (..., 3) -> index array (-1 = base colour)"""
        out = np.full(P.shape[:-1], -1, int)
        if not self.colours:
            return out
        for i in range(len(self.c) - 1, -1, -1):
            d = (((P - self.c[i]) / self.stretch[i]) ** 2).sum(-1)
            out[d < self.r[i] ** 2] = self.k[i]
        return out


def swatch_mean(tex0, mat):
    x, y = swatch_origin(mat)
    return np.asarray(tex0)[y:y + SW, x:x + SW, :3].reshape(-1, 3).mean(0)


def _pack(rects, width):
    """Shelf packing with 1 px gutters. rects: list of (key, w, h). Returns {key: (x, y)}, height."""
    order = sorted(rects, key=lambda r: (-r[2], -r[1]))
    pos, x, y, shelf = {}, 1, 1, 0
    for key, w, h in order:
        if x + w + 1 > width:
            x, y, shelf = 1, y + shelf + 1, 0
        pos[key] = (x, y)
        x += w + 1
        shelf = max(shelf, h)
    return pos, y + shelf + 1


def paint_faces(model, cubes, tex0, palette, seed):
    """Returns (PIL image, {(cube_uuid, face): [u1, v1, u2, v2]})."""
    rng = np.random.default_rng(seed + 1000)
    faces = []
    for c in cubes:
        for f, mat in c.faces.items():
            if mat in NOT_PAINTED:
                continue
            w, h = face_dims(c, f)
            pw, ph = max(1, int(round(w))), max(1, int(round(h)))
            faces.append(((c.uuid, f), pw, ph, c, f, mat))
    if not faces:
        return None, {}
    size = 128
    while True:
        pos, used = _pack([(k, w, h) for k, w, h, *_ in faces], size)
        if used <= size:
            break
        size *= 2
    img = np.zeros((size, size, 4), np.float32)

    # camouflage field over the painted cubes' bounding box
    allp = np.array([p for c in cubes for p in (c.frm, c.to)], float)
    camo_cols = palette.get("camo", [])
    camo = Camo([np.array(cc, float) for cc in camo_cols], (allp.min(0), allp.max(0)), seed, n=46)

    uvmap = {}
    for key, pw, ph, c, f, mat in faces:
        x0, y0 = pos[key]
        base = swatch_mean(tex0, "paint" if mat in ("camo", "bolted", "hatch", "grille") else mat)
        TL, TR, BL, BR = face_corners_world(c, f, None)
        ii, jj = np.meshgrid((np.arange(pw) + 0.5) / pw, (np.arange(ph) + 0.5) / ph)
        P = TL + ii[..., None] * (TR - TL) + jj[..., None] * (BL - TL)
        px = np.ones((ph, pw, 3), np.float32) * base
        if mat == "camo":
            idx = camo.at(P)
            for k, col in enumerate(camo.colours):
                px[idx == k] = col
        px += rng.normal(0, 2.2, (ph, pw, 1))
        shade_edges = pw >= 3 and ph >= 3 and not (f in ("up", "down") and c.uuid in model.flat_tops)
        if mat not in FLAT and shade_edges:
            # lighter top edge on side faces, darker outline everywhere
            if f in ("north", "south", "east", "west"):
                px[0, :] *= 1.2           # light catches the top edge
                px[1, 1:-1] *= 1.05
                px[-1, :] *= 0.6          # dark lower edge
            else:
                px[0, :] *= 0.72
                px[-1, :] *= 0.72
            px[:, 0] *= 0.68
            px[:, -1] *= 0.68
            # rivets / weld dots on larger plates
            if pw >= 6 and ph >= 5 and mat in ("paint", "camo", "paint_dk", "paint_lt", "bolted"):
                n = max(1, (pw * ph) // 55)
                for _ in range(n):
                    rx, ry = rng.integers(2, pw - 2), rng.integers(2, ph - 2)
                    px[ry, rx] *= 0.58
                    if rx + 1 < pw - 1:
                        px[ry, rx + 1] *= 1.18
        if mat == "hatch" and pw >= 5 and ph >= 5:
            px[1, 1:-1] *= 0.78; px[-2, 1:-1] *= 0.78; px[1:-1, 1] *= 0.78; px[1:-1, -2] *= 0.78
            px[2, 2:4] = (52, 50, 46)
            px[ph // 2, pw // 2 - 1:pw // 2 + 1] = (60, 58, 54)
        if mat == "grille" and ph >= 4:
            for yy in range(2, ph - 1, 2):
                px[yy, 1:-1] = (34, 34, 32)
        if mat == "glass" and pw >= 2:
            px[:] = (24, 30, 34)
            px[0, :] = (80, 96, 100)
        if mat == "vision" and ph >= 3:
            px[:] = (54, 54, 52)
            px[ph // 2, 1:-1] = (20, 26, 30)
        block = np.concatenate([np.clip(px, 0, 255), np.full((ph, pw, 1), 255, np.float32)], 2)
        img[y0:y0 + ph, x0:x0 + pw] = block
        # 1 px bleed into the gutter so texture filtering never samples empty pixels
        img[y0 - 1, x0:x0 + pw] = block[0]
        img[y0 + ph, x0:x0 + pw] = block[-1]
        img[y0 - 1:y0 + ph + 1, x0 - 1] = img[y0 - 1:y0 + ph + 1, x0]
        img[y0 - 1:y0 + ph + 1, x0 + pw] = img[y0 - 1:y0 + ph + 1, x0 + pw - 1]
        uvmap[key] = [x0, y0, x0 + pw, y0 + ph]
    return Image.fromarray(img.astype(np.uint8), "RGBA"), uvmap
