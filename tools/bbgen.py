"""
bbgen - a small library for generating Blockbench (.bbmodel) vehicle, gun and aircraft models.

Conventions used by every model in this repository
---------------------------------------------------
* Format: Blockbench "Generic Model" (model_format "free"), project format 4.10.
* Scale: 16 Blockbench units = 1 metre (one Minecraft block), i.e. true 1:1 scale.
* Orientation: the vehicle / gun / aircraft faces NORTH (-Z). +X is its right-hand side.
  Y = 0 is the ground, the model is centred on X = 0.
* Rotations follow Blockbench / three.js: Euler order ZYX, degrees, positive X-rotation
  raises a part that points north (gun elevation, nose up).
* Texture 0: one 256x256 PNG laid out as an 8x8 grid of 32x32 material swatches. Faces that use
  it directly: insignia, gun muzzles, track links, fans, (aircraft) intakes, and faces that are
  completely buried inside other geometry. "Full" materials map a whole swatch.
* Texture 1 (<id>_panels.png): every other face gets its own painted area at 1 px per unit
  (see paint.py), in a chunky hand-painted panel style.
* Animations: Model.animation() adds Blockbench animations; values are given in the same
  convention as bone rotations and converted to the file's keyframe convention on export.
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
    # name        mode       (camo = base colour with camouflage blotches, under = undersurface colour)
    ("paint", "tile"), ("paint_dk", "tile"), ("paint_lt", "tile"), ("camo", "tile"),
    ("mud", "tile"), ("track", "full"), ("rubber", "tile"), ("steel", "tile"),
    ("steel_lt", "tile"), ("wood", "tile"), ("glass", "tile"), ("grille", "full"),
    ("hatch", "full"), ("canvas", "tile"), ("decal_a", "full"), ("decal_b", "full"),
    ("bore", "full"), ("lamp", "full"), ("rust", "tile"), ("white", "tile"),
    ("tread", "tile"), ("bolted", "tile"), ("cable", "tile"), ("brass", "tile"),
    ("decal_c", "full"), ("vision", "full"), ("fan", "full"), ("link_top", "full"),
    ("under", "tile"), ("accent", "tile"), ("yellow", "tile"), ("decal_d", "full"),
    ("black", "tile"), ("intake", "full"),
]
DECAL_KEYS = ("decal_a", "decal_b", "decal_c", "decal_d")
MAT_INDEX = {name: i for i, (name, _) in enumerate(MATERIALS)}
MAT_MODE = dict(MATERIALS)
NUDGE = 0.03       # units a face is moved to win a tie with a coplanar face (see resolve_coplanar)
FACE_AXIS = {"east": 0, "west": 0, "up": 1, "down": 1, "south": 2, "north": 2}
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
    if kind == "us_star_circle":  # tank: white star in a white ring
        ring = (d <= 15.2) & (d >= 13.3)
        alpha = ring | _star_mask(16, 16.6, 12.6)
        px[:] = WHITE
    elif kind == "us_star":       # tank: plain white star
        alpha = _star_mask(16, 17, 15)
        px[:] = WHITE
    elif kind == "raf_c1":          # fuselage roundel: yellow ring, blue, white, red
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


def _pal(base, camo, under=None, dark=None, accent=None, light=None, camo_r=(9.0, 22.0), camo_n=60,
         mottle=False, style="aircraft", mud=(104, 88, 64), track="steel", canvas=(126, 116, 84)):
    """One colour scheme.
    base = main (upper) colour, camo = extra camouflage colours (blotches on 'camo' faces),
    under = undersurface colour (aircraft; defaults to base), dark = anti-glare / shadow colour,
    accent = spinner, bands, ID markings, light = highlight colour.
    camo_n / camo_r = number and radius range (units) of the 3D camouflage blobs; mottle = soft
    mottle on aircraft fuselage sides. style 'armour' or 'aircraft' picks the panel-painting style
    (see paint.py) and the grille / glass / cable swatches; mud, track, canvas are for vehicles."""
    light = light or tuple(min(255, int(c * 1.22)) for c in base)
    dark = dark or tuple(int(c * 0.72) for c in base)
    return dict(base=base, camo=camo, under=under or base, dark=dark, accent=accent or dark, light=light,
                camo_r=camo_r, camo_n=camo_n, mottle=mottle, style=style, mud=mud, track=track, canvas=canvas)


def _armour(base, dark, light, camo=(), mud=(104, 88, 64), track="steel", canvas=(126, 116, 84)):
    return _pal(base, list(camo), dark=dark, light=light, camo_r=(3.0, 7.5), camo_n=320, style="armour",
                mud=mud, track=track, canvas=canvas)


PALETTES = {
    # --- vehicles and guns ---
    "us_od": _armour((86, 84, 52), (62, 61, 38), (116, 113, 76), track="rubber", canvas=(112, 104, 74)),
    "de_dunkelgelb": _armour((186, 160, 106), (148, 126, 82), (208, 186, 134),
                             camo=[(76, 86, 50), (108, 62, 40)], mud=(112, 94, 68)),
    "de_dunkelgelb_plain": _armour((184, 160, 108), (146, 126, 84), (206, 186, 136), mud=(112, 94, 68)),
    "su_4bo": _armour((74, 86, 50), (54, 63, 36), (98, 110, 68), mud=(100, 86, 62)),
    # --- aircraft ---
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
    armour = pal["style"] == "armour"
    rng = np.random.default_rng(seed)
    tex = np.zeros((TEX, TEX, 4), np.float32)

    def put(mat, rgba):
        x, y = swatch_origin(mat)
        tex[y:y + SW, x:x + SW] = rgba

    base = pal["base"]
    put("paint", _rgba(_grain(rng, base, 2.6, 3.2, chips=10)))
    put("paint_dk", _rgba(_grain(rng, pal["dark"], 2.4, 2.6, chips=6)))
    put("paint_lt", _rgba(_grain(rng, pal["light"], 2.4, 2.8, chips=8)))
    camo = _grain(rng, base, 2.6, 3.2, chips=8)
    if armour:
        for k, col in enumerate(pal["camo"][:2]):
            _blob(camo, rng, col, 3 - k, 3.0 - 0.5 * k, 5.5 - k)
    put("camo", _rgba(camo))
    put("under", _rgba(_grain(rng, pal["under"], 2.4, 2.8, chips=6)))
    put("accent", _rgba(_grain(rng, pal["accent"], 2.4, 2.6, chips=4)))
    put("yellow", _rgba(_grain(rng, (214, 176, 40), 2.4, 2.6)))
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
    put("link_top", _rgba(t * 0.9))

    put("rubber", _rgba(_grain(rng, (38, 38, 40), 3, 3)))
    tread = _grain(rng, (40, 40, 42), 3, 2)
    for yy in range(0, SW, 4):
        tread[yy:yy + 2] *= 0.65
    put("tread", _rgba(tread))
    put("steel", _rgba(_grain(rng, (66, 66, 66), 4, 5, chips=8, chip_col=(112, 110, 106))))
    put("steel_lt", _rgba(_grain(rng, (132, 132, 128), 5, 6, chips=8, chip_col=(96, 92, 86))))
    wood = _grain(rng, (124, 92, 58), 4, 4)
    for yy in range(SW):
        wood[yy] *= 0.92 + 0.08 * math.sin(yy * 1.7 + rng.random())
    for _ in range(6):
        y = rng.integers(0, SW); wood[y, :] *= 0.82
    put("wood", _rgba(wood))
    put("rust", _rgba(_grain(rng, (100, 60, 38), 9, 10, chips=30, chip_col=(56, 37, 27))))
    put("white", _rgba(_grain(rng, WHITE, 3, 3)))
    put("black", _rgba(_grain(rng, (34, 34, 36), 2.2, 2.4)))
    put("canvas", _rgba(_grain(rng, pal["canvas"], 6, 6)))
    put("brass", _rgba(_grain(rng, (168, 132, 64), 6, 6)))
    bolted = _grain(rng, base, 2.6, 3.2, chips=8)
    for by in range(3, SW, 8):
        for bx in range(3, SW, 8):
            bolted[by, bx] = np.array(base) * 1.25
            bolted[by + 1, bx] = np.array(base) * 0.7
    put("bolted", _rgba(bolted))
    if armour:                     # tow cable / wire rope
        cable = _grain(rng, (70, 66, 58), 6, 3)
        for i in range(SW):
            cable[i, (i * 2) % SW] *= 0.6
    else:                          # aerial wire, brake lines
        cable = _grain(rng, (40, 40, 40), 2, 2)
    put("cable", _rgba(cable))

    glass = _grain(rng, (22, 30, 34) if armour else (30, 42, 52), 2, 3)
    for i in range(SW):
        glass[i, max(0, i - 3):min(SW, i + 1)] = (70, 86, 92) if armour else (92, 112, 124)
    put("glass", _rgba(glass))

    # engine-deck grille: louvres in the base colour
    g = _grain(rng, base, 4, 5, chips=6)
    g[0:2, :] *= 0.75; g[30:32, :] *= 0.75; g[:, 0:2] *= 0.75; g[:, 30:32] *= 0.75
    for yy in range(4, 29, 4):
        g[yy:yy + 2, 3:29] = (30, 30, 30)
        g[yy + 2, 3:29] *= 1.15
    put("grille", _rgba(g))
    # aircraft intake / radiator face: dark slats
    g = _grain(rng, (48, 48, 46), 3, 3)
    for yy in range(3, 29, 4):
        g[yy:yy + 2, 2:30] = (22, 22, 22)
    put("intake", _rgba(g))

    h = _grain(rng, base, 4, 5, chips=8)
    h[1:3, 1:31] *= 0.7; h[29:31, 1:31] *= 0.7; h[1:31, 1:3] *= 0.7; h[1:31, 29:31] *= 0.7
    h[4:8, 6:11] = (54, 52, 48); h[4:8, 21:26] = (54, 52, 48)        # hinges
    h[22:24, 13:19] = (60, 58, 54)                                     # handle
    put("hatch", _rgba(h))

    vision = _grain(rng, (52, 52, 50), 3, 3)
    vision[10:22, 2:30] = (20, 26, 30)
    vision[12:14, 4:28] = (78, 92, 96)
    put("vision", _rgba(vision))

    yy, xx = np.mgrid[0:SW, 0:SW] + 0.5
    d = np.hypot(xx - 16, yy - 16)
    fan = _grain(rng, base, 4, 5, chips=6)
    fan[(d > 13) & (d < 15.5)] *= 0.65
    for k in range(-14, 15, 3):
        fan[(abs(yy - 16 - k) < 0.8) & (d < 13)] = (34, 34, 34)
    put("fan", _rgba(fan))
    bore = _grain(rng, (64, 64, 64), 4, 3)
    bore[d < 13.5] = (34, 34, 34)
    bore[d < 10] = (10, 10, 10)
    put("bore", _rgba(bore))
    lamp = _grain(rng, (58, 58, 56), 3, 3)
    lamp[d < 12] = (214, 210, 170)
    lamp[d < 6] = (240, 236, 200)
    put("lamp", _rgba(lamp))

    for key in DECAL_KEYS:
        put(key, _decal(decals.get(key, "white_band")))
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


def _num(v):
    v = round(float(v), 4)
    return "0" if v == 0 else f"{v:g}"


class Animation:
    """A Blockbench animation. Keyframe values use the same convention as bone rotations in this
    library (positive X rotation raises a part pointing north, +Z position moves it backwards)."""

    def __init__(self, model, name, length, loop):
        if loop not in ("loop", "once", "hold"):
            raise ValueError(loop)
        self.model = model
        self.name = name
        self.length = float(length)
        self.loop = loop
        self.uuid = model._uuid("anim:" + name)
        self.tracks = []     # (group, channel, [(time, (x, y, z))], interpolation)

    def _add(self, bone, channel, keys, interp):
        g = bone if isinstance(bone, Group) else self.model.group_by_name(bone)
        keys = [(float(t), tuple(float(v) for v in xyz)) for t, xyz in keys]
        for t, _ in keys:
            if not -1e-9 <= t <= self.length + 1e-9:
                raise ValueError(f"keyframe time {t} outside animation {self.name!r} ({self.length} s)")
        self.tracks.append((g, channel, keys, interp))
        return self

    def rotate(self, bone, keys, interp="linear"):
        """keys: [(time, (x, y, z) degrees)] - rotation added to the bone's own rotation."""
        return self._add(bone, "rotation", keys, interp)

    def move(self, bone, keys, interp="linear"):
        """keys: [(time, (x, y, z) units)] - offset of the bone from its rest position."""
        return self._add(bone, "position", keys, interp)

    def to_json(self):
        animators = {}
        for g, channel, keys, interp in self.tracks:
            a = animators.setdefault(g.uuid, {"name": g.name, "type": "bone", "keyframes": []})
            for t, (x, y, z) in keys:
                # Project files up to format 4.x store rotation X/Y and position X negated
                # relative to the bone's own rotation (Blockbench inverts them again on load).
                if channel == "rotation":
                    x, y = -x, -y
                else:
                    x = -x
                a["keyframes"].append({
                    "channel": channel, "data_points": [{"x": _num(x), "y": _num(y), "z": _num(z)}],
                    "uuid": self.model._uuid(f"kf:{self.name}:{g.name}:{channel}:{t}"),
                    "time": round(t, 4), "color": -1, "interpolation": interp,
                })
        return {
            "uuid": self.uuid, "name": self.name, "loop": self.loop, "override": False,
            "length": round(self.length, 4), "snapping": 24, "selected": False,
            "anim_time_update": "", "blend_weight": "", "start_delay": "", "loop_delay": "",
            "animators": animators,
        }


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
        self.animations = []
        self.flat_tops = set()
        self._paint_uv = {}
        self._uv_flip = {}
        self.split_y = None          # fuselage side faces below this height get the under colour
        self.surface_cubes = set()   # wing/tail cubes: lower half of edge faces get the under colour
        self.attitude = None         # root bone whose rotation (ground attitude) painting ignores
        self._face_override = {}     # {(cube uuid, face): (uv, rotation)} used by lite models
        self.omit_hidden = False     # lite models: buried faces get no texture at all
        self.fixed_hidden = None     # buried faces worked out elsewhere (lite models)
        self.hidden = set()
        self.nudged = 0              # faces moved by resolve_coplanar at save time

    def group_by_name(self, name):
        def walk(items):
            for it in items:
                if isinstance(it, Group):
                    if it.name == name:
                        return it
                    r = walk(it.children)
                    if r is not None:
                        return r
        g = walk(self.root)
        if g is None:
            raise KeyError(f"no bone named {name!r} in {self.ident}")
        return g

    def groups(self):
        out = []

        def walk(items):
            for it in items:
                if isinstance(it, Group):
                    out.append(it)
                    walk(it.children)
        walk(self.root)
        return out

    def animation(self, name, length, loop="loop"):
        """Add a Blockbench animation. loop: 'loop', 'once' or 'hold'."""
        a = Animation(self, name, length, loop)
        self.animations.append(a)
        return a

    # -- hidden-face culling ---------------------------------------------------------
    def buried_faces(self, step=0.5, inset=0.05, lift=0.02):
        """{(cube uuid, face)} of faces that cannot be seen because every point of the face lies
        inside other cubes of the SAME bone (cubes in other bones can move, so they never hide
        anything). Each face is sampled every `step` units, `lift` units outside the face."""
        hidden = set()
        transparent = set(DECAL_KEYS) | {CLEAR}
        for g in self.groups():
            cubes = [c for c in g.children if isinstance(c, Cube)]
            occ = [c for c in cubes if not (set(c.faces.values()) & transparent)]
            if len(cubes) < 2 or not occ:
                continue
            R = np.array([euler_to_mat(c.rotation) if c.rotation else np.eye(3) for c in occ])
            O = np.array([c.origin for c in occ], float)
            LO = np.array([c.frm for c in occ], float) + 1e-4
            HI = np.array([c.to for c in occ], float) - 1e-4
            # world-space (bone-space) bounding boxes of the occluders, for a quick pre-filter
            corners = np.array([[(i >> k) & 1 for k in range(3)] for i in range(8)], float)
            C = LO[:, None, :] + corners[None] * (HI - LO)[:, None, :]            # (n, 8, 3)
            Cw = np.einsum("nij,nkj->nki", R, C - O[:, None, :]) + O[:, None, :]
            BLO, BHI = Cw.min(1), Cw.max(1)
            idx = {id(c): i for i, c in enumerate(occ)}
            for c in cubes:
                Rc = euler_to_mat(c.rotation) if c.rotation else np.eye(3)
                oc = np.array(c.origin, float)
                lo, hi = np.array(c.frm, float), np.array(c.to, float)
                for f, fmat in c.faces.items():
                    if fmat in transparent:
                        continue
                    ax = {"east": 0, "west": 0, "up": 1, "down": 1, "south": 2, "north": 2}[f]
                    sgn = 1 if f in ("east", "up", "south") else -1
                    u_ax, v_ax = [a for a in range(3) if a != ax]
                    du, dv = hi[u_ax] - lo[u_ax], hi[v_ax] - lo[v_ax]
                    nu, nv = int(math.ceil(du / step)) + 1, int(math.ceil(dv / step)) + 1
                    uu = lo[u_ax] + min(inset, du / 4) + np.linspace(0, 1, nu) * (du - 2 * min(inset, du / 4))
                    vv = lo[v_ax] + min(inset, dv / 4) + np.linspace(0, 1, nv) * (dv - 2 * min(inset, dv / 4))
                    P = np.zeros((nu * nv, 3))
                    P[:, u_ax] = np.repeat(uu, nv)
                    P[:, v_ax] = np.tile(vv, nu)
                    P[:, ax] = (hi[ax] if sgn > 0 else lo[ax]) + sgn * lift
                    P = (Rc @ (P - oc).T).T + oc                                     # bone space
                    plo, phi = P.min(0), P.max(0)
                    cand = np.where(np.all(BLO <= phi, 1) & np.all(BHI >= plo, 1))[0]
                    cand = cand[cand != idx.get(id(c), -1)]
                    if len(cand) == 0:
                        continue
                    # every sample point must be strictly inside at least one candidate cube
                    L = np.einsum("nji,nkj->nki", R[cand], P[None] - O[cand][:, None, :]) + O[cand][:, None, :]
                    inside = np.all((L > LO[cand][:, None, :]) & (L < HI[cand][:, None, :]), axis=2)
                    if inside.any(0).all():
                        hidden.add((c.uuid, f))
        return hidden

    def fix_coplanar(self, hidden=None):
        """resolve_coplanar() until nothing is left to move (moving faces can line some up with
        others). Called by save(); call it before deriving another model from this one so both
        start from the same geometry. Returns the number of faces moved."""
        if hidden is None:
            hidden = self.buried_faces() if self.fixed_hidden is None else self.fixed_hidden
        moved = 0
        for _ in range(40):
            n = self.resolve_coplanar(hidden)
            moved += n
            if not n:
                return moved
        raise RuntimeError(f"{self.ident}: coplanar faces still overlap after 40 passes")

    def resolve_coplanar(self, hidden, step=NUDGE, gap=0.9 * NUDGE, min_area=1e-3, reach=0.2):
        """Stop z-fighting. Where visible faces of different cubes face the same way, overlap and
        lie less than `gap` units apart, the renderer cannot reliably tell which is in front, so
        the overlap flickers between the two textures (markings included). The largest face of each
        overlapping set stays put and the others are moved out (their cube grows), each at least
        `step` units in front of the faces it overlaps, and markings in front of every surface
        within `reach`. Undersides count too: they show on hills, on slabs and in flight, and may
        end up a few hundredths of a unit below the ground.
        Returns the number of faces moved."""
        M = self.cube_matrices()
        transparent = set(DECAL_KEYS) | {CLEAR}
        recs = []                       # (cube, face, axis, sign)
        quads, normals = [], []
        bone_cubes = {}                 # bone -> [(cube, A, t, lo, hi)] of the opaque cubes in it
        for c in self.elements:
            R = euler_to_mat(c.rotation) if c.rotation else np.eye(3)
            o = np.array(c.origin, float)
            W = M[c.uuid]
            # rounded so that last-bit differences between maths libraries cannot change any
            # decision below (the build must give identical files on every machine)
            A = np.round(W[:3, :3] @ R, 9)
            t = np.round(W[:3, :3] @ (o - R @ o) + W[:3, 3], 6)
            lo, hi = np.array(c.frm, float), np.array(c.to, float)
            if not set(c.faces.values()) & transparent:
                bone_cubes.setdefault(id(W), []).append((c, A, t, lo + 1e-4, hi - 1e-4))
            for f, mat in c.faces.items():
                if mat == CLEAR or (c.uuid, f) in hidden:
                    continue
                ax = FACE_AXIS[f]
                sgn = 1 if f in ("east", "up", "south") else -1
                u, v = [a for a in range(3) if a != ax]
                q = np.zeros((4, 3))
                q[:, ax] = hi[ax] if sgn > 0 else lo[ax]
                q[:, u] = (lo[u], hi[u], hi[u], lo[u])
                q[:, v] = (lo[v], lo[v], hi[v], hi[v])
                if hi[u] - lo[u] < 1e-6 or hi[v] - lo[v] < 1e-6:
                    continue
                qw, nw = np.round(q @ A.T + t, 5), A[:, ax] * sgn
                recs.append((c, f, ax, sgn))
                quads.append(qw)
                normals.append(nw)
        if not recs:
            return 0
        Q = np.array(quads)
        N = np.array(normals)
        off = np.round(np.einsum("ij,ij->i", N, Q[:, 0]), 5)
        LO, HI = Q.min(1), Q.max(1)
        area = np.round([math.sqrt(_dot(x, x)) for x in (np.cross(q[1] - q[0], q[3] - q[0]) for q in Q)], 4)
        # decal plates (every other face clear): lettering, insignia, the black muzzle bores
        marking = np.array([CLEAR in c.faces.values() or c.faces[f] in transparent for c, f, _, _ in recs])
        nbr = [[] for _ in recs]
        for i in range(len(recs)):
            # how far each later face lies in front of face i; a surface that was moved past a
            # marking (up to `reach`) still counts as its neighbour, so the marking goes back on top
            ahead = off[i + 1:] - off[i]
            fore = np.where(marking[i] & ~marking[i + 1:], reach, gap)
            back = np.where(~marking[i] & marking[i + 1:], reach, gap)
            j = np.flatnonzero((np.einsum("ij,j->i", N[i + 1:], N[i]) > 0.9999) & (ahead < fore) & (ahead > -back)
                               & np.all(LO[i + 1:] < HI[i] + reach, 1) & np.all(HI[i + 1:] > LO[i] - reach, 1)) + i + 1
            for k in j:
                if recs[k][0] is recs[i][0]:
                    continue
                ar, poly = _overlap(Q[i], Q[k], N[i])
                if ar <= min_area:
                    continue
                # an overlap hidden under another cube of the same bone cannot flicker
                P = _poly_samples(poly, N[i]) + (max(off[i], off[k]) - off[i] + 0.02) * N[i]
                covered = np.zeros(len(P), bool)
                for c2, A2, t2, lo2, hi2 in bone_cubes.get(id(M[recs[i][0].uuid]), ()):
                    if c2 is recs[i][0] or c2 is recs[k][0]:
                        continue
                    L = np.round(np.einsum("ij,jk->ik", P - t2, A2), 5)
                    covered |= np.all((L > lo2) & (L < hi2), 1)
                    if covered.all():
                        break
                if covered.all():
                    continue
                nbr[i].append(k)
                nbr[k].append(i)
        # largest faces first (markings after every surface, so they always end up in front);
        # each face takes the lowest layer none of its overlaps already has
        layer = {}
        for i in sorted(range(len(recs)), key=lambda i: (bool(marking[i]), -float(area[i]), i)):
            if not nbr[i]:
                continue
            used = {layer[k] for k in nbr[i] if k in layer}
            r = 0
            while r in used:
                r += 1
            layer[i] = r
        # in layer order, each face goes `step` in front of every overlapping face of a lower layer
        shift = {}
        for i, r in sorted(layer.items(), key=lambda kv: (kv[1], kv[0])):
            if r == 0:
                shift[i] = 0.0
                continue
            below = [off[k] + shift[k] for k in nbr[i] if layer[k] < r]
            d = max(0.0, max(below) + step - off[i])
            shift[i] = d
        moved = 0
        for i, d in sorted(shift.items()):
            if d == 0.0:
                continue
            c, f, ax, sgn = recs[i]
            d = round(d, 4)
            if sgn > 0:
                c.to[ax] += d
            else:
                c.frm[ax] -= d
            moved += 1
        return moved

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
        if self.omit_hidden and key in self.hidden:
            return {"uv": [0, 0, 0, 0], "texture": None}
        if key in self._face_override:
            uv, rot = self._face_override[key]
            out = {"uv": [r6(v) for v in uv], "texture": 0}
            if rot:
                out["rotation"] = rot
            return out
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
            "animations": [a.to_json() for a in self.animations],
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
        if self.elements:
            from paint import paint_faces
            self.hidden = self.buried_faces() if self.fixed_hidden is None else self.fixed_hidden
            for _ in range(5):
                n = self.fix_coplanar(self.hidden)
                self.nudged += n
                if not n:
                    break
                if self.fixed_hidden is not None:
                    raise RuntimeError(f"{self.ident}: faces moved after the hidden faces were fixed")
                self.hidden = self.buried_faces()      # moved faces can uncover others
            else:
                raise RuntimeError(f"{self.ident}: hidden faces and coplanar fixes do not settle")
            pimg, self._paint_uv = paint_faces(self, self.elements, img, PALETTES[self.palette], self.seed,
                                               skip=self.hidden)
            ppath = texture_path[:-4] + "_panels.png"
            pimg.save(ppath, "PNG", optimize=True)
            pbuf = io.BytesIO()
            pimg.save(pbuf, "PNG", optimize=True)
            extra = (ppath.split("/")[-1], pimg.width, base64.b64encode(pbuf.getvalue()).decode())
        data = self.to_json(b64, texture_path.split("/")[-1], extra)
        with open(bbmodel_path, "w") as f:
            json.dump(data, f, separators=(",", ":"))
        return len(self.elements), len(self.group_names)


