"""
Turrets in a chunky, panel-painted style: layered boxes with faceted (22.5 deg) rounded corners,
big block mantlets, square-section barrels and boxy muzzle brakes.
"""
import math

from parts import seat

T225 = math.tan(math.radians(22.5))
C225 = math.cos(math.radians(22.5))


def rbox(m, g, name, cx, zf, zr, wx, y0, y1, rf, rr, mat="paint"):
    """Horizontal layer, x-width wx, from z=zf (front) to z=zr (rear), with front/rear corner radii
    rf/rr. Corners are 16-gon facets (octagons rotated 22.5 deg). Top/bottom faces are painted
    without outlines so overlapping pieces read as one cast surface."""
    h = y1 - y0
    cy = (y0 + y1) / 2
    hw = wx / 2
    eps = 0.012
    k = 0
    pieces = []

    def piece(center, size, rot=None, lower=0.0):
        nonlocal k
        c = m.boxc(g, name, (center[0], cy - lower / 2, center[2]), (size[0], h - lower, size[2]), mat, rot=rot)
        m.flat_tops.add(c.uuid)
        pieces.append(c)
        k += 1

    # cross: full width between the corner circles, plus front and rear strips
    piece((cx, cy, (zf + rf + zr - rr) / 2), (wx, h, (zr - rr) - (zf + rf)))
    if rf > 0:
        piece((cx, cy, zf + rf / 2), (wx - 2 * rf, h, rf), lower=eps)
    if rr > 0:
        piece((cx, cy, zr - rr / 2), (wx - 2 * rr, h, rr), lower=eps)
    for r, zc in ((rf, zf + rf), (rr, zr - rr)):
        if r <= 0:
            continue
        a = r * C225              # apothem so the octagon's vertices touch the flat sides exactly
        for sx in (-1, 1):
            c = (cx + sx * (hw - r), cy, zc)
            for j, ang in enumerate((22.5, 67.5)):
                piece(c, (2 * a, h, 2 * a * T225), rot=(0, ang, 0), lower=eps * (2 + j))
                piece(c, (2 * a * T225, h, 2 * a), rot=(0, ang, 0), lower=eps * (4 + j))
    return pieces


def sq_barrel(m, g, segs, y, z0, x=0.0, mat="steel"):
    """Square-section barrel running from z0 towards -Z. segs: (length, size[, mat])."""
    z = z0
    for s in segs:
        L, D = s[0], s[1]
        mt = s[2] if len(s) > 2 else mat
        m.box(g, "barrel", (x - D / 2, y - D / 2, z - L), (x + D / 2, y + D / 2, z), mt)
        z -= L
    return z


def sq_brake(m, g, x, y, z, D, L, mat="steel"):
    """Boxy double-baffle muzzle brake (z = rear end)."""
    a = L * 0.3
    m.box(g, "muzzle_brake", (x - D / 2, y - D / 2, z - a), (x + D / 2, y + D / 2, z), mat)
    m.box(g, "muzzle_brake", (x - D * 0.32, y - D * 0.32, z - L + a), (x + D * 0.32, y + D * 0.32, z - a), "steel")
    m.box(g, "muzzle_brake", (x - D * 0.52, y - D * 0.2, z - L + a), (x + D * 0.52, y + D * 0.2, z - a), mat)
    m.box(g, "muzzle_brake", (x - D / 2, y - D / 2, z - L), (x + D / 2, y + D / 2, z - L + a), mat)
    return z - L


def muzzle(m, g, x, y, z, D):
    m.decal(g, "bore", (x, y, z), (D * 0.8, D * 0.8), "north", "bore")


