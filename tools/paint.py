"""
Per-face "panel" painting, in the chunky hand-painted style used by Minecraft server vehicle packs.

Every visible cube face (except insignia, muzzles, track links, fans and intakes) gets its own
area of a second texture at 1 px per unit, painted with:
  * the colour scheme: base colour with camouflage blotches; on aircraft, the undersurface colour
    below the demarcation line and optional mottle on the fuselage sides,
  * a 1 px darker outline around the face, and a lighter top edge on side faces,
  * rivet / weld pixels on larger faces; on aircraft also panel lines,
  * camouflage evaluated in 3D (aircraft: level-flight frame), so blotches continue across
    neighbouring faces.
Faces buried inside other geometry (Model.buried_faces) are skipped: they keep a swatch of the
main texture and take no space here.

Two styles, chosen by the palette: 'armour' (tanks and guns) and 'aircraft'.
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
NOT_PAINTED = {"decal_a", "decal_b", "decal_c", "decal_d", "clear", "bore", "lamp", "track", "link_top", "fan",
               "intake"}
FLAT = {"glass", "vision", "rubber", "tread", "cable"}   # no highlight, outline or rivets
LIKE_PAINT = {"bolted", "hatch", "grille"}              # painted in the base colour, then detailed
TEXTURED = {"mud", "wood", "canvas", "tread"}           # keep the swatch's pattern
STYLES = {
    # edge factors: top edge, second row, bottom edge, top/bottom of caps, left/right edges
    "armour": dict(top=1.2, top2=1.05, bottom=0.6, cap=0.72, side=0.68, panel_lines=False,
                   rivet_mats={"paint", "camo", "paint_dk", "paint_lt", "bolted"}, rivet_min=(6, 5),
                   rivet_area=55, rivet=(0.58, 1.18)),
    "aircraft": dict(top=1.16, top2=1.04, bottom=0.66, cap=0.76, side=0.72, panel_lines=True,
                     rivet_mats={"camo", "under", "paint", "paint_dk", "paint_lt", "accent", "yellow"},
                     rivet_min=(8, 6), rivet_area=90, rivet=(0.7, 1.12)),
}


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
        if not self.active:
            return np.full(P.shape[:-1], -1, int)
        d = (((P[..., None, :] - self.c) / self.stretch) ** 2).sum(-1)   # (..., n)
        inside = d < self.r ** 2
        first = inside.argmax(-1)                                        # lowest-numbered blob wins
        return np.where(inside.any(-1), self.k[first], -1)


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


def swatch_tile(tex0, mat, pw, ph, rng):
    """A pw x ph window of the material's swatch, tiled if the face is larger than the swatch."""
    x, y = swatch_origin(mat)
    sw = np.asarray(tex0)[y:y + SW, x:x + SW, :3].astype(np.float32)
    ox, oy = rng.integers(0, SW, 2)
    return sw[(oy + np.arange(ph))[:, None] % SW, (ox + np.arange(pw))[None, :] % SW]


def paint_faces(model, cubes, tex0, palette, seed, skip=frozenset()):
    """Returns (PIL image, {(cube_uuid, face): [u1, v1, u2, v2]}). Faces in `skip` are not painted."""
    rng = np.random.default_rng(seed + 1000)
    st = STYLES[palette["style"]]
    mats = model.cube_matrices(skip_rotation={model.attitude} if model.attitude else ())
    faces = []
    for c in cubes:
        for f, mat in c.faces.items():
            if mat in NOT_PAINTED or (c.uuid, f) in skip:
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
                                               "rubber", "steel", "steel_lt", "rust", "white", "cable", "glass", "black",
                                               "brass", "vision")}
    for m in LIKE_PAINT:
        base[m] = base["paint"]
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
        elif mat in TEXTURED:
            px = swatch_tile(tex0, mat, pw, ph, rng)
        else:
            px = np.ones((ph, pw, 3), np.float32) * base[mat]
        px += rng.normal(0, 2.0, (ph, pw, 1))

        shade_edges = pw >= 3 and ph >= 3 and not (f in ("up", "down") and c.uuid in model.flat_tops)
        if mat not in FLAT and shade_edges:
            if side:
                px[0, :] *= st["top"]       # light catches the top edge
                px[1, 1:-1] *= st["top2"]
                px[-1, :] *= st["bottom"]   # darker lower edge
            else:
                px[0, :] *= st["cap"]
                px[-1, :] *= st["cap"]
            px[:, 0] *= st["side"]
            px[:, -1] *= st["side"]
            if st["panel_lines"] and mat in st["rivet_mats"] and pw >= 8 and ph >= 6:
                # panel lines across the long direction, with a rivet row beside each line
                if pw >= ph:
                    for xx in range(14, pw - 4, 14):
                        px[1:-1, xx] *= 0.8
                        px[2:-2:3, xx + 1] *= 0.88
                else:
                    for yy in range(14, ph - 4, 14):
                        px[yy, 1:-1] *= 0.8
                        px[yy + 1, 2:-2:3] *= 0.88
            if mat in st["rivet_mats"] and pw >= st["rivet_min"][0] and ph >= st["rivet_min"][1]:
                # rivet / weld dots: a dark pixel with a lit one beside it
                for _ in range(max(1, (pw * ph) // st["rivet_area"])):
                    rx, ry = rng.integers(2, pw - 2), rng.integers(2, ph - 2)
                    px[ry, rx] *= st["rivet"][0]
                    px[ry, rx + 1] *= st["rivet"][1]
        if mat == "hatch" and pw >= 5 and ph >= 5:
            px[1, 1:-1] *= 0.78; px[-2, 1:-1] *= 0.78; px[1:-1, 1] *= 0.78; px[1:-1, -2] *= 0.78
            px[2, 2:4] = (52, 50, 46)                           # hinge
            px[ph // 2, pw // 2 - 1:pw // 2 + 1] = (60, 58, 54)  # handle
        if mat == "grille" and ph >= 4:
            for yy in range(2, ph - 1, 2):
                px[yy, 1:-1] = (34, 34, 32)
        if mat == "vision" and ph >= 3:
            px[:] = (54, 54, 52)
            px[ph // 2, 1:-1] = (20, 26, 30)
        if mat == "glass" and palette["style"] == "armour":
            px[:] = (24, 30, 34)
            if pw >= 2:
                px[0, :] = (80, 96, 100)
        elif mat == "glass":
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
