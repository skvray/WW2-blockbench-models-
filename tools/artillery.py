"""WW2 artillery models (in firing position). 16 units = 1 m, muzzle points north (-Z)."""
import math

import animations
from bbgen import Model
from parts import SIDES, road_wheel, barrel, muzzle_brake, muzzle_face, seat


def gun_wheel(m, parent, name, y, D, xa, xb, s, tyre="rubber", disc="paint"):
    g = road_wheel(m, parent, name, 0.0, y, D, xa, xb, s, tire=tyre, disc=disc, hub="paint_dk")
    return g


def split_trail(m, root, side, s, hinge, end, w0, h0, w1, h1, mat="paint", tubular=False, spade_w=6.0):
    """A trail leg as its own bone (pivot at the hinge) so it can be folded / animated."""
    g = m.group(f"trail_{side}", hinge, root)
    hx, hy, hz = hinge
    ex, ey, ez = end
    if not tubular:
        # lift the end until the sloping box beam (half height h1 / 2, 0.3 overrun) clears the ground
        run = math.dist((hx, hz), (ex, ez)) / 2
        fall = (hy - ey) / 2
        L = math.hypot(run, fall)
        low = ey - (h1 / 2) * run / L - 0.3 * fall / L
        if low < 0.05:
            ey += 0.05 - low
            end = (ex, ey, ez)
    mid = ((hx + ex) / 2, (hy + ey) / 2, (hz + ez) / 2)
    if tubular:
        m.tube(g, "trail_tube", hinge, end, w0, mat)
    else:
        m.beam(g, "trail_beam", hinge, mid, w0, h0, mat, extend=0.3)
        m.beam(g, "trail_beam", mid, end, w1, h1, mat, extend=0.3)
    # spade (dug into the ground) and end fittings
    m.beam(g, "spade", (ex, ey + 2.6, ez - 0.4), (ex, ey - 2.4, ez + 1.6), spade_w, 0.6, "steel")
    m.beam(g, "spade_brace", (ex, ey + 1.0, ez - 3.0), (ex, ey + 2.2, ez + 0.4), 1.0, 1.0, "steel")
    m.boxc(g, "trail_end_cap", (ex, ey + 1.2, ez - 1.0), (w1 + 0.6, 1.6, 2.4), "paint_dk")
    d = ((ex - hx), (ez - hz))
    L = (d[0] ** 2 + d[1] ** 2) ** 0.5
    ux, uz = d[0] / L, d[1] / L
    for t in (0.62, 0.8):  # lifting handles on the outside of the trail
        px, py, pz = hx + (ex - hx) * t, hy + (ey - hy) * t, hz + (ez - hz) * t
        nx, nz = uz * s, -ux * s
        m.beam(g, "handle", (px + nx * (w1 / 2), py + 0.5, pz + nz * (w1 / 2)),
               (px + nx * (w1 / 2 + 1.6), py + 0.5, pz + nz * (w1 / 2 + 1.6)), 0.5, 0.5, "steel")
    return g