def cupola(m, g, cx, cz, y0, d, mat="paint", hatch_name="hatch_commander"):
    """Low cupola: base ring, vision-block band, top ring and a hinged hatch bone."""
    r = d * 0.3
    rbox(m, g, "cupola", cx, cz - d / 2, cz + d / 2, d, y0, y0 + 1.6, r, r, mat)
    rbox(m, g, "cupola_vision", cx, cz - d / 2 + 0.3, cz + d / 2 - 0.3, d - 0.6, y0 + 1.6, y0 + 2.6, r, r, "vision")
    rbox(m, g, "cupola_top", cx, cz - d / 2, cz + d / 2, d, y0 + 2.6, y0 + 3.4, r, r, mat)
    hat = m.group(hatch_name, (cx, y0 + 3.4, cz + d * 0.34), g)
    hd = d * 0.66
    m.box(hat, "hatch", (cx - hd / 2, y0 + 3.4, cz - hd / 2), (cx + hd / 2, y0 + 4.0, cz + hd / 2), mat,
          faces={"up": "hatch"})
    m.box(hat, "hatch_handle", (cx - 1.0, y0 + 4.0, cz - 0.4), (cx + 1.0, y0 + 4.4, cz + 0.4), "steel")
    return y0 + 4.4


def periscope(m, g, x, y, z):
    m.box(g, "periscope", (x - 1.4, y, z - 0.8), (x + 1.4, y + 1.4, z + 0.8), "steel", faces={"north": "glass"})
    m.box(g, "periscope_guard", (x - 1.9, y, z - 1.7), (x + 1.9, y + 1.8, z - 1.2), "paint")


# =========================================================================================
def turret_sherman(m, root):
    tz, TB, R = -5.0, 30.0, 41.8
    tur = m.group("turret", (0, TB, tz), root)
    zf, zr = tz - 15.0, tz + 17.0
    m.box(tur, "turret_ring", (-13.4, TB, tz - 13.4), (13.4, TB + 0.5, tz + 13.4), "paint_dk")
    rbox(m, tur, "turret_lower", 0, zf, zr, 27.6, TB + 0.5, 34.8, 5.0, 7.5)
    rbox(m, tur, "turret_upper", 0, zf + 0.6, zr - 0.4, 26.4, 34.8, 39.2, 5.5, 8.0)
    rbox(m, tur, "turret_top", 0, zf + 2.6, zr - 2.4, 22.8, 39.2, R, 4.5, 6.5)
    m.box(tur, "turret_roof", (-9.0, R, tz - 8.5), (9.0, R + 0.4, tz + 10.5), "paint")
    # fixed rotor shield in the turret front
    m.box(tur, "rotor_shield", (-9.2, 31.6, zf - 1.8), (9.2, 40.6, zf + 0.6), "paint")
    m.box(tur, "cheek_applique", (10.4, 31.4, zf + 1.0), (14.2, 38.6, zf + 9.0), "paint_lt")
    m.box(tur, "pistol_port", (-13.8, 35.0, tz + 3.4), (-13.2, 37.4, tz + 5.8), "paint", faces={"west": "hatch"})
    for x, z in ((-11.4, tz - 1.0), (11.4, tz - 1.0)):
        m.box(tur, "lifting_ring", (x - 0.6, R - 1.2, z - 0.6), (x + 0.6, R + 1.2, z + 0.6), "steel")
    # rear lifting ring on the top of the turret bustle
    m.box(tur, "lifting_ring", (-0.6, 38.6, zr - 2.2), (0.6, 41.0, zr - 1.0), "steel")
    periscope(m, tur, -6.5, R + 0.4, tz - 5.0)
    periscope(m, tur, 3.2, R + 0.4, tz - 6.0)
    m.box(tur, "ventilator", (-0.8, R + 0.4, tz + 8.4), (1.8, R + 1.6, tz + 11.0), "paint_dk")
    m.box(tur, "aerial_base", (-2.0, 39.0, zr - 0.8), (0.0, R, zr + 0.8), "steel")
    m.box(tur, "aerial", (-1.2, R, zr + 0.4), (-0.8, 64.0, zr + 0.8), "steel")
    # commander's cupola (right rear) and loader's hatch (left)
    cx, cz = 6.2, tz + 8.0
    top = cupola(m, tur, cx, cz, R + 0.4, 9.6)
    lh = m.group("hatch_loader", (-6.0, R + 0.4, tz + 10.5), tur)
    m.box(lh, "hatch", (-9.4, R + 0.4, tz + 2.6), (-2.6, R + 1.0, tz + 10.5), "paint", faces={"up": "hatch"})
    for s, face in ((-1, "west"), (1, "east")):
        # on the flat side of the upper turret band, ahead of the pistol port
        m.decal(tur, "star_turret", (s * 13.2, 37.0, tz - 3.0), (4.2, 4.2), face, "decal_b")
    # .50 cal on the cupola
    ay = top - 0.8
    aa = m.group("mg_aa", (cx, ay, cz), tur)
    m.box(aa, "mg_post", (cx - 0.5, ay, cz + 3.9), (cx + 0.5, ay + 3.2, cz + 4.9), "steel")
    m.box(aa, "mg_cradle", (cx - 0.8, ay + 2.8, cz + 0.5), (cx + 0.8, ay + 3.6, cz + 5.5), "steel")
    m.box(aa, "mg_receiver", (cx - 1.0, ay + 3.6, cz + 0.5), (cx + 1.0, ay + 5.4, cz + 7.0), "steel")
    m.box(aa, "mg_barrel", (cx - 0.4, ay + 4.1, cz - 15.0), (cx + 0.4, ay + 4.9, cz + 0.5), "steel")
    m.box(aa, "mg_jacket", (cx - 0.6, ay + 3.9, cz - 3.5), (cx + 0.6, ay + 5.1, cz + 0.5), "steel")
    m.box(aa, "mg_ammo_box", (cx - 3.0, ay + 2.6, cz + 1.5), (cx - 1.0, ay + 5.0, cz + 5.0), "paint_dk")
    # gun: 75 mm M3 in the M34A1 mount
    gy, mf = 36.2, zf - 1.8
    gun = m.group("gun", (0, gy, zf + 2.0), tur)
    m.box(gun, "mantlet", (-10.2, 32.2, mf - 3.4), (10.2, 40.2, mf), "paint")
    m.box(gun, "mantlet_cheek", (-11.4, 33.2, mf - 3.0), (11.4, 39.2, mf - 0.4), "paint")
    m.box(gun, "mantlet_face", (-8.6, 33.0, mf - 4.0), (8.6, 39.4, mf - 3.4), "paint")
    m.box(gun, "sight_port", (-7.0, 38.0, mf - 4.2), (-5.2, 39.0, mf - 3.9), "glass")
    m.box(gun, "coax_mg", (4.6, 35.4, mf - 7.6), (5.4, 36.2, mf - 4.0), "steel")
    brl = m.group("barrel", (0, gy, mf - 4.0), gun)
    z = sq_barrel(m, brl, [(2.6, 4.6, "paint"), (13.0, 3.0), (18.0, 2.7), (2.0, 3.3)], gy, mf - 4.0)
    muzzle(m, brl, 0, gy, z, 2.7)
    seat(m, tur, "seat_commander", (cx, 34.0, cz))
    seat(m, tur, "seat_gunner", (5.0, 32.0, tz - 4.0))
    seat(m, tur, "seat_loader", (-6.0, 32.0, tz + 4.0))
    return tur


