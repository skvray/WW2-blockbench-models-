"""
bbgen - a small library for generating Blockbench (.bbmodel) aircraft models.

Conventions used by every model in this repository
---------------------------------------------------
* Format: Blockbench "Generic Model" (model_format "free"), project format 4.10.
* Scale: 16 Blockbench units = 1 metre (one Minecraft block), i.e. true 1:1 scale.
* Orientation: the aircraft faces NORTH (-Z). +X is its right-hand (starboard) side.
  Y = 0 is the ground, the model is centred on X = 0.
* Rotations follow Blockbench / three.js: Euler order ZYX, degrees, positive X-rotation
  raises a part that points north (nose up).
* Texture 0: one 256x256 PNG laid out as an 8x8 grid of 32x32 material swatches. Only a few
  faces use it directly (insignia, gun muzzles, grilles); "full" materials map a whole swatch.
* Texture 1 (<id>_panels.png): every other face gets its own painted area at 1 px per unit
  (see paint.py), in the chunky panel style of the companion tank models.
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
    # name        mode       (camo = upper colour with blotches, under = undersurface colour)
    ("paint", "tile"), ("paint_dk", "tile"), ("paint_lt", "tile"), ("camo", "tile"),
    ("under", "tile"), ("accent", "tile"), ("yellow", "tile"), ("rubber", "tile"),
    ("steel", "tile"), ("steel_lt", "tile"), ("rust", "tile"), ("white", "tile"),
    ("cable", "tile"), ("glass", "tile"), ("grille", "full"), ("bore", "full"),
    ("lamp", "full"), ("decal_a", "full"), ("decal_b", "full"), ("decal_c", "full"),
    ("decal_d", "full"), ("black", "tile"),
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


def _dilate(m, r=1):
    out = m.copy()
    for dy in range(-r, r + 1):
        for dx in range(-r, r + 1):
            out |= np.roll(np.roll(m, dy, 0), dx, 1)
    return out


def _rgba(px, alpha=None):
    a = np.full((SW, SW, 1), 255, np.float32) if alpha is None else alpha[:, :, None].astype(np.float32) * 255
    return np.concatenate([np.clip(px, 0, 255), a], axis=2)


WHITE = (228, 226, 218)
RAF_BLUE, RAF_RED, RAF_YELLOW = (44, 52, 96), (150, 40, 36), (214, 176, 52)
US_BLUE = (34, 46, 92)
SU_RED, JP_RED = (176, 30, 26), (178, 34, 30)


def _decal(kind):
    """National insignia, drawn into one 32x32 swatch. Transparent outside the marking.
    Asymmetric markings are drawn with the aircraft's nose towards the LEFT edge / TOP edge."""
    px = np.zeros((SW, SW, 3), np.float32)
    alpha = np.zeros((SW, SW), bool)
    yy, xx = np.mgrid[0:SW, 0:SW] + 0.5
    d = np.hypot(xx - 16, yy - 16)
    if kind == "raf_c1":          # fuselage roundel: yellow ring, blue, white, red
        alpha = d <= 15.6
        px[alpha] = RAF_YELLOW
        px[d <= 13.6] = RAF_BLUE
        px[d <= 7.4] = WHITE
        px[d <= 5.6] = RAF_RED
    elif kind == "raf_b":         # upper wing roundel: blue and red
        alpha = d <= 15.6
        px[alpha] = RAF_BLUE
        px[d <= 6.4] = RAF_RED
    elif kind == "raf_c":         # lower wing roundel: blue, white, red
        alpha = d <= 15.6
        px[alpha] = RAF_BLUE
        px[d <= 9.0] = WHITE
        px[d <= 6.6] = RAF_RED
    elif kind == "fin_flash":     # red leading (left), white, blue
        alpha[:] = True
        px[:, 0:14] = RAF_RED
        px[:, 14:18] = WHITE
        px[:, 18:32] = RAF_BLUE
    elif kind == "us_star_bar":   # drawn for a 2:1 plate: white star on blue disc, white bars, blue outline
        X, Y = (xx - 16) / 8.0, (yy - 16) / 16.0          # in units of the disc radius
        disc = X ** 2 + Y ** 2 <= 0.97
        bars = (abs(Y) <= 0.26) & (abs(X) <= 1.9)
        outline = _dilate(disc | bars, 1)
        alpha = outline
        px[outline] = US_BLUE
        px[bars] = WHITE
        px[disc] = US_BLUE
        star = np.zeros((SW, SW), bool)
        pts = [(0.88 * (1 if k % 2 == 0 else 0.382) * math.cos(math.radians(-90 + k * 36)),
                0.88 * (1 if k % 2 == 0 else 0.382) * math.sin(math.radians(-90 + k * 36)) + 0.04) for k in range(10)]
        for i in range(10):
            (x1, y1), (x2, y2) = pts[i], pts[(i + 1) % 10]
            cond = (y1 > Y) != (y2 > Y)
            star ^= cond & (X < (x2 - x1) * (Y - y1) / (y2 - y1 + 1e-9) + x1)
        px[star] = WHITE
    elif kind == "balkenkreuz":   # black cross with white flanks
        white = ((abs(xx - 16) <= 5.5) & (abs(yy - 16) <= 15)) | ((abs(yy - 16) <= 5.5) & (abs(xx - 16) <= 15))
        black = ((abs(xx - 16) <= 3.5) & (abs(yy - 16) <= 13)) | ((abs(yy - 16) <= 3.5) & (abs(xx - 16) <= 13))
        alpha = white
        px[white] = WHITE
        px[black] = (24, 24, 26)
    elif kind == "balkenkreuz_lv":  # late-war low-visibility: white outline only
        white = ((abs(xx - 16) <= 5.5) & (abs(yy - 16) <= 15)) | ((abs(yy - 16) <= 5.5) & (abs(xx - 16) <= 15))
        inner = ((abs(xx - 16) <= 3.5) & (abs(yy - 16) <= 13)) | ((abs(yy - 16) <= 3.5) & (abs(xx - 16) <= 13))
        alpha = white & ~inner
        px[alpha] = WHITE
    elif kind == "red_star":      # red star with white outline
        star = _star_mask(16, 17, 15)
        inner = _star_mask(16, 17, 12.2)
        alpha = star
        px[star] = WHITE
        px[inner] = SU_RED
    elif kind == "hinomaru_w":    # red disc, white surround
        alpha = d <= 15.6
        px[alpha] = WHITE
        px[d <= 12.6] = JP_RED
    elif kind == "hinomaru":
        alpha = d <= 15.6
        px[alpha] = JP_RED
    elif kind == "white_band":
        alpha[:] = True
        px[:] = WHITE
    else:
        raise ValueError(f"unknown decal kind {kind!r}")
    px += np.random.default_rng(7).normal(0, 2.5, (SW, SW, 1))
    return _rgba(px, alpha)


