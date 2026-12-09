"""
bbgen - a small library for generating Blockbench (.bbmodel) vehicle models.

Conventions used by every model in this repository
---------------------------------------------------
* Format: Blockbench "Generic Model" (model_format "free"), project format 4.10.
* Scale: 16 Blockbench units = 1 metre (one Minecraft block), i.e. true 1:1 scale.
* Orientation: the vehicle / gun faces NORTH (-Z). +X is the vehicle's right-hand side.
  Y = 0 is the ground plane, the model is centred on X = 0.
* Rotations follow Blockbench / three.js: Euler order ZYX, degrees, positive X-rotation
  raises a part that points north (so gun elevation = positive X rotation of the gun bone).
* One 256x256 texture per model, laid out as an 8x8 grid of 32x32 "material" swatches.
  Ordinary faces sample a 1px-per-unit window of their swatch (vanilla Minecraft texel
  density); "full" materials (track links, grilles, hatches, decals...) map the whole swatch.
"""
import base64
import hashlib
import io
import json
import math
import uuid

import numpy as np
from PIL import Image

UNITS_PER_METRE = 16
SW = 32            # swatch size in pixels
GRID = 8           # swatches per row/column
TEX = SW * GRID    # texture size (256)
NS = uuid.UUID("6b1e0c1e-7d0c-4a55-9a3e-0000b10c0001")

# ----------------------------------------------------------------------------------------
# Rotation helpers (three.js Euler 'ZYX': R = Rz * Ry * Rx)
# ----------------------------------------------------------------------------------------

def rx(a):
    a = math.radians(a); c, s = math.cos(a), math.sin(a)
    return np.array([[1, 0, 0], [0, c, -s], [0, s, c]])

def ry(a):
    a = math.radians(a); c, s = math.cos(a), math.sin(a)
    return np.array([[c, 0, s], [0, 1, 0], [-s, 0, c]])

def rz(a):
    a = math.radians(a); c, s = math.cos(a), math.sin(a)
    return np.array([[c, -s, 0], [s, c, 0], [0, 0, 1]])

def euler_to_mat(e):
    return rz(e[2]) @ ry(e[1]) @ rx(e[0])

def mat_to_euler(m):
    """Inverse of euler_to_mat, same formula as three.js Euler.setFromRotationMatrix('ZYX')."""
    m31 = max(-1.0, min(1.0, m[2, 0]))
    y = math.asin(-m31)
    if abs(m31) < 0.9999999:
        x = math.atan2(m[2, 1], m[2, 2])
        z = math.atan2(m[1, 0], m[0, 0])
    else:
        x = 0.0
        z = math.atan2(-m[0, 1], m[1, 1])
    return [math.degrees(x), math.degrees(y), math.degrees(z)]


def r6(v):
    """Round to keep files tidy; 1/10000 of a pixel is far below anything visible."""
    v = round(float(v), 4)
    return 0.0 if v == 0 else v


# ----------------------------------------------------------------------------------------
# Materials / texture
# ----------------------------------------------------------------------------------------

MATERIALS = [
    # name        mode
    ("paint", "tile"), ("paint_dk", "tile"), ("paint_lt", "tile"), ("camo", "tile"),
    ("mud", "tile"), ("track", "full"), ("rubber", "tile"), ("steel", "tile"),
    ("steel_lt", "tile"), ("wood", "tile"), ("glass", "tile"), ("grille", "full"),
    ("hatch", "full"), ("canvas", "tile"), ("decal_a", "full"), ("decal_b", "full"),
    ("bore", "full"), ("lamp", "full"), ("rust", "tile"), ("white", "tile"),
    ("tread", "tile"), ("bolted", "tile"), ("cable", "tile"), ("brass", "tile"),
    ("decal_c", "full"), ("vision", "full"), ("fan", "full"), ("link_top", "full"),
]
MAT_INDEX = {name: i for i, (name, _) in enumerate(MATERIALS)}
MAT_MODE = dict(MATERIALS)
CLEAR = "clear"  # pseudo material: a fully transparent texel (used for decal plate edges)