# =========================================================================================
def turret_panzer4(m, root):
    tz, TB = -11.0, 28.2
    tur = m.group("turret", (0, TB, tz), root)
    TF, TR = -26.5, 4.5
    m.box(tur, "turret_ring", (-12.0, TB, tz - 12.0), (12.0, TB + 0.5, tz + 12.0), "paint_dk")
    m.box(tur, "turret_core", (-11.0, TB, TF), (11.0, 39.2, TR), "camo")
    m.box(tur, "turret_lower_band", (-13.2, TB, TF + 4.0), (13.2, 31.0, TR), "camo")
    for s in (-1, 1):
        m.slab_xy(tur, "turret_side", (s * 13.5, TB), (s * 11.0, 39.2), TF + 4.0, TR, 1.0, "camo", inside=(0, 33))
        m.slab_xz(tur, "turret_front_corner", (s * 11.0, TF), (s * 13.4, TF + 4.0), TB, 39.2, 1.0, "camo")
        m.box(tur, "vision_port", (s * 10.8, 33.4, TF - 0.6), (s * 8.2, 35.0, TF), "steel", faces={"north": "vision"})
        m.box(tur, "side_hatch", (s * 12.3 - 0.5, 30.8, -12.0 + tz + 4), (s * 12.3 + 0.5, 37.0, -5.0 + tz + 4), "camo",
              rot=(0, 0, s * 13.0), faces={("east" if s > 0 else "west"): "hatch"})
    m.box(tur, "turret_roof", (-11.0, 39.2, TF), (11.0, 39.8, TR), "camo")
    m.box(tur, "roof_plate", (-8.0, 39.8, TF + 2.0), (8.0, 40.1, TF + 12.0), "paint")
    m.box(tur, "fan_housing", (2.4, 39.8, TF + 5.4), (5.6, 41.0, TF + 8.6), "paint_dk")
    m.box(tur, "rear_hatch_line", (-6.0, 30.0, TR), (6.0, 37.0, TR + 0.3), "paint_dk")
    m.box(tur, "stowage_bin", (-9.8, 30.2, TR + 0.3), (9.8, 37.4, TR + 7.6), "camo")
    m.box(tur, "stowage_bin_lid", (-10.2, 37.4, TR + 0.1), (10.2, 38.0, TR + 7.9), "paint")
    m.box(tur, "stowage_bin_latch", (-1.0, 35.6, TR + 7.6), (1.0, 36.6, TR + 8.0), "steel")
    cupola(m, tur, 0.0, TR - 2.0, 39.8, 10.0, "camo")
    # mantlet and gun (7.5 cm KwK 40 L/48)
    gy = 33.4
    gun = m.group("gun", (0, gy, TF + 2.0), tur)
    m.box(gun, "mantlet", (-7.2, 30.0, TF - 2.2), (7.2, 36.8, TF), "camo")
    m.box(gun, "mantlet_cover", (-4.8, 30.6, TF - 3.6), (4.8, 36.2, TF - 2.2), "paint")
    m.box(gun, "coax_mg", (-5.4, 32.6, TF - 4.4), (-4.6, 33.4, TF - 2.2), "steel")
    m.box(gun, "sight_port", (-4.0, 34.6, TF - 3.8), (-2.6, 35.6, TF - 3.5), "glass")
    brl = m.group("barrel", (0, gy, TF - 3.6), gun)
    z = sq_barrel(m, brl, [(4.0, 3.8, "camo"), (2.0, 3.0), (16.0, 2.6), (19.0, 2.3)], gy, TF - 3.6)
    z = sq_brake(m, brl, 0, gy, z, 4.0, 4.6)
    muzzle(m, brl, 0, gy, z, 2.3)
    # turret Schurzen
    tsk = m.group("turret_skirts", (0, 33.0, tz), tur)
    for s in (-1, 1):
        m.box(tsk, "turret_skirt", (s * 17.0 - 0.3, 27.6, TF + 6.0), (s * 17.0 + 0.3, 38.6, TR + 6.0), "camo")
        m.slab_xz(tsk, "turret_skirt_front", (s * 17.0, TF + 6.0), (s * 14.0, TF + 2.0), 27.6, 38.6, 0.6, "camo")
        m.slab_xz(tsk, "turret_skirt_corner", (s * 17.0, TR + 6.0), (s * 13.0, TR + 10.5), 27.6, 38.6, 0.6, "camo")
        m.box(tsk, "turret_skirt_door", (s * 17.3 - 0.15, 29.0, tz - 6.0), (s * 17.3 + 0.15, 37.4, tz + 2.0),
              "camo", faces={("east" if s > 0 else "west"): "hatch"})
        for z_ in (TF + 9.0, TR + 1.0):
            m.box(tsk, "turret_skirt_arm", (s * 11.6, 37.0, z_ - 0.4), (s * 17.0, 37.8, z_ + 0.4), "steel")
    m.box(tsk, "turret_skirt_rear", (-13.0, 27.6, TR + 10.2), (13.0, 38.6, TR + 10.8), "camo")
    seat(m, tur, "seat_commander", (0, 32.0, TR - 2.0))
    seat(m, tur, "seat_gunner", (-6.0, 30.0, tz - 4.0))
    seat(m, tur, "seat_loader", (6.0, 30.0, tz))
    return tur


