"""
Per-face "panel" painting, in the chunky hand-painted style used by Minecraft server vehicle packs.

Every cube face (except insignia, muzzles and grilles) gets its own area of a second texture at
1 px per unit, painted with:
  * the colour scheme: upper colour with camouflage blotches, undersurface colour below the
    demarcation line, optional mottle on the fuselage sides,
  * a 1 px darker outline around the face, and a lighter top edge on side faces,
  * panel lines and rivet pixels on larger faces,
  * camouflage evaluated in 3D (level-flight frame), so blotches continue across neighbouring faces.
"""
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
NOT_PAINTED = {"decal_a", "decal_b", "decal_c", "decal_d", "clear", "bore", "lamp", "grille"}
FLAT = {"glass", "rubber", "cable"}        # no highlight, outline or rivets
SKIN = {"camo", "under", "paint", "paint_dk", "paint_lt", "accent", "yellow"}  # panel lines + rivets


def face_dims(c, face):
    sx, sy, sz = (c.to[i] - c.frm[i] for i in range(3))
    return {"north": (sx, sy), "south": (sx, sy), "east": (sz, sy), "west": (sz, sy),
            "up": (sx, sz), "down": (sx, sz)}[face]


def face_corners(c, face, M):
    """The face's TL, TR, BL, BR corners in the level-flight frame (M = bone transform)."""
    lo, hi = np.array(c.frm, float), np.array(c.to, float)
    pts = [np.array([hi[i] if k[i] else lo[i] for i in range(3)]) for k in FACE_CORNERS[face]]
    if c.rotation:
        R = euler_to_mat(c.rotation)
        o = np.array(c.origin, float)
        pts = [o + R @ (p - o) for p in pts]
    return [M[:3, :3] @ p + M[:3, 3] for p in pts]


class Camo:
    """Blobs in 3D space; a texel takes the colour of the first blob containing it."""

    def __init__(self, n_colours, bounds, seed, n, rmin, rmax):
        rng = np.random.default_rng(seed)
        lo, hi = np.array(bounds[0], float), np.array(bounds[1], float)
        self.c = lo + rng.random((n, 3)) * (hi - lo)
        self.r = rng.uniform(rmin, rmax, n)
        self.k = rng.integers(0, max(1, n_colours), n)
        self.stretch = rng.uniform(0.6, 1.7, (n, 3))
        self.active = n_colours > 0

    def at(self, P):
        """P: (..., 3) -> colour index array (-1 = none)"""
        out = np.full(P.shape[:-1], -1, int)
        if not self.active:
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
        if w + 2 > width:
            return None, 10 ** 9
        if x + w + 1 > width:
            x, y, shelf = 1, y + shelf + 1, 0
        pos[key] = (x, y)
        x += w + 1
        shelf = max(shelf, h)
    return pos, y + shelf + 1