def swatch_origin(mat):
    i = MAT_INDEX[mat]
    return (i % GRID) * SW, (i // GRID) * SW


def _lowfreq(rng, cells, amp):
    small = rng.normal(0.0, amp, (cells, cells)).astype(np.float32)
    img = Image.fromarray(small, mode="F").resize((SW, SW), Image.BILINEAR)
    return np.asarray(img)[:, :, None]


def _grain(rng, base, amp=5.0, low=6.0, chips=0, chip_col=(70, 66, 60)):
    px = np.ones((SW, SW, 3), np.float32) * np.array(base, np.float32)
    px += rng.normal(0, amp, (SW, SW, 1))
    px += _lowfreq(rng, 4, low)
    for _ in range(chips):
        x, y = rng.integers(0, SW, 2)
        px[y, x] = np.array(chip_col) + rng.normal(0, 6, 3)
        if rng.random() < 0.5 and x + 1 < SW:
            px[y, x + 1] = px[y, x] * 1.08
    return px


def _blob(px, rng, col, n, rmin, rmax):
    yy, xx = np.mgrid[0:SW, 0:SW]
    for _ in range(n):
        cx, cy = rng.uniform(0, SW, 2)
        r = rng.uniform(rmin, rmax)
        ax = rng.uniform(0.6, 1.6)
        # wrap-around so blobs crossing the swatch edge continue on the other side
        for ox in (-SW, 0, SW):
            for oy in (-SW, 0, SW):
                d = ((xx - cx - ox) / (r * ax)) ** 2 + ((yy - cy - oy) / r) ** 2
                d += rng.normal(0, 0.12, d.shape)
                m = d < 1.0
                px[m] = np.array(col) + rng.normal(0, 4, (m.sum(), 3))


def _star_mask(cx, cy, R, rot=-90.0):
    pts = []
    for k in range(10):
        r = R if k % 2 == 0 else R * 0.382
        a = math.radians(rot + k * 36)
        pts.append((cx + r * math.cos(a), cy + r * math.sin(a)))
    yy, xx = np.mgrid[0:SW, 0:SW] + 0.5
    inside = np.zeros((SW, SW), bool)
    # even-odd polygon test
    n = len(pts)
    for i in range(n):
        x1, y1 = pts[i]; x2, y2 = pts[(i + 1) % n]
        cond = ((y1 > yy) != (y2 > yy))
        xint = (x2 - x1) * (yy - y1) / (y2 - y1 + 1e-9) + x1
        inside ^= cond & (xx < xint)
    return inside


_FONT = {
    "0": ["111", "101", "101", "101", "111"], "1": ["010", "110", "010", "010", "111"],
    "2": ["111", "001", "111", "100", "111"], "3": ["111", "001", "111", "001", "111"],
    "4": ["101", "101", "111", "001", "001"], "5": ["111", "100", "111", "001", "111"],
    "6": ["111", "100", "111", "101", "111"], "7": ["111", "001", "001", "001", "001"],
    "8": ["111", "101", "111", "101", "111"], "9": ["111", "101", "111", "001", "111"],
}


def _number_mask(text, scale=3):
    m = np.zeros((SW, SW), bool)
    w = len(text) * 3 * scale + (len(text) - 1) * scale // 2 + (len(text) - 1)
    x0 = (SW - w) // 2
    y0 = (SW - 5 * scale) // 2
    for ch in text:
        g = _FONT[ch]
        for gy in range(5):
            for gx in range(3):
                if g[gy][gx] == "1":
                    m[y0 + gy * scale:y0 + (gy + 1) * scale, x0 + gx * scale:x0 + (gx + 1) * scale] = True
        x0 += 3 * scale + scale // 2 + 1
    return m


def _dilate(m, r=1):
    out = m.copy()
    for dy in range(-r, r + 1):
        for dx in range(-r, r + 1):
            out |= np.roll(np.roll(m, dy, 0), dx, 1)
    return out


def _rgba(px, alpha=None):
    a = np.full((SW, SW, 1), 255, np.float32) if alpha is None else alpha[:, :, None].astype(np.float32) * 255
    return np.concatenate([np.clip(px, 0, 255), a], axis=2)


def _decal(kind, number):
    px = np.zeros((SW, SW, 3), np.float32)
    alpha = np.zeros((SW, SW), bool)
    yy, xx = np.mgrid[0:SW, 0:SW] + 0.5
    if kind == "us_star_circle":
        d = np.hypot(xx - 16, yy - 16)
        ring = (d <= 15.2) & (d >= 13.3)
        star = _star_mask(16, 16.6, 12.6)
        alpha = ring | star
        px[:] = (226, 224, 214)
    elif kind == "us_star":
        alpha = _star_mask(16, 17, 15)
        px[:] = (226, 224, 214)
    elif kind == "balkenkreuz":
        white = ((abs(xx - 16) <= 5.5) & (abs(yy - 16) <= 15)) | ((abs(yy - 16) <= 5.5) & (abs(xx - 16) <= 15))
        black = ((abs(xx - 16) <= 3.5) & (abs(yy - 16) <= 13)) | ((abs(yy - 16) <= 3.5) & (abs(xx - 16) <= 13))
        alpha = white
        px[white] = (222, 220, 212)
        px[black] = (24, 24, 26)
    elif kind == "red_star":
        star = _star_mask(16, 17, 15)
        inner = _star_mask(16, 17, 12.2)
        alpha = star
        px[star] = (230, 228, 220)
        px[inner] = (176, 30, 26)
    elif kind.startswith("number"):
        _, style = kind.split(":")
        m = _number_mask(number)
        outline = _dilate(m, 1)
        alpha = outline
        if style == "red_white":
            px[outline] = (232, 230, 222); px[m] = (168, 28, 22)
        elif style == "black_white":
            px[outline] = (232, 230, 222); px[m] = (26, 26, 28)
        else:  # plain white (Soviet style)
            alpha = m
            px[m] = (232, 230, 222)
    elif kind == "white_band":
        alpha[:] = True; px[:] = (225, 223, 215)
    px += np.random.default_rng(7).normal(0, 3, (SW, SW, 1))
    return _rgba(px, alpha)


PALETTES = {
    # base, dark, light, camo blob colours, mud, decal kinds, number style, track style
    "us_od": dict(base=(86, 84, 52), dark=(62, 61, 38), light=(116, 113, 76), camo=[],
                  mud=(104, 88, 64), track="rubber"),
    "de_dunkelgelb": dict(base=(186, 160, 106), dark=(148, 126, 82), light=(208, 186, 134),
                          camo=[(76, 86, 50), (108, 62, 40)], mud=(112, 94, 68), track="steel"),
    "de_dunkelgelb_plain": dict(base=(184, 160, 108), dark=(146, 126, 84), light=(206, 186, 136),
                                camo=[], mud=(112, 94, 68), track="steel"),
    "su_4bo": dict(base=(74, 86, 50), dark=(54, 63, 36), light=(98, 110, 68), camo=[],
                   mud=(100, 86, 62), track="steel"),
}


def make_texture(palette, seed, decals):
    """decals: dict with keys decal_a / decal_b / decal_c -> (kind, number_text)"""
    pal = PALETTES[palette]
    rng = np.random.default_rng(seed)
    tex = np.zeros((TEX, TEX, 4), np.float32)

    def put(mat, rgba):
        x, y = swatch_origin(mat)
        tex[y:y + SW, x:x + SW] = rgba

    base, dark, light = pal["base"], pal["dark"], pal["light"]
    paint = _grain(rng, base, 2.6, 3.2, chips=10)
    put("paint", _rgba(paint))
    put("paint_dk", _rgba(_grain(rng, dark, 2.4, 2.6, chips=6)))
    put("paint_lt", _rgba(_grain(rng, light, 2.4, 2.8, chips=8)))
    camo = _grain(rng, base, 2.6, 3.2, chips=8)
    if pal["camo"]:
        _blob(camo, rng, pal["camo"][0], 3, 3.0, 5.5)
        _blob(camo, rng, pal["camo"][1], 2, 2.5, 4.5)
    put("camo", _rgba(camo))
    mud = _grain(rng, pal["mud"], 8, 10)
    _blob(mud, rng, np.array(pal["mud"]) * 0.78, 6, 1.0, 2.6)
    _blob(mud, rng, np.array(base) * 0.9, 4, 1.0, 2.0)
    put("mud", _rgba(mud))

    # --- track link (full swatch == one link; v runs along the direction of travel) ---
    if pal["track"] == "rubber":   # US rubber block track with steel end connectors
        t = _grain(rng, (40, 40, 42), 3, 3)
        t[:, 0:5] = _grain(rng, (78, 72, 64), 5, 4)[:, 0:5]
        t[:, 27:32] = _grain(rng, (78, 72, 64), 5, 4)[:, 27:32]
        t[:, 14:18] = _grain(rng, (82, 76, 66), 5, 4)[:, 14:18]          # guide horn
        t[0:2, :] *= 0.55; t[30:32, :] *= 0.55                          # gap between links
        t[3:5, 5:27] *= 0.8; t[27:29, 5:27] *= 0.8
        t[:, 5:7] *= 1.1
    else:                          # cast steel link with grousers and centre guide horn
        t = _grain(rng, (74, 66, 58), 6, 6, chips=20, chip_col=(120, 70, 40))
        t[0:3, :] *= 0.5; t[29:32, :] *= 0.5                            # hinge gaps
        t[11:15, :] *= 1.18; t[17:21, :] *= 1.18                       # grousers (lit)
        t[15:17, :] *= 0.6; t[21:23, :] *= 0.7                          # grouser shadows
        t[:, 13:19] = t[:, 13:19] * 1.12                                # guide horn
        for py in (3, 27):
            t[py:py + 2, 3:6] = (52, 48, 44); t[py:py + 2, 26:29] = (52, 48, 44)  # pins
    put("track", _rgba(t))
    lt = t.copy(); lt *= 0.9
    put("link_top", _rgba(lt))

    put("rubber", _rgba(_grain(rng, (38, 38, 40), 3, 3)))
    tread = _grain(rng, (40, 40, 42), 3, 2)
    for yy in range(0, SW, 4):
        tread[yy:yy + 2] *= 0.65
    put("tread", _rgba(tread))
    put("steel", _rgba(_grain(rng, (66, 66, 66), 4, 5, chips=8, chip_col=(112, 110, 106))))
    put("steel_lt", _rgba(_grain(rng, (128, 126, 120), 5, 6, chips=8, chip_col=(90, 70, 52))))
    wood = _grain(rng, (124, 92, 58), 4, 4)
    for yy in range(SW):
        wood[yy] *= 0.92 + 0.08 * math.sin(yy * 1.7 + rng.random())
    for _ in range(6):
        y = rng.integers(0, SW); wood[y, :] *= 0.82
    put("wood", _rgba(wood))
    glass = _grain(rng, (22, 30, 34), 2, 3)
    for i in range(SW):
        glass[i, max(0, i - 3):min(SW, i + 1)] = (70, 86, 92)
    put("glass", _rgba(glass))

    g = _grain(rng, base, 4, 5, chips=6)
    g[0:2, :] *= 0.75; g[30:32, :] *= 0.75; g[:, 0:2] *= 0.75; g[:, 30:32] *= 0.75
    for yy in range(4, 29, 4):
        g[yy:yy + 2, 3:29] = (30, 30, 30)
        g[yy + 2, 3:29] *= 1.15
    put("grille", _rgba(g))

    h = _grain(rng, base, 4, 5, chips=8)
    h[1:3, 1:31] *= 0.7; h[29:31, 1:31] *= 0.7; h[1:31, 1:3] *= 0.7; h[1:31, 29:31] *= 0.7
    h[4:8, 6:11] = (54, 52, 48); h[4:8, 21:26] = (54, 52, 48)        # hinges
    h[22:24, 13:19] = (60, 58, 54)                                     # handle
    put("hatch", _rgba(h))

    put("canvas", _rgba(_grain(rng, (112, 104, 74) if palette == "us_od" else (126, 116, 84), 6, 6)))

    bore = _grain(rng, (64, 64, 64), 4, 3)
    yy, xx = np.mgrid[0:SW, 0:SW] + 0.5
    d = np.hypot(xx - 16, yy - 16)
    bore[d < 13.5] = (34, 34, 34)
    bore[d < 10] = (10, 10, 10)
    put("bore", _rgba(bore))

    lamp = _grain(rng, (58, 58, 56), 3, 3)
    lamp[d < 12] = (214, 210, 170)
    lamp[d < 6] = (240, 236, 200)
    put("lamp", _rgba(lamp))

    put("rust", _rgba(_grain(rng, (104, 58, 34), 9, 10, chips=30, chip_col=(60, 38, 26))))
    put("white", _rgba(_grain(rng, (222, 220, 212), 3, 3)))
    bolted = _grain(rng, base, 2.6, 3.2, chips=8)
    for by in range(3, SW, 8):
        for bx in range(3, SW, 8):
            bolted[by, bx] = np.array(base) * 1.25
            bolted[by + 1, bx] = np.array(base) * 0.7
    put("bolted", _rgba(bolted))
    cable = _grain(rng, (70, 66, 58), 6, 3)
    for i in range(SW):
        cable[i, (i * 2) % SW] *= 0.6
    put("cable", _rgba(cable))
    put("brass", _rgba(_grain(rng, (168, 132, 64), 6, 6)))

    vision = _grain(rng, (52, 52, 50), 3, 3)
    vision[10:22, 2:30] = (20, 26, 30)
    vision[12:14, 4:28] = (78, 92, 96)
    put("vision", _rgba(vision))

    fan = _grain(rng, base, 4, 5, chips=6)
    ring = (d > 13) & (d < 15.5)
    fan[ring] *= 0.65
    for k in range(-14, 15, 3):
        fan[(abs(yy - 16 - k) < 0.8) & (d < 13)] = (34, 34, 34)
    put("fan", _rgba(fan))

    for key in ("decal_a", "decal_b", "decal_c"):
        kind, number = decals.get(key, ("white_band", ""))
        put(key, _decal(kind, number))
    # the CLEAR pseudo-material samples the top-left texel of decal_a: keep it transparent
    # whatever decal is drawn there (a white_band would otherwise make it opaque)
    cx, cy = swatch_origin("decal_a")
    tex[cy, cx, 3] = 0

    img = Image.fromarray(np.clip(tex, 0, 255).astype(np.uint8), "RGBA")
    return img


# ----------------------------------------------------------------------------------------
# Model building
# ----------------------------------------------------------------------------------------

class Group:
    def __init__(self, model, name, origin, rotation=None):
        self.model = model
        self.name = name
        self.origin = list(origin)
        self.rotation = list(rotation) if rotation else None
        self.children = []
        self.uuid = model._uuid("g:" + name)


class Cube:
    __slots__ = ("name", "frm", "to", "origin", "rotation", "faces", "uuid", "inflate")


class Model:
    def __init__(self, ident, title, palette, decals=None, seed=1):
        self.ident = ident
        self.title = title
        self.palette = palette
        self.decals = decals or {}
        self.seed = seed
        self._n = 0
        self.root = []
        self.group_names = set()
        self.elements = []
        self.painted_groups = []
        self.flat_tops = set()
        self._paint_uv = {}

    def paint(self, group):
        """Give every cube under `group` individually painted panel faces (second texture)."""
        self.painted_groups.append(group)

    def _painted_cubes(self):
        out = []

        def walk(g):
            for ch in g.children:
                if isinstance(ch, Group):
                    walk(ch)
                else:
                    out.append(ch)
        for g in self.painted_groups:
            walk(g)
        return out

    # deterministic uuids keep regenerated files diff-friendly in git
    def _uuid(self, tag):
        self._n += 1
        return str(uuid.uuid5(NS, f"{self.ident}/{self._n}/{tag}"))

    def group(self, name, origin=(0, 0, 0), parent=None, rotation=None):
        if name in self.group_names:
            raise ValueError(f"duplicate bone name {name!r} in {self.ident}")
        self.group_names.add(name)
        g = Group(self, name, origin, rotation)
        (parent.children if parent is not None else self.root).append(g)
        return g

    # -- primitive -------------------------------------------------------------------
    def box(self, parent, name, frm, to, mat="paint", rot=None, origin=None, faces=None):
        frm, to2 = [min(a, b) for a, b in zip(frm, to)], [max(a, b) for a, b in zip(frm, to)]
        c = Cube()
        c.name = name
        c.frm = frm
        c.to = to2
        c.origin = list(origin) if origin is not None else [(a + b) / 2 for a, b in zip(frm, to2)]
        c.rotation = list(rot) if rot is not None and any(abs(r) > 1e-6 for r in rot) else None
        fm = {f: mat for f in ("north", "east", "south", "west", "up", "down")}
        if faces:
            fm.update(faces)
        c.faces = fm
        c.uuid = self._uuid("c:" + name)
        parent.children.append(c)
        self.elements.append(c)
        return c

    def boxc(self, parent, name, center, size, mat="paint", rot=None, faces=None, origin=None):
        frm = [c - s / 2 for c, s in zip(center, size)]
        to = [c + s / 2 for c, s in zip(center, size)]
        return self.box(parent, name, frm, to, mat, rot=rot, origin=origin if origin else center, faces=faces)

    def obox(self, parent, name, center, size, R, mat="paint", faces=None):
        """Box of `size` centred at `center`, oriented by rotation matrix R."""
        return self.boxc(parent, name, center, size, mat, rot=mat_to_euler(R), faces=faces)

    # -- composite shapes ------------------------------------------------------------
    def disc(self, parent, name, center, diam, width, axis="x", mat="paint", q=4, faces=None):
        """Octagonal prism (q=4: true octagon from two 'plus' shapes), q=2: plus, q=1: square."""
        s = diam * math.tan(math.radians(22.5))
        D = diam
        if q == 1:
            s = D
        if axis == "x":
            A, B, rot = (width, D, s), (width, s, D), (45, 0, 0)
        elif axis == "y":
            A, B, rot = (D, width, s), (s, width, D), (0, 45, 0)
        else:
            A, B, rot = (D, s, width), (s, D, width), (0, 0, 45)
        out = [self.boxc(parent, name, center, A, mat, faces=faces)]
        if q >= 2:
            out.append(self.boxc(parent, name, center, B, mat, faces=faces))
        if q >= 4:
            out.append(self.boxc(parent, name, center, A, mat, rot=rot, faces=faces))
            out.append(self.boxc(parent, name, center, B, mat, rot=rot, faces=faces))
        return out

    def slab_yz(self, parent, name, p0, p1, x0, x1, t, mat="paint", inside=None, faces=None, extend=0.0):
        """A plate in the YZ plane from p0=(y,z) to p1=(y,z) (single-axis X rotation).
        If `inside` (y,z) is given, the line p0-p1 is the plate's outer surface."""
        (y0, z0), (y1, z1) = p0, p1
        dy, dz = y1 - y0, z1 - z0
        if dz < 0 or (abs(dz) < 1e-9 and dy < 0):
            dy, dz = -dy, -dz
        L = math.hypot(dy, dz) + 2 * extend
        th = math.degrees(math.atan2(-dy, dz))
        cy, cz = (y0 + y1) / 2, (z0 + z1) / 2
        if inside is not None:
            n = np.array([math.cos(math.radians(th)), math.sin(math.radians(th))])  # local +y in (y,z)
            if (inside[0] - cy) * n[0] + (inside[1] - cz) * n[1] < 0:
                n = -n
            cy, cz = cy + n[0] * t / 2, cz + n[1] * t / 2
        center = ((x0 + x1) / 2, cy, cz)
        return self.boxc(parent, name, center, (abs(x1 - x0), t, L), mat, rot=(th, 0, 0), faces=faces)

    def slab_xy(self, parent, name, p0, p1, z0, z1, t, mat="paint", inside=None, faces=None, extend=0.0):
        """A plate in the XY plane from p0=(x,y) to p1=(x,y) (single-axis Z rotation)."""
        (x0, y0), (x1, y1) = p0, p1
        dx, dy = x1 - x0, y1 - y0
        if dx < 0 or (abs(dx) < 1e-9 and dy < 0):
            dx, dy = -dx, -dy
        L = math.hypot(dx, dy) + 2 * extend
        ph = math.degrees(math.atan2(dy, dx))
        cx, cy = (x0 + x1) / 2, (y0 + y1) / 2
        if inside is not None:
            n = np.array([-math.sin(math.radians(ph)), math.cos(math.radians(ph))])  # local +y in (x,y)
            if (inside[0] - cx) * n[0] + (inside[1] - cy) * n[1] < 0:
                n = -n
            cx, cy = cx + n[0] * t / 2, cy + n[1] * t / 2
        center = (cx, cy, (z0 + z1) / 2)
        return self.boxc(parent, name, center, (L, t, abs(z1 - z0)), mat, rot=(0, 0, ph), faces=faces)

    def slab_xz(self, parent, name, p0, p1, y0, y1, t, mat="paint", faces=None, extend=0.0):
        """A vertical plate whose footprint runs from p0=(x,z) to p1=(x,z) (single-axis Y rotation)."""
        (x0, z0), (x1, z1) = p0, p1
        dx, dz = x1 - x0, z1 - z0
        if dx < 0 or (abs(dx) < 1e-9 and dz < 0):
            dx, dz = -dx, -dz
        L = math.hypot(dx, dz) + 2 * extend
        ang = math.degrees(math.atan2(-dz, dx))
        center = ((x0 + x1) / 2, (y0 + y1) / 2, (z0 + z1) / 2)
        return self.boxc(parent, name, center, (L, abs(y1 - y0), t), mat, rot=(0, ang, 0), faces=faces)

    def beam(self, parent, name, p0, p1, w, h, mat="paint", roll=0.0, extend=0.0, faces=None):
        """Box of cross-section w x h running between two 3D points (may need multi-axis rotation)."""
        p0, p1 = np.array(p0, float), np.array(p1, float)
        d = p1 - p0
        L = np.linalg.norm(d)
        z = d / L
        if z[2] < 0:
            z = -z
        up = np.array([0.0, 1.0, 0.0]) if abs(z[1]) < 0.95 else np.array([1.0, 0.0, 0.0])
        x = np.cross(up, z); x /= np.linalg.norm(x)
        y = np.cross(z, x)
        R = np.column_stack([x, y, z]) @ rz(roll)
        return self.obox(parent, name, (p0 + p1) / 2, (w, h, L + 2 * extend), R, mat, faces=faces)

    def tube(self, parent, name, p0, p1, diam, mat="steel", q=4, extend=0.0):
        """Octagonal tube between two 3D points."""
        s = diam * math.tan(math.radians(22.5)) if q >= 2 else diam
        self.beam(parent, name, p0, p1, diam, s, mat, 0, extend)
        if q >= 2:
            self.beam(parent, name, p0, p1, s, diam, mat, 0, extend)
        if q >= 4:
            self.beam(parent, name, p0, p1, diam, s, mat, 45, extend)
            self.beam(parent, name, p0, p1, s, diam, mat, 45, extend)

    def rrect(self, parent, name, cx, cz, wx, wz, y0, y1, r, mat="paint", q=4, top=None):
        """Rounded rectangle prism (vertical) - cast turret shapes."""
        h = y1 - y0
        cy = (y0 + y1) / 2
        faces = {"up": top} if top else None
        self.boxc(parent, name, (cx, cy, cz), (wx, h, wz - 2 * r), mat, faces=faces)
        self.boxc(parent, name, (cx, cy, cz), (wx - 2 * r, h, wz), mat, faces=faces)
        for sx in (-1, 1):
            for sz in (-1, 1):
                self.disc(parent, name, (cx + sx * (wx / 2 - r), cy, cz + sz * (wz / 2 - r)), 2 * r, h, "y", mat,
                          q=q, faces=faces)

    def decal(self, parent, name, center, size, face, mat="decal_a"):
        """Thin, transparent-edged plate carrying a decal on one face.
        face: north/south/east/west/up; the plate sits *on* the surface at `center`."""
        w, h = size
        t = 0.04
        cx, cy, cz = center
        if face in ("east", "west"):
            sgn = 1 if face == "east" else -1
            c = (cx + sgn * t / 2, cy, cz); sz = (t, h, w)
        elif face in ("north", "south"):
            sgn = 1 if face == "south" else -1
            c = (cx, cy, cz + sgn * t / 2); sz = (w, h, t)
        else:
            c = (cx, cy + t / 2, cz); sz = (w, t, h)
        faces = {f: CLEAR for f in ("north", "east", "south", "west", "up", "down")}
        faces[face] = mat
        return self.boxc(parent, name, c, sz, mat, faces=faces)

    # -- export --------------------------------------------------------------------
    def _face_uv(self, cube, face, mat):
        sx = cube.to[0] - cube.frm[0]
        sy = cube.to[1] - cube.frm[1]
        sz = cube.to[2] - cube.frm[2]
        if mat == CLEAR:
            # top-left texel of decal_a is always transparent
            ox, oy = swatch_origin("decal_a")
            return [ox, oy, ox + 0.5, oy + 0.5]
        ox, oy = swatch_origin(mat)
        if MAT_MODE[mat] == "full":
            return [ox, oy, ox + SW, oy + SW]
        w, h = {"north": (sx, sy), "south": (sx, sy), "east": (sz, sy), "west": (sz, sy),
                "up": (sx, sz), "down": (sx, sz)}[face]
        uw = min(max(w, 0.25), SW)
        vh = min(max(h, 0.25), SW)
        hsh = int(hashlib.md5(f"{cube.uuid}{face}".encode()).hexdigest()[:8], 16)
        du = (hsh % 997) / 997.0 * (SW - uw)
        dv = ((hsh // 997) % 991) / 991.0 * (SW - vh)
        # whole-pixel start, clamped so the window never leaves its own swatch
        u0 = min(round(ox + du), math.floor(ox + SW - uw))
        v0 = min(round(oy + dv), math.floor(oy + SW - vh))
        return [r6(u0), r6(v0), r6(u0 + uw), r6(v0 + vh)]

    @staticmethod
    def _tex_entry(name, size, uid, b64, tid):
        return {
            "path": "", "name": name, "folder": "", "namespace": "", "id": str(tid),
            "group": "", "width": size, "height": size, "uv_width": size, "uv_height": size,
            "particle": False, "use_as_default": False, "layers_enabled": False,
            "sync_to_project": "", "render_mode": "default", "render_sides": "auto",
            "pbr_channel": "color", "frame_time": 1, "frame_order_type": "loop",
            "frame_order": "", "frame_interpolate": False, "visible": True,
            "internal": True, "saved": False, "uuid": uid,
            "relative_path": f"../../textures/{name}",
            "source": "data:image/png;base64," + b64,
        }

    def _face_json(self, c, f, m):
        key = (c.uuid, f)
        if key in self._paint_uv:
            return {"uv": self._paint_uv[key], "texture": 1}
        return {"uv": self._face_uv(c, f, m), "texture": 0}

    def to_json(self, tex_png_b64, tex_name, extra=None):
        elements = []
        for c in self.elements:
            e = {
                "name": c.name, "box_uv": False, "rescale": False, "locked": False,
                "light_emission": 0, "render_order": "default", "allow_mirror_modeling": True,
                "from": [r6(v) for v in c.frm], "to": [r6(v) for v in c.to],
                "autouv": 0, "color": MAT_INDEX.get(c.faces["north"], 0) % 8,
                "origin": [r6(v) for v in c.origin],
            }
            if c.rotation:
                e["rotation"] = [r6(v) for v in c.rotation]
            e["faces"] = {f: self._face_json(c, f, m) for f, m in c.faces.items()}
            e["type"] = "cube"
            e["uuid"] = c.uuid
            elements.append(e)

        def g2j(g):
            d = {"name": g.name, "origin": [r6(v) for v in g.origin], "color": 0, "uuid": g.uuid,
                 "export": True, "mirror_uv": False, "isOpen": False, "locked": False,
                 "visibility": True, "autouv": 0}
            if g.rotation:
                d["rotation"] = [r6(v) for v in g.rotation]
            d["children"] = [g2j(ch) if isinstance(ch, Group) else ch.uuid for ch in g.children]
            return d

        root_children = []
        for ch in self.root:
            root_children.append(g2j(ch) if isinstance(ch, Group) else ch.uuid)

        return {
            "meta": {"format_version": "4.10", "model_format": "free", "box_uv": False},
            "name": self.ident,
            "model_identifier": self.ident,
            "visible_box": [1, 1, 0],
            "variable_placeholders": "",
            "variable_placeholder_buttons": [],
            "timeline_setups": [],
            "unhandled_root_fields": {},
            "resolution": {"width": TEX, "height": TEX},
            "elements": elements,
            "outliner": root_children,
            "textures": [self._tex_entry(tex_name, TEX, self._uuid("tex"), tex_png_b64, 0)] + (
                [self._tex_entry(extra[0], extra[1], self._uuid("tex2"), extra[2], 1)] if extra else []),
        }

    def save(self, bbmodel_path, texture_path):
        img = make_texture(self.palette, self.seed, self.decals)
        buf = io.BytesIO()
        img.save(buf, "PNG", optimize=True)
        img.save(texture_path, "PNG", optimize=True)
        b64 = base64.b64encode(buf.getvalue()).decode()
        extra = None
        if self.painted_groups:
            from paint import paint_faces
            pimg, self._paint_uv = paint_faces(self, self._painted_cubes(), img, PALETTES[self.palette], self.seed)
            ppath = texture_path[:-4] + "_panels.png"
            pimg.save(ppath, "PNG", optimize=True)
            pbuf = io.BytesIO()
            pimg.save(pbuf, "PNG", optimize=True)
            extra = (ppath.split("/")[-1], pimg.width, base64.b64encode(pbuf.getvalue()).decode())
        data = self.to_json(b64, texture_path.split("/")[-1], extra)
        with open(bbmodel_path, "w") as f:
            json.dump(data, f, separators=(",", ":"))
        return len(self.elements), len(self.group_names)


# ----------------------------------------------------------------------------------------
# Track geometry
# ----------------------------------------------------------------------------------------

def _hull(points):
    pts = sorted(set(points))
    if len(pts) < 3:
        return pts

    def cross(o, a, b):
        return (a[0] - o[0]) * (b[1] - o[1]) - (a[1] - o[1]) * (b[0] - o[0])
    lower, upper = [], []
    for p in pts:
        while len(lower) >= 2 and cross(lower[-2], lower[-1], p) <= 0:
            lower.pop()
        lower.append(p)
    for p in reversed(pts):
        while len(upper) >= 2 and cross(upper[-2], upper[-1], p) <= 0:
            upper.pop()
        upper.append(p)
    return lower[:-1] + upper[:-1]


def track_links(circles, pitch, thickness):
    """circles: list of (z, y, r) the track wraps around. Returns list of ((y0,z0),(y1,z1)) chords
    on the track's centre line, one per link, evenly spaced around the convex wrap."""
    pts = []
    for (z, y, r) in circles:
        R = r + thickness / 2
        for k in range(72):
            a = 2 * math.pi * k / 72
            pts.append((round(z + R * math.cos(a), 5), round(y + R * math.sin(a), 5)))
    hull = _hull(pts)
    segs = []
    per = 0.0
    for i in range(len(hull)):
        a, b = hull[i], hull[(i + 1) % len(hull)]
        L = math.dist(a, b)
        segs.append((a, b, per, L))
        per += L
    n = max(8, round(per / pitch))

    def at(s):
        s %= per
        for a, b, s0, L in segs:
            if s0 <= s <= s0 + L + 1e-9:
                t = (s - s0) / L if L else 0
                return (a[0] + (b[0] - a[0]) * t, a[1] + (b[1] - a[1]) * t)
        return segs[-1][1]
    out = []
    for i in range(n):
        p0, p1 = at(i * per / n), at((i + 1) * per / n)
        out.append(((p0[1], p0[0]), (p1[1], p1[0])))
    return out, per / n