# =========================================================================================
def turret_tiger(m, root):
    tz, TB, R = -6.0, 30.6, 43.2
    tur = m.group("turret", (0, TB, tz), root)
    zf, zr = tz - 18.0, tz + 22.0
    m.box(tur, "turret_ring", (-15.0, TB, tz - 15.0), (15.0, TB + 0.5, tz + 15.0), "paint_dk")
    rbox(m, tur, "turret_wall", 0, zf, zr, 34.0, TB + 0.5, R, 2.5, 12.0, "camo")
    m.box(tur, "turret_front", (-15.6, TB + 0.5, zf - 1.4), (15.6, R, zf + 2.0), "camo")
    m.box(tur, "turret_roof", (-14.4, R, zf + 0.6), (14.4, R + 0.6, zr - 6.0), "camo")
    m.box(tur, "roof_rear", (-9.0, R, zr - 6.0), (9.0, R + 0.6, zr - 2.0), "camo")
    cx, cz = -8.6, tz + 8.0
    cupola(m, tur, cx, cz, R + 0.6, 11.0, "camo")
    lh = m.group("hatch_loader", (8.0, R + 0.6, tz - 2.0), tur)
    m.box(lh, "hatch", (4.6, R + 0.6, tz - 9.4), (11.4, R + 1.2, tz - 2.6), "camo", faces={"up": "hatch"})
    m.box(tur, "ventilator", (-1.4, R + 0.6, tz - 2.4), (1.4, R + 1.8, tz + 0.4), "paint_dk")
    for s in (-1, 1):
        for k in range(3):  # NbK smoke dischargers on the front corners
            zc = zf + 3.6 + k * 2.4
            m.box(tur, "smoke_discharger", (s * 15.0 - 0.7, R - 3.4, zc - 0.7), (s * 15.0 + 0.7, R + 0.6, zc + 0.7),
                  "paint_dk", rot=(0, 0, s * (18 + k * 10)), origin=(s * 15.0, R - 3.4, zc))
        for k in range(3):  # spare track links on the turret sides
            m.box(tur, "spare_link", (s * 17.0 - 0.45, 33.0 + k * 2.6, tz - 12.5), (s * 17.0 + 0.45, 35.4 + k * 2.6, tz - 1.0),
                  "track")
        m.box(tur, "pistol_port", (s * 17.0 - 0.3, 34.0, tz + 12.0), (s * 17.0 + 0.3, 36.4, tz + 14.4), "steel")
    # the bin's flat front sits against the middle of the rounded turret rear
    rbox(m, tur, "stowage_bin", 0, zr - 0.2, zr + 7.4, 28.0, 33.6, 41.4, 0.0, 2.6, "camo")
    m.box(tur, "stowage_bin_lid", (-12.8, 41.4, zr - 0.4), (12.8, 42.0, zr + 7.6), "paint")
    # gun: 8.8 cm KwK 36 L/56 in the Walzenblende mantlet
    gy = 37.4
    gun = m.group("gun", (0, gy, zf + 1.0), tur)
    TF = zf - 1.4
    m.box(gun, "mantlet", (-13.6, 32.4, TF - 3.6), (13.6, 42.4, TF), "camo")
    m.box(gun, "mantlet_lip", (-14.0, 31.8, TF - 1.2), (14.0, 43.0, TF), "paint")
    m.box(gun, "mantlet_face", (-11.8, 33.4, TF - 4.4), (11.8, 41.4, TF - 3.6), "camo")
    m.box(gun, "gun_collar", (-4.4, 33.2, TF - 6.8), (4.4, 41.6, TF - 4.4), "camo")
    m.box(gun, "sight_port", (-8.4, 38.8, TF - 4.6), (-6.6, 40.4, TF - 4.3), "glass")
    m.box(gun, "sight_port", (-10.8, 38.8, TF - 4.6), (-9.0, 40.4, TF - 4.3), "glass")
    m.box(gun, "coax_mg_port", (6.4, 36.6, TF - 4.6), (7.6, 37.8, TF - 4.3), "steel")
    brl = m.group("barrel", (0, gy, TF - 6.8), gun)
    z = sq_barrel(m, brl, [(3.0, 5.2, "camo"), (17.0, 3.8, "camo"), (18.0, 3.4, "camo"), (15.0, 3.0, "camo")],
                  gy, TF - 6.8)
    z = sq_brake(m, brl, 0, gy, z, 5.2, 6.2)
    muzzle(m, brl, 0, gy, z, 3.0)
    seat(m, tur, "seat_commander", (cx, 36.0, cz))
    seat(m, tur, "seat_gunner", (-7.0, 33.0, tz - 6.0))
    seat(m, tur, "seat_loader", (8.0, 33.0, tz))
    return tur