def paint_faces(model, cubes, tex0, palette, seed):
    """Returns (PIL image, {(cube_uuid, face): [u1, v1, u2, v2]})."""
    rng = np.random.default_rng(seed + 1000)
    mats = model.cube_matrices(skip_rotation={model.attitude} if model.attitude else ())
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
    allp = np.array([p for c in cubes for f in ("up", "down") for p in face_corners(c, f, mats[c.uuid])])
    bounds = (allp.min(0), allp.max(0))
    ncol = len(palette["camo"])
    camo = Camo(ncol, bounds, seed, palette["camo_n"], *palette["camo_r"])
    mottle = Camo(ncol + 1, bounds, seed + 7, 420, 1.4, 3.2) if palette["mottle"] else None
    upper_cols = [np.array(cc, float) for cc in palette["camo"]]
    base = {m: swatch_mean(tex0, m) for m in ("paint", "under", "paint_dk", "paint_lt", "accent", "yellow",
                                               "rubber", "steel", "steel_lt", "rust", "white", "cable", "glass", "black")}
    split = model.split_y

    uvmap = {}
    for key, pw, ph, c, f, mat in faces:
        x0, y0 = pos[key]
        TL, TR, BL, BR = face_corners(c, f, mats[c.uuid])
        ii, jj = np.meshgrid((np.arange(pw) + 0.5) / pw, (np.arange(ph) + 0.5) / ph)
        P = TL + ii[..., None] * (TR - TL) + jj[..., None] * (BL - TL)
        n = np.cross(BL - TL, TR - TL)
        ny = n[1] / (np.linalg.norm(n) + 1e-12)
        side = abs(ny) <= 0.5
        if mat == "camo":
            # which texels are on the undersurface?
            if ny < -0.5:
                low = np.ones((ph, pw), bool)
            elif ny > 0.5:
                low = np.zeros((ph, pw), bool)
            elif c.uuid in model.surface_cubes:
                low = jj >= 0.5                      # lower half of a wing / tail edge
            else:
                low = P[..., 1] < split if split is not None else np.zeros((ph, pw), bool)
            px = np.where(low[..., None], base["under"], base["paint"]).astype(np.float32)
            idx = camo.at(P)
            for k, col in enumerate(upper_cols):
                px[(idx == k) & ~low] = col
            if mottle is not None and side and c.uuid not in model.surface_cubes:
                mi = mottle.at(P)
                cols = upper_cols + [base["paint"]]
                for k, col in enumerate(cols):
                    px[(mi == k) & low & (P[..., 1] > split - 14)] = col
        else:
            px = np.ones((ph, pw, 3), np.float32) * base[mat]
        px += rng.normal(0, 2.0, (ph, pw, 1))

        shade_edges = pw >= 3 and ph >= 3 and not (f in ("up", "down") and c.uuid in model.flat_tops)
        if mat not in FLAT and shade_edges:
            if side:
                px[0, :] *= 1.16          # light catches the top edge
                px[1, 1:-1] *= 1.04
                px[-1, :] *= 0.66         # darker lower edge
            else:
                px[0, :] *= 0.76
                px[-1, :] *= 0.76
            px[:, 0] *= 0.72
            px[:, -1] *= 0.72
            if mat in SKIN and pw >= 8 and ph >= 6:
                # panel lines across the long direction, with a rivet row beside each line
                if pw >= ph:
                    for xx in range(14, pw - 4, 14):
                        px[1:-1, xx] *= 0.8
                        px[2:-2:3, xx + 1] *= 0.88
                else:
                    for yy in range(14, ph - 4, 14):
                        px[yy, 1:-1] *= 0.8
                        px[yy + 1, 2:-2:3] *= 0.88
                for _ in range(max(1, (pw * ph) // 90)):
                    rx, ry = rng.integers(2, pw - 2), rng.integers(2, ph - 2)
                    px[ry, rx] *= 0.7
                    px[ry, rx + 1] *= 1.12
        if mat == "glass":
            px[:] = (34, 46, 56)
            if pw >= 2 and ph >= 2:
                px[0, :] = (96, 116, 128)                       # reflection along the top
                for k in range(min(pw, ph)):
                    if 1 + k < ph and k + 2 < pw:
                        px[1 + k, k + 1:k + 3] = (70, 88, 100)  # diagonal glint
        block = np.concatenate([np.clip(px, 0, 255), np.full((ph, pw, 1), 255, np.float32)], 2)
        img[y0:y0 + ph, x0:x0 + pw] = block
        # 1 px bleed into the gutter so texture filtering never samples empty pixels
        img[y0 - 1, x0:x0 + pw] = block[0]
        img[y0 + ph, x0:x0 + pw] = block[-1]
        img[y0 - 1:y0 + ph + 1, x0 - 1] = img[y0 - 1:y0 + ph + 1, x0]
        img[y0 - 1:y0 + ph + 1, x0 + pw] = img[y0 - 1:y0 + ph + 1, x0 + pw - 1]
        uvmap[key] = [x0, y0, x0 + pw, y0 + ph]
    return Image.fromarray(img.astype(np.uint8), "RGBA"), uvmap