# =========================================================================================
# 8.8 cm Flak 36 on Kreuzlafette 36 (emplaced, outriggers lowered), Germany
# =========================================================================================
def build_flak36():
    m = Model("flak_36_88mm", "8.8 cm Flak 36", "de_dunkelgelb", seed=51,
              decals={"decal_a": "white_band"})
    root = m.group("flak36", (0, 0, 0))
    plat = m.group("platform", (0, 0, 0), root)
    # cruciform platform
    m.box(plat, "longitudinal_beam", (-4.6, 2.6, -40.0), (4.6, 8.2, 40.0), "camo")
    m.box(plat, "longitudinal_top", (-5.0, 8.2, -36.0), (5.0, 8.8, 36.0), "paint")
    for z in (-40.0, 40.0):
        m.box(plat, "towing_fitting", (-2.4, 3.6, z - 1.5 if z < 0 else z), (2.4, 7.0, z if z < 0 else z + 1.5), "paint_dk")
    arms = {}
    for side, s in SIDES:
        arm = arms[s] = m.group(f"outrigger_{side}", (s * 5.0, 6.0, 0.0), plat)
        m.box(arm, "outrigger", (s * 4.6, 2.0, -4.0), (s * 42.0, 6.4, 4.0), "camo")
        m.box(arm, "outrigger_hinge", (s * 4.6, 5.0, -5.0), (s * 7.0, 7.6, 5.0), "steel")
    # levelling jacks: the side ones belong to the outriggers so they fold up with them
    for (x, z) in ((-40.0, 0.0), (40.0, 0.0), (0.0, -37.5), (0.0, 37.5)):
        g = arms[1 if x > 0 else -1] if x else plat
        m.disc(g, "levelling_foot", (x, 0.8, z), 6.6, 1.6, "y", "steel")
        m.disc(g, "levelling_screw", (x, 4.4, z), 1.8, 6.0, "y", "steel_lt", q=2)
        top = 8.2 if x == 0 else 7.4          # top of the longitudinal beam / of the screw
        m.disc(g, "levelling_crank", (x, top + 0.8, z), 1.2, 1.6, "y", "steel", q=1)
        m.box(g, "levelling_crank_arm", (x - 1.6, top + 1.2, z - 0.3), (x + 1.6, top + 1.8, z + 0.3), "steel")
    m.disc(plat, "pedestal", (0.0, 10.6, 0.0), 22.0, 4.0, "y", "camo")
    m.disc(plat, "pedestal_ring", (0.0, 12.9, 0.0), 22.6, 0.6, "y", "steel")
    m.box(plat, "step", (-6.0, 8.8, 14.0), (6.0, 9.4, 22.0), "steel", faces={"up": "grille"})

    # rotating top carriage
    car = m.group("carriage", (0, 13.2, 0), root)
    m.disc(car, "turntable", (0, 13.9, 0), 20.0, 1.4, "y", "paint_dk")
    for s in (-1, 1):
        m.box(car, "side_plate", (s * 5.0, 14.6, -8.0), (s * 7.0, 25.6, 8.0), "camo")
        m.slab_yz(car, "side_plate_top", (25.6, -6.0), (25.6, 6.0), s * 5.0, s * 7.0, 2.0, "camo")
        m.disc(car, "trunnion_boss", (s * 6.6, 28.0, 0.0), 6.4, 2.8, "x", "paint")
        m.tube(car, "equilibrator", (s * 9.2, 15.4, -9.6), (s * 9.2, 31.0, -4.6), 3.2, "paint")
        m.tube(car, "equilibrator_rod", (s * 9.2, 31.0, -4.6), (s * 8.0, 33.6, -3.6), 1.2, "steel_lt", q=2)
    # shield with barrel slot and angled wings
    sh = m.group("shield", (0, 16.0, -15.7), car)
    m.box(sh, "shield", (-17.0, 16.0, -16.0), (17.0, 24.6, -15.4), "camo")
    m.box(sh, "shield", (-17.0, 24.6, -16.0), (-3.6, 36.0, -15.4), "camo")
    m.box(sh, "shield", (3.6, 24.6, -16.0), (17.0, 36.0, -15.4), "camo")
    for s in (-1, 1):
        m.slab_xz(sh, "shield_wing", (s * 17.0, -15.7), (s * 22.6, -10.6), 16.0, 33.6, 0.6, "camo")
        m.box(sh, "shield_strut", (s * 7.0 - 0.4, 16.0, -15.4), (s * 7.0 + 0.4, 17.0, -8.0), "steel")
        m.box(sh, "shield_strut", (s * 12.0 - 0.4, 26.0, -15.4), (s * 12.0 + 0.4, 26.8, -6.0), "steel")
    m.box(sh, "sight_window", (-9.0, 30.0, -16.1), (-6.6, 31.8, -15.9), "glass")
    # crew positions: layers' seats and handwheels
    for s, nm in ((-1, "traverse"), (1, "elevation")):
        m.box(car, f"seat_{nm}_pan", (s * 13.0 - 2.0, 18.4, 2.0), (s * 13.0 + 2.0, 19.0, 6.0), "steel")
        m.beam(car, "seat_post", (s * 7.0, 15.0, 4.0), (s * 13.0, 18.4, 4.0), 1.0, 1.0, "steel")
        m.disc(car, f"handwheel_{nm}", (s * 9.4, 23.4, -2.0), 4.6, 0.6, "x", "steel", q=4)
        m.box(car, "handwheel_handle", (s * 9.7, 25.2, -2.3), (s * 10.9, 25.8, -1.7), "wood")
        m.box(car, "gearbox", (s * 7.0, 20.0, -4.0), (s * 9.0, 25.0, 1.0), "paint_dk")
    m.box(car, "fuze_setter", (7.0, 15.0, 7.0), (12.0, 21.0, 12.0), "paint")
    m.box(car, "fuze_setter_top", (7.6, 21.0, 7.6), (11.4, 22.0, 11.4), "steel")
    seat(m, car, "seat_gunner_traverse", (-13.0, 19.0, 4.0))
    seat(m, car, "seat_gunner_elevation", (13.0, 19.0, 4.0))
    seat(m, root, "seat_loader", (0.0, 9.0, 24.0))

    # gun: cradle, recuperator, breech, barrel
    gy = 28.0
    gun = m.group("gun", (0, gy, 0.0), car)
    m.box(gun, "cradle", (-4.2, 25.4, -14.0), (4.2, 30.4, 6.0), "camo")
    for s in (-1, 1):  # trunnion pins carry the cradle in the side plates' bosses
        m.disc(gun, "trunnion_pin", (s * 4.8, gy, 0.0), 2.4, 1.4, "x", "steel", q=2)
    m.tube(gun, "recuperator", (0, 32.2, -16.0), (0, 32.2, 4.0), 3.2, "paint")
    m.tube(gun, "recoil_brake", (0, 24.2, -12.0), (0, 24.2, 4.0), 2.6, "paint")
    m.box(gun, "breech_ring", (-4.4, 24.6, 6.0), (4.4, 31.4, 14.0), "paint_dk")
    m.box(gun, "breech_block", (-3.0, 25.4, 14.0), (3.0, 30.4, 15.2), "steel")
    m.box(gun, "loading_tray", (-2.6, 25.8, 14.0), (2.6, 26.6, 24.0), "steel")
    m.box(gun, "rammer_housing", (3.0, 26.0, 14.0), (5.2, 29.4, 24.0), "paint")
    brl = m.group("barrel", (0, gy, -14.0), gun)
    z = barrel(m, brl, [(3.0, 5.2, "camo"), (20.0, 3.7, "camo"), (18.0, 3.3, "camo"), (8.5, 3.0, "camo"),
                        (1.5, 3.5, "camo")], gy, z0=-14.0)
    muzzle_face(m, brl, 0, gy, z, 3.0)
    for k in range(5):  # kill rings
        m.disc(brl, "kill_ring", (0, gy, -44.0 - k * 1.3), 3.38, 0.5, "z", "white", q=4)
    animations.flak(m, depression=3, elevation=85, recoil=12)
    return m