def _pal(base, camo, under, dark, accent, light=None, camo_r=(9.0, 22.0), camo_n=60, mottle=False,
         under_camo=False):
    """base = main upper colour, camo = extra upper colours (blotches), under = undersurface colour,
    dark = anti-glare / propeller black, accent = spinner, bands, ID markings."""
    light = light or tuple(min(255, int(c * 1.22)) for c in base)
    return dict(base=base, camo=camo, under=under, dark=dark, accent=accent, light=light,
                camo_r=camo_r, camo_n=camo_n, mottle=mottle, under_camo=under_camo)


PALETTES = {
    # RAF day fighter scheme: Ocean Grey / Dark Green over Medium Sea Grey, Sky spinner and band
    "raf_day": _pal((88, 92, 98), [(58, 70, 48)], (150, 154, 154), (38, 40, 38), (174, 190, 156)),
    # USAAF natural metal with olive drab anti-glare panel, red nose
    "usaaf_nmf": _pal((166, 170, 174), [], (166, 170, 174), (76, 74, 46), (168, 36, 32)),
    # Luftwaffe RLM 74/75 over 76, mottled fuselage sides; yellow (Bf 109) or red (Fw 190) accent
    "lw_7475_yellow": _pal((100, 100, 108), [(64, 72, 68)], (164, 178, 186), (42, 48, 40), (212, 168, 40),
                           camo_r=(6.0, 15.0), camo_n=90, mottle=True),
    "lw_7475_red": _pal((100, 100, 108), [(64, 72, 68)], (164, 178, 186), (42, 48, 40), (164, 36, 30),
                        camo_r=(6.0, 15.0), camo_n=90, mottle=True),
    # VVS AMT-11 blue-grey / AMT-12 dark grey over AMT-7 light blue, red spinner
    "vvs_grey": _pal((122, 134, 144), [(72, 78, 86)], (150, 176, 194), (40, 42, 44), (168, 34, 30)),
    # IJN dark green over grey, black cowling, yellow wing-root ID stripes
    "ijn_green": _pal((54, 68, 48), [], (172, 170, 150), (34, 34, 36), (222, 172, 40)),
}