# =========================================================================================
def turret_t34_85(m, root):
    tz, TB, R = -10.0, 25.6, 36.4
    tur = m.group("turret", (0, TB, tz), root)
    zf, zr = tz - 16.5, tz + 20.5
    m.box(tur, "turret_ring", (-14.0, TB, tz - 14.0), (14.0, TB + 0.5, tz + 14.0), "paint_dk")
    rbox(m, tur, "turret_lower", 0, zf + 0.4, zr - 1.2, 31.0, TB + 0.5, 29.6, 6.0, 8.0)
    rbox(m, tur, "turret_middle", 0, zf, zr, 30.2, 29.6, 33.6, 7.0, 9.5)
    rbox(m, tur, "turret_upper", 0, zf + 2.4, zr - 2.0, 26.0, 33.6, R, 7.0, 8.5)
    m.box(tur, "turret_roof", (-10.6, R, zf + 6.0), (10.6, R + 0.4, zr - 5.0), "paint")
    m.box(tur, "gun_embrasure", (-9.0, 27.0, zf - 0.6), (9.0, 35.0, zf + 2.0), "paint")
    cx, cz = -6.8, tz + 7.0
    cupola(m, tur, cx, cz, R + 0.4, 10.4)
    lh = m.group("hatch_loader", (6.5, R + 0.4, cz + 3.0), tur)
    m.box(lh, "hatch", (3.6, R + 0.4, cz - 3.0), (9.4, R + 1.0, cz + 3.0), "paint_lt", faces={"up": "hatch"})
    for x in (-2.0, 3.0):
        m.box(tur, "ventilator_dome", (x - 1.6, R + 0.4, zr - 5.6), (x + 1.6, R + 1.8, zr - 2.4), "paint_dk")
    periscope(m, tur, 6.5, R + 0.4, tz - 7.0)
    for s in (-1, 1):
        m.box(tur, "lifting_hook", (s * 12.6 - 0.5, 33.6, tz - 6.0), (s * 12.6 + 0.5, 35.4, tz - 4.0), "steel")
        m.box(tur, "turret_grab_rail", (s * 15.85 - 0.3, 27.4, tz - 4.0), (s * 15.85 + 0.3, 28.0, tz + 9.0), "steel")
        m.box(tur, "vision_slit", (s * 15.1 - 0.3, 31.0, tz - 8.4), (s * 15.1 + 0.3, 32.2, tz - 5.6), "steel",
              faces={("east" if s > 0 else "west"): "vision"})
    # gun: 85 mm ZiS-S-53
    gy, TF = 31.0, zf - 0.6
    gun = m.group("gun", (0, gy, TF + 2.0), tur)
    m.box(gun, "mantlet", (-7.6, 27.2, TF - 4.0), (7.6, 34.8, TF), "paint")
    m.box(gun, "mantlet_cheek", (-8.8, 28.2, TF - 3.4), (8.8, 33.8, TF - 0.6), "paint")
    m.box(gun, "gun_collar", (-3.6, 28.2, TF - 6.8), (3.6, 33.8, TF - 4.0), "paint")
    m.box(gun, "coax_mg", (4.6, 30.0, TF - 6.2), (5.4, 30.8, TF - 4.0), "steel")
    m.box(gun, "sight_port", (-6.0, 32.2, TF - 4.2), (-4.4, 33.4, TF - 3.9), "glass")
    brl = m.group("barrel", (0, gy, TF - 6.8), gun)
    z = sq_barrel(m, brl, [(3.0, 4.2, "paint"), (10.0, 3.1), (20.0, 2.8), (18.0, 2.6), (1.8, 3.1)], gy, TF - 6.8)
    muzzle(m, brl, 0, gy, z, 2.6)
    seat(m, tur, "seat_commander", (cx, 30.0, cz))
    seat(m, tur, "seat_gunner", (-6.0, 28.0, tz - 5.0))
    seat(m, tur, "seat_loader", (6.0, 28.0, tz))
    return tur