# =========================================================================================
# 7.5 cm Pak 40 anti-tank gun, Germany
# =========================================================================================
def build_pak40():
    m = Model("pak_40_75mm", "7.5 cm Pak 40", "de_dunkelgelb", seed=52, decals={})
    root = m.group("pak40", (0, 0, 0))
    ax = m.group("axle", (0, 6.5, 0), root)
    WD = 13.0
    m.box(ax, "axle_beam", (-13.0, 5.4, -1.2), (13.0, 7.6, 1.2), "paint_dk")
    for side, s in SIDES:
        gun_wheel(m, ax, f"wheel_{side}", WD / 2, WD, 13.0, 16.0, s, disc="camo")
        m.box(ax, "spring_arm", (s * 10.0, 5.6, -1.6), (s * 13.0, 8.4, 4.0), "paint")
    # trails spread to ~65 degrees
    for side, s in SIDES:
        split_trail(m, root, side, s, (s * 3.2, 6.8, 3.0), (s * 29.0, 1.4, 46.0), 3.4, 3.8, 2.8, 3.0, "camo")
    m.box(root, "trail_hinge", (-4.6, 5.0, 1.0), (4.6, 8.4, 5.0), "paint")

    car = m.group("carriage", (0, 8.0, 0), root)
    m.box(car, "upper_carriage", (-3.6, 7.4, -6.0), (3.6, 11.0, 6.0), "camo")
    m.disc(car, "trunnion_boss", (-3.4, 12.6, -1.0), 3.6, 1.4, "x", "paint")
    m.disc(car, "trunnion_boss", (3.4, 12.6, -1.0), 3.6, 1.4, "x", "paint")
    # spaced double shield (rear and front plates) sloped back
    sh = m.group("shield", (0, 7.4, -8.6), car)
    for zoff, mat, t in ((0.0, "camo", 0.5), (-1.6, "camo", 0.4)):
        def plate(x0, x1, y0, y1):
            m.slab_yz(sh, "shield_plate", (y0, -9.6 + zoff + (y0 - 7.4) * 0.18), (y1, -9.6 + zoff + (y1 - 7.4) * 0.18),
                      x0, x1, t, mat)
        plate(-4.4, 4.4, 7.4, 10.4)
        plate(-4.4, -2.6, 10.4, 15.2)
        plate(2.6, 4.4, 10.4, 15.2)
        plate(-4.4, 4.4, 15.2, 19.6)
        for s in (-1, 1):
            plate(s * 4.4, s * 11.0, 7.4, 18.2)
            plate(s * 11.0, s * 14.4, 7.4, 16.4)
    for s in (-1, 1):
        m.box(sh, "shield_spacer", (s * 8.0 - 0.3, 16.6, -9.6), (s * 8.0 + 0.3, 17.2, -7.4), "steel")
        m.box(sh, "shield_brace", (s * 6.0 - 0.3, 8.0, -8.6), (s * 6.0 + 0.3, 8.8, -3.0), "steel")
    m.slab_yz(sh, "lower_apron", (7.4, -9.0), (2.2, -9.8), -12.0, 12.0, 0.5, "camo")
    m.box(sh, "sight_aperture", (-7.6, 15.6, -9.95), (-6.0, 16.8, -9.7), "glass")
    # handwheels and sight
    m.disc(car, "handwheel_elevation", (-5.4, 10.4, 3.0), 3.4, 0.5, "x", "steel")
    m.disc(car, "handwheel_traverse", (5.4, 10.4, 3.0), 3.4, 0.5, "x", "steel")
    for s in (-1, 1):
        m.box(car, "handwheel_handle", (s * 5.65, 11.7, 2.75), (s * 5.65 + s * 1.0, 12.2, 3.25), "wood")
    seat(m, root, "seat_gunner", (-6.0, 4.0, 8.0))
    seat(m, root, "seat_loader", (6.0, 4.0, 8.0))

    gy = 12.6
    gun = m.group("gun", (0, gy, -1.0), car)
    m.box(gun, "cradle", (-2.6, 10.4, -14.0), (2.6, 12.0, 8.0), "camo")
    m.tube(gun, "recoil_cylinder", (-1.2, 10.0, -12.0), (-1.2, 10.0, 6.0), 1.6, "paint", q=2)
    m.tube(gun, "recuperator", (1.2, 10.0, -12.0), (1.2, 10.0, 6.0), 1.6, "paint", q=2)
    m.box(gun, "breech", (-3.0, 10.8, 8.0), (3.0, 14.8, 14.0), "paint_dk")
    m.box(gun, "breech_block", (-2.2, 11.4, 14.0), (2.2, 14.2, 14.8), "steel")
    m.box(gun, "breech_guard", (2.8, 11.0, 9.0), (3.4, 11.6, 18.0), "steel")
    m.box(gun, "sight", (-5.6, 13.6, -3.0), (-4.4, 14.8, 3.0), "steel", faces={"north": "glass"})
    m.box(gun, "sight_bracket", (-4.4, 13.0, -1.0), (-2.6, 13.6, 1.0), "steel")
    brl = m.group("barrel", (0, gy, -14.0), gun)
    z = barrel(m, brl, [(2.0, 3.4, "camo"), (11.0, 2.6, "camo"), (12.5, 2.25, "camo")], gy, z0=-14.0)
    z = muzzle_brake(m, brl, 0, gy, z, 4.0, 4.4, "steel")
    muzzle_face(m, brl, 0, gy, z, 2.25)
    animations.towed_gun(m, depression=5, elevation=22, recoil=14, traverse=32)
    return m