def _overlap_area(a, b, n):
    """Area shared by two convex coplanar quads a, b (4x3 world points) with normal n."""
    return _overlap(a, b, n)[0]


def _dot(u, v):
    """3-vector dot product in plain floating point (no BLAS: identical on every machine)."""
    return float(u[0]) * float(v[0]) + float(u[1]) * float(v[1]) + float(u[2]) * float(v[2])


def _unit(v):
    return np.array(v, float) / math.sqrt(_dot(v, v))


def _overlap(a, b, n):
    """(area, world points of the shared polygon) of two convex coplanar quads with normal n."""
    t1 = _unit(a[1] - a[0])
    t2 = np.cross(n, t1)
    P = [(_dot(p, t1), _dot(p, t2)) for p in a]
    C = [(_dot(p, t1), _dot(p, t2)) for p in b]

    def signed(poly):
        return sum(x0 * y1 - x1 * y0 for (x0, y0), (x1, y1) in zip(poly, poly[1:] + poly[:1])) / 2
    if signed(P) < 0:
        P = P[::-1]
    if signed(C) < 0:
        C = C[::-1]
    out = P
    for (cx0, cy0), (cx1, cy1) in zip(C, C[1:] + C[:1]):
        if not out:
            break
        inp, out = out, []

        def side(p):
            return (cx1 - cx0) * (p[1] - cy0) - (cy1 - cy0) * (p[0] - cx0)
        for p, q in zip(inp, inp[1:] + inp[:1]):
            sp, sq = side(p), side(q)
            if sp >= 0:
                out.append(p)
            if (sp >= 0) != (sq >= 0):
                k = sp / (sp - sq)
                out.append((p[0] + k * (q[0] - p[0]), p[1] + k * (q[1] - p[1])))
    if len(out) < 3:
        return 0.0, None
    h = _dot(a[0], n)
    return round(signed(out), 6), np.round([x * t1 + y * t2 + h * n for x, y in out], 5)