def make_texture(palette, seed, decals):
    """decals: dict with keys decal_a .. decal_d -> insignia kind (see _decal)."""
    pal = PALETTES[palette]
    rng = np.random.default_rng(seed)
    tex = np.zeros((TEX, TEX, 4), np.float32)

    def put(mat, rgba):
        x, y = swatch_origin(mat)
        tex[y:y + SW, x:x + SW] = rgba

    put("paint", _rgba(_grain(rng, pal["base"], 2.6, 3.2, chips=10)))
    put("paint_dk", _rgba(_grain(rng, pal["dark"], 2.4, 2.6, chips=6)))
    put("paint_lt", _rgba(_grain(rng, pal["light"], 2.4, 2.8, chips=8)))
    put("camo", _rgba(_grain(rng, pal["base"], 2.6, 3.2, chips=8)))
    put("under", _rgba(_grain(rng, pal["under"], 2.4, 2.8, chips=6)))
    put("accent", _rgba(_grain(rng, pal["accent"], 2.4, 2.6, chips=4)))
    put("yellow", _rgba(_grain(rng, (214, 176, 40), 2.4, 2.6)))
    put("rubber", _rgba(_grain(rng, (38, 38, 40), 3, 3)))
    put("steel", _rgba(_grain(rng, (66, 66, 66), 4, 5, chips=8, chip_col=(112, 110, 106))))
    put("steel_lt", _rgba(_grain(rng, (132, 132, 128), 5, 6, chips=8, chip_col=(96, 92, 86))))
    put("rust", _rgba(_grain(rng, (98, 62, 42), 9, 10, chips=30, chip_col=(52, 36, 28))))
    put("white", _rgba(_grain(rng, WHITE, 3, 3)))
    put("cable", _rgba(_grain(rng, (40, 40, 40), 2, 2)))
    put("black", _rgba(_grain(rng, (34, 34, 36), 2.2, 2.4)))
    glass = _grain(rng, (30, 42, 52), 2, 3)
    for i in range(SW):
        glass[i, max(0, i - 3):min(SW, i + 1)] = (92, 112, 124)
    put("glass", _rgba(glass))

    g = _grain(rng, (48, 48, 46), 3, 3)
    for yy in range(3, 29, 4):
        g[yy:yy + 2, 2:30] = (22, 22, 22)
    put("grille", _rgba(g))

    yy, xx = np.mgrid[0:SW, 0:SW] + 0.5
    d = np.hypot(xx - 16, yy - 16)
    bore = _grain(rng, (64, 64, 64), 4, 3)
    bore[d < 13.5] = (34, 34, 34)
    bore[d < 10] = (10, 10, 10)
    put("bore", _rgba(bore))
    lamp = _grain(rng, (58, 58, 56), 3, 3)
    lamp[d < 12] = (214, 210, 170)
    lamp[d < 6] = (240, 236, 200)
    put("lamp", _rgba(lamp))

    for key in ("decal_a", "decal_b", "decal_c", "decal_d"):
        put(key, _decal(decals.get(key, "white_band")))
    # the CLEAR pseudo-material samples the top-left texel of decal_a: keep it transparent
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
        self._uv_flip = {}
        self.split_y = None          # fuselage side faces below this height get the under colour
        self.surface_cubes = set()   # wing/tail cubes: lower half of edge faces get the under colour
        self.attitude = None         # root bone whose rotation (ground attitude) painting ignores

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

    def decal(self, parent, name, center, size, face, mat="decal_a", rot=None):
        """Thin plate with transparent edges carrying a marking on one face.
        face: north/south/east/west/up/down; the plate sits *on* the surface at `center`.
        size = (width, height) as seen on that face. `rot` optionally tilts the plate (about its
        centre) to lie on a sloped surface. The marking is oriented so that its left edge (side
        faces) or top edge (up/down faces) points to the aircraft's nose on every face."""
        w, h = size
        t = 0.04
        cx, cy, cz = center
        if face in ("east", "west"):
            sgn = 1 if face == "east" else -1
            c = (cx + sgn * t / 2, cy, cz); sz = (t, h, w)
        elif face in ("north", "south"):
            sgn = 1 if face == "south" else -1
            c = (cx, cy, cz + sgn * t / 2); sz = (w, h, t)
        elif face == "up":
            c = (cx, cy + t / 2, cz); sz = (w, t, h)
        elif face == "down":
            c = (cx, cy - t / 2, cz); sz = (w, t, h)
        else:
            raise ValueError(face)
        if rot is not None:
            R = euler_to_mat(rot)
            c = tuple(np.array(center) + R @ (np.array(c) - np.array(center)))
        faces = {f: CLEAR for f in ("north", "east", "south", "west", "up", "down")}
        faces[face] = mat
        cube = self.boxc(parent, name, c, sz, mat, faces=faces, rot=rot)
        # Blockbench maps the east face's u from south to north, and shows the down face rotated
        # 180 deg (seen from below, nose up). Flip those so the nose side of the marking always
        # faces forward (east/west sides are mirror images, as on real aircraft).
        if face == "east":
            self._uv_flip[(cube.uuid, face)] = (True, False)
        elif face == "down":
            self._uv_flip[(cube.uuid, face)] = (True, True)
        return cube

    def translate(self, d):
        """Move every cube, pivot and bone origin by the vector d."""
        d = np.array(d, float)
        for c in self.elements:
            c.frm = list(np.array(c.frm) + d)
            c.to = list(np.array(c.to) + d)
            c.origin = list(np.array(c.origin) + d)

        def walk(g):
            g.origin = list(np.array(g.origin) + d)
            for ch in g.children:
                if isinstance(ch, Group):
                    walk(ch)
        for g in self.root:
            if isinstance(g, Group):
                walk(g)
        if self.split_y is not None:
            self.split_y += d[1]

    def cube_matrices(self, skip_rotation=()):
        """{cube uuid: 4x4 bone transform} (group rotations applied about their origins).
        Rotations of the groups in `skip_rotation` are ignored."""
        out = {}

        def aff(origin, rot):
            M = np.eye(4)
            if rot:
                o = np.array(origin, float)
                R = euler_to_mat(rot)
                M[:3, :3] = R
                M[:3, 3] = o - R @ o
            return M

        def walk(items, M):
            for it in items:
                if isinstance(it, Group):
                    walk(it.children, M if it in skip_rotation else M @ aff(it.origin, it.rotation))
                else:
                    out[it.uuid] = M
        walk(self.root, np.eye(4))
        return out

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
            fu, fv = self._uv_flip.get((cube.uuid, face), (False, False))
            u1, u2 = (ox + SW, ox) if fu else (ox, ox + SW)
            v1, v2 = (oy + SW, oy) if fv else (oy, oy + SW)
            return [u1, v1, u2, v2]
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