# =========================================================================================
# 105 mm Howitzer M2A1 on carriage M2A2, USA
# =========================================================================================
def build_m2a1():
    m = Model("m2a1_105mm_howitzer", "105 mm Howitzer M2A1", "us_od", seed=53, decals={})
    root = m.group("m2a1", (0, 0, 0))
    ax = m.group("axle", (0, 8.0, 0), root)
    WD = 16.0
    m.box(ax, "axle_housing", (-11.6, 7.0, -1.4), (11.6, 9.0, 1.4), "paint_dk")
    for side, s in SIDES:
        gun_wheel(m, ax, f"wheel_{side}", WD / 2, WD, 11.6, 16.0, s, tyre="tread", disc="paint")
        m.box(ax, "brake_drum", (s * 10.0, 6.0, -2.0), (s * 11.6, 10.0, 2.0), "paint")
    for side, s in SIDES:
        split_trail(m, root, side, s, (s * 4.6, 8.2, 5.0), (s * 26.0, 1.4, 52.0), 3.2, 4.4, 2.8, 3.4, "paint",
                    spade_w=7.0)
    # lunette (towing eye) on the left trail end
    tl = [g for g in m.root[0].children if getattr(g, "name", "") == "trail_left"][0]
    m.disc(tl, "lunette", (-26.4, 3.4, 55.0), 3.0, 0.8, "y", "steel", q=4)
    m.box(root, "trail_hinge", (-6.0, 6.4, 2.6), (6.0, 10.0, 7.4), "paint")

    car = m.group("carriage", (0, 9.0, 0), root)
    m.box(car, "bottom_carriage", (-5.2, 8.8, -6.0), (5.2, 12.4, 8.0), "paint")
    for s in (-1, 1):
        m.box(car, "cradle_support", (s * 4.4, 12.4, -2.0), (s * 5.6, 19.0, 4.0), "paint")
        m.disc(car, "trunnion_boss", (s * 5.2, 17.4, 2.0), 3.6, 1.6, "x", "paint_dk")
        m.tube(car, "equilibrator", (s * 7.2, 10.4, 5.0), (s * 7.2, 18.4, -5.0), 2.2, "paint")
    sh = m.group("shield", (0, 8.6, -8.8), car)
    m.box(sh, "shield", (-13.6, 8.6, -9.2), (13.6, 13.4, -8.6), "paint")
    m.box(sh, "shield", (-13.6, 13.4, -9.2), (-4.0, 22.6, -8.6), "paint")
    m.box(sh, "shield", (4.0, 13.4, -9.2), (13.6, 22.6, -8.6), "paint")
    for s in (-1, 1):
        m.slab_xy(sh, "shield_chamfer", (s * 10.6, 24.2), (s * 13.6, 21.2), -9.2, -8.6, 0.6, "paint")
        m.box(sh, "shield_top", (s * 4.0, 22.6, -9.2), (s * 10.6, 24.2, -8.6), "paint")
        m.box(sh, "shield_brace", (s * 9.0 - 0.3, 9.0, -8.6), (s * 9.0 + 0.3, 9.8, -2.0), "steel")
        m.box(sh, "shield_lower_apron", (s * 1.0, 3.2, -9.0), (s * 12.0, 8.6, -8.6), "paint")
    m.box(sh, "sight_port", (-9.4, 19.0, -9.4), (-7.4, 20.6, -9.1), "glass")
    m.disc(car, "handwheel_elevation", (-6.8, 13.6, 5.0), 3.6, 0.5, "x", "steel")
    m.disc(car, "handwheel_traverse", (6.8, 13.6, 5.0), 3.6, 0.5, "x", "steel")
    for s in (-1, 1):
        m.box(car, "handwheel_handle", (s * 7.05, 15.0, 4.75), (s * 7.05 + s * 1.0, 15.5, 5.25), "wood")
    m.box(car, "panoramic_sight", (-7.4, 19.0, 3.0), (-5.6, 22.6, 5.0), "paint_dk")
    m.box(car, "panoramic_sight_head", (-7.8, 22.6, 2.6), (-5.2, 24.2, 5.4), "steel", faces={"north": "glass"})
    seat(m, root, "seat_gunner", (-8.0, 5.0, 10.0))
    seat(m, root, "seat_assistant_gunner", (8.0, 5.0, 10.0))

    gy = 17.4
    gun = m.group("gun", (0, gy, 2.0), car)
    m.box(gun, "recoil_sleigh", (-3.8, 11.6, -13.0), (3.8, 15.8, 12.0), "paint")
    m.disc(gun, "recoil_sleigh_cap", (0, 13.7, -13.4), 4.6, 1.0, "z", "paint_dk", q=4)
    m.box(gun, "barrel_sleeve", (-3.2, 15.6, -12.0), (3.2, 16.6, 8.0), "paint_dk")
    m.box(gun, "breech_ring", (-4.4, 14.2, 8.0), (4.4, 21.4, 14.0), "paint_dk")
    m.box(gun, "breech_block", (-3.0, 15.2, 14.0), (3.0, 20.4, 14.8), "steel")
    m.box(gun, "operating_lever", (4.4, 17.0, 10.0), (5.0, 17.6, 17.0), "steel")
    brl = m.group("barrel", (0, gy, 8.0), gun)
    z = barrel(m, brl, [(14.0, 3.7), (19.0, 3.4), (2.0, 3.9)], gy, mat="paint", z0=8.0)
    muzzle_face(m, brl, 0, gy, z, 3.4)
    animations.towed_gun(m, depression=5, elevation=65, recoil=17, traverse=23)
    return m