def _poly_samples(poly, n, step=0.25, inset=0.03):
    """World points spread over a convex polygon (inset from its edges)."""
    c = poly.mean(0)
    edges = np.roll(poly, -1, 0) - poly
    t1 = _unit(edges[int(np.argmax([_dot(e, e) for e in edges]))])
    t2 = np.cross(n, t1)
    P2 = np.round([(_dot(p - c, t1), _dot(p - c, t2)) for p in poly], 6)
    lo, hi = P2.min(0), P2.max(0)

    def grid(a, b):
        """a..b inset at both ends (the far end always included: a thin strip there may show)."""
        if b - a <= 2 * inset:
            return [(a + b) / 2]
        g = np.arange(a + inset, b - inset, step).tolist()
        return g + [b - inset]
    us, vs = grid(lo[0], hi[0]), grid(lo[1], hi[1])
    G = np.array([(u, v) for u in us for v in vs] + [(0.0, 0.0)])
    E = np.roll(P2, -1, 0) - P2
    orient = 1.0 if float(np.sum(P2[:, 0] * np.roll(P2[:, 1], -1) - np.roll(P2[:, 0], -1) * P2[:, 1])) >= 0 else -1.0
    inside = np.all(orient * (E[:, 0][None] * (G[:, 1][:, None] - P2[:, 1][None])
                              - E[:, 1][None] * (G[:, 0][:, None] - P2[:, 0][None])) >= -1e-9, 1)
    G = G[inside]
    return np.round(c + G[:, :1] * t1 + G[:, 1:] * t2, 5)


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