# =========================================================================================
# 76 mm divisional gun M1942 (ZiS-3), USSR
# =========================================================================================
def build_zis3():
    m = Model("zis_3_76mm", "76 mm divisional gun M1942 (ZiS-3)", "su_4bo", seed=54, decals={})
    root = m.group("zis3", (0, 0, 0))
    ax = m.group("axle", (0, 6.4, 0), root)
    WD = 12.8
    m.box(ax, "axle_beam", (-10.0, 5.4, -1.0), (10.0, 7.4, 1.0), "paint_dk")
    for side, s in SIDES:
        gun_wheel(m, ax, f"wheel_{side}", WD / 2, WD, 10.0, 13.0, s, tyre="tread", disc="paint")
    for side, s in SIDES:
        split_trail(m, root, side, s, (s * 2.8, 7.2, 3.0), (s * 21.0, 1.4, 49.0), 2.6, 2.6, 2.6, 2.6, "paint",
                    tubular=True, spade_w=5.6)
    m.box(root, "trail_hinge", (-4.2, 5.8, 1.0), (4.2, 8.6, 5.0), "paint")

    car = m.group("carriage", (0, 7.6, 0), root)
    m.box(car, "upper_carriage", (-3.2, 7.4, -5.0), (3.2, 10.6, 6.0), "paint")
    for s in (-1, 1):
        m.disc(car, "trunnion_boss", (s * 3.0, 12.8, -1.0), 3.2, 1.4, "x", "paint_dk")
        m.tube(car, "equilibrator", (s * 4.6, 8.6, 4.0), (s * 4.6, 13.8, -4.0), 1.8, "paint", q=2)
    sh = m.group("shield", (0, 7.0, -7.0), car)
    m.box(sh, "shield", (-11.0, 7.0, -7.3), (11.0, 10.4, -6.8), "paint")
    m.box(sh, "shield", (-11.0, 10.4, -7.3), (-2.4, 17.0, -6.8), "paint")
    m.box(sh, "shield", (2.4, 10.4, -7.3), (11.0, 17.0, -6.8), "paint")
    m.box(sh, "shield_upper", (-5.4, 17.0, -7.6), (-2.4, 20.4, -7.1), "paint")
    m.box(sh, "shield_upper", (2.4, 17.0, -7.6), (5.4, 20.4, -7.1), "paint")
    for s in (-1, 1):
        m.slab_xy(sh, "shield_slope", (s * 5.4, 20.4), (s * 11.0, 17.0), -7.6, -6.8, 0.5, "paint", inside=(0, 15))
        m.box(sh, "shield_brace", (s * 7.0 - 0.3, 7.6, -6.8), (s * 7.0 + 0.3, 8.4, -2.0), "steel")
        m.box(sh, "lower_apron", (s * 0.8, 2.4, -7.1), (s * 10.2, 7.0, -6.7), "paint")
    m.box(sh, "sight_window", (-8.2, 14.2, -7.45), (-6.4, 15.4, -7.2), "glass")
    m.disc(car, "handwheel_elevation", (-4.6, 10.2, 3.0), 3.0, 0.5, "x", "steel")
    m.disc(car, "handwheel_traverse", (4.6, 10.2, 3.0), 3.0, 0.5, "x", "steel")
    for s in (-1, 1):
        m.box(car, "handwheel_handle", (s * 4.85, 11.4, 2.75), (s * 4.85 + s * 1.0, 11.9, 3.25), "wood")
    m.box(car, "sight", (-5.4, 13.2, -1.0), (-4.2, 15.4, 2.0), "steel", faces={"north": "glass"})
    seat(m, root, "seat_gunner", (-5.0, 4.0, 8.0))
    seat(m, root, "seat_loader", (5.0, 4.0, 8.0))

    gy = 12.8
    gun = m.group("gun", (0, gy, -1.0), car)
    m.box(gun, "cradle", (-2.4, 10.2, -17.0), (2.4, 11.8, 9.0), "paint")
    m.tube(gun, "recoil_cylinder", (0.0, 9.6, -16.0), (0.0, 9.6, 6.0), 1.8, "paint", q=2)
    m.box(gun, "breech", (-2.7, 10.8, 9.0), (2.7, 14.8, 14.0), "paint_dk")
    m.box(gun, "breech_block", (-2.0, 11.4, 14.0), (2.0, 14.2, 14.7), "steel")
    brl = m.group("barrel", (0, gy, -17.0), gun)
    z = barrel(m, brl, [(1.6, 3.0), (13.0, 2.4), (2.0, 2.7)], gy, mat="paint", z0=-17.0)
    z = muzzle_brake(m, brl, 0, gy, z, 3.6, 3.6, "paint_dk")
    muzzle_face(m, brl, 0, gy, z, 2.4)
    animations.towed_gun(m, depression=5, elevation=37, recoil=11, traverse=27)
    return m


ALL = {
    "flak_36_88mm": build_flak36,
    "pak_40_75mm": build_pak40,
    "m2a1_105mm_howitzer": build_m2a1,
    "zis_3_76mm": build_zis3,
}
