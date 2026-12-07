"""WW2 tank models. Each build_* function returns a bbgen.Model. 16 units = 1 m, front = -Z."""
from bbgen import Model
from parts import (SIDES, road_wheel, sprocket, idler, roller, tracks, fill_under_slope, barrel,
                   muzzle_brake, muzzle_face, seat, jerrycan, shovel, axe, tow_cable)


# =========================================================================================
# M4A3 Sherman (75 mm), USA
# =========================================================================================
def build_sherman():
    m = Model("m4a3_sherman", "M4A3 Sherman (75mm)", "us_od", seed=41,
              decals={"decal_a": ("us_star_circle", ""), "decal_b": ("us_star", "")})
    root = m.group("sherman", (0, 0, 0))
    hull = m.group("hull", (0, 0, 0), root)

    # ---------------- running gear ----------------
    XA, XB, T = 14.0, 21.0, 1.5
    spr = (-41.0, 12.6, 5.2)
    idl = (42.0, 8.4, 4.0)
    WD = 8.2
    wy = WD / 2 + T
    bogies = [-26.0, -1.0, 24.0]
    wheels = [b + d for b in bogies for d in (-4.9, 4.9)]
    rollers = [(b + 1.5, 15.4, 1.7) for b in bogies]
    circles = [spr, idl] + [(z, wy, WD / 2) for z in wheels] + rollers
    tracks(m, root, XA, XB, circles, 2.6, T)
    for side, s in SIDES:
        sus = m.group(f"suspension_{side}", (s * 17.5, 0, 0), root)
        sprocket(m, sus, f"sprocket_{side}", spr[0], spr[1], spr[2] * 2, XA, XB, s, teeth=12)
        idler(m, sus, f"idler_{side}", idl[0], idl[1], idl[2] * 2, XA + 0.5, XB - 0.5, s)
        for i, z in enumerate(wheels):
            road_wheel(m, sus, f"wheel_{side}_{i + 1}", z, wy, WD, XA + 0.6, XB - 0.6, s,
                       disc="paint", hub="paint_dk")
        for i, (z, y, r) in enumerate(rollers):
            roller(m, sus, f"roller_{side}_{i + 1}", z, y, r * 2, XA + 1.5, XB - 1.5, s)
        for b in bogies:
            # VVSS bogie bracket between the wheel pair, with the roller arm on top
            m.box(sus, "bogie_bracket", (s * 12.5, 4.0, b - 1.4), (s * 20.0, 14.0, b + 1.4), "paint")
            m.box(sus, "bogie_bracket", (s * 13.0, 11.5, b - 3.0), (s * 19.5, 13.8, b + 3.6), "paint")
            for dz in (-2.6, 2.6):  # volute spring housings
                m.disc(sus, "volute_spring", (s * 17.5, 9.5, b + dz * 0.55), 2.2, 4.0, "y", "paint_dk", q=2)
            m.box(sus, "skid", (s * 15.5, 13.8, b - 2.0), (s * 19.5, 14.4, b + 2.5), "steel")
        # final drive housing behind the sprocket
        m.disc(sus, "final_drive", (s * 13.0, spr[1], spr[0]), 7.0, 2.6, "x", "paint")

    # ---------------- lower hull ----------------
    m.box(hull, "lower_hull", (-13.6, 6.5, -40.0), (13.6, 19.5, 43.5), "paint")
    m.box(hull, "lower_hull_belly", (-13.0, 5.8, -36.0), (13.0, 6.5, 40.0), "paint_dk")
    # three-piece transmission cover (nose)
    m.box(hull, "nose", (-13.6, 11.0, -46.2), (13.6, 19.5, -40.0), "bolted")
    m.slab_yz(hull, "nose_lower", (11.0, -46.2), (5.8, -38.0), -13.6, 13.6, 1.4, "paint", inside=(10, -38))
    m.box(hull, "nose_lower_fill", (-13.0, 6.2, -42.0), (13.0, 11.0, -38.0), "paint")
    for x in (-13.6, 13.6):  # bolted flanges of the cover
        m.box(hull, "nose_flange", (x - 0.4, 6.5, -46.6), (x + 0.4, 19.5, -45.6), "paint_dk")
    m.box(hull, "nose_flange", (-14.0, 18.9, -46.8), (14.0, 19.7, -45.8), "paint_dk")
    for x in (-8.5, 8.5):  # tow shackles
        m.box(hull, "tow_shackle", (x - 0.8, 7.5, -47.2), (x + 0.8, 10.0, -45.6), "steel")
        m.box(hull, "tow_shackle", (x - 1.4, 9.0, -48.0), (x + 1.4, 9.8, -46.6), "steel")

    # ---------------- upper hull ----------------
    W = 21.3
    m.box(hull, "upper_hull", (-W, 19.5, -28.0), (W, 30.0, 44.0), "paint")
    m.box(hull, "sponson_floor", (-W, 19.2, -44.0), (W, 19.6, 44.0), "paint_dk")
    # glacis (56 deg from vertical), outer surface from (30,-28) to (19.5,-44)
    gl0, gl1 = (30.0, -28.0), (19.5, -44.0)
    m.slab_yz(hull, "glacis", gl0, gl1, -W, W, 1.6, "paint", inside=(24, -28))
    zof = lambda y: gl1[1] + (y - gl1[0]) * (gl0[1] - gl1[1]) / (gl0[0] - gl1[0])
    fill_under_slope(m, hull, "glacis_fill", -W + 0.2, W - 0.2, 19.5, 30.0, lambda y: zof(y) + 1.2, -27.5, steps=8)
    # driver / co-driver hoods (large hatch hull)
    for s in (-1, 1):
        m.box(hull, "driver_hood", (s * 3.0, 29.0, -29.5), (s * 13.0, 31.2, -20.0), "paint")
        m.box(hull, "driver_hatch", (s * 4.0, 31.2, -28.5), (s * 12.0, 31.7, -21.0), "paint",
              faces={"up": "hatch"})
        m.box(hull, "periscope", (s * 6.0, 31.7, -28.0), (s * 9.0, 32.8, -26.6), "steel",
              faces={"north": "glass"})
        m.box(hull, "periscope_guard", (s * 5.4, 31.7, -28.8), (s * 9.6, 33.2, -28.4), "steel")
    m.disc(hull, "ventilator", (0, 30.6, -24.0), 3.2, 1.4, "y", "paint_dk")
    # bow machine gun ball mount (co-driver, right side)
    bx, by, bz = 8.0, 24.3, zof(24.3) - 0.4
    m.disc(hull, "bow_mg_ball", (bx, by, bz), 3.4, 1.6, "z", "paint_dk")
    m.box(hull, "bow_mg_barrel", (bx - 0.35, by - 0.35, bz - 5.5), (bx + 0.35, by + 0.35, bz), "steel")
    m.box(hull, "bow_mg_guard", (bx - 2.2, by + 1.6, bz - 0.5), (bx + 2.2, by + 2.0, bz + 1.5), "paint")
    # spare track links on the lower glacis
    for xc in (-11.0, 11.0):
        for k in range(3):
            t0 = 0.12 + k * 0.17
            p = lambda t: (gl1[0] + (gl0[0] - gl1[0]) * t, gl1[1] + (gl0[1] - gl1[1]) * t)
            a, b = p(t0), p(t0 + 0.15)
            m.slab_yz(hull, "spare_link", (a[0] + 0.7, a[1] - 0.45), (b[0] + 0.7, b[1] - 0.45),
                      xc - 3.6, xc + 3.6, 1.2, "track")
        m.slab_yz(hull, "spare_link_bar", (p(0.12)[0] + 1.5, p(0.12)[1] - 1.0),
                  (p(0.63)[0] + 1.5, p(0.63)[1] - 1.0), xc - 0.4, xc + 0.4, 0.5, "steel")
    # headlights with brush guards
    for s in (-1, 1):
        x = s * 16.8
        m.box(hull, "headlight", (x - 1.2, 20.2, -45.4), (x + 1.2, 22.6, -43.6), "steel",
              faces={"north": "lamp"})
        m.box(hull, "brush_guard", (x - 1.8, 19.6, -46.6), (x - 1.4, 23.6, -45.9), "steel")
        m.box(hull, "brush_guard", (x + 1.4, 19.6, -46.6), (x + 1.8, 23.6, -45.9), "steel")
        m.box(hull, "brush_guard", (x - 1.8, 23.2, -46.6), (x + 1.8, 23.6, -43.0), "steel")
        # front mud guards over the sprockets
        m.slab_yz(hull, "front_fender", (19.6, -44.0), (18.4, -48.2), s * 13.9, s * W, 0.4, "paint")
    # rear: sloped upper rear plate, lower rear, exhaust deflector, idler mounts
    m.slab_yz(hull, "rear_plate", (30.0, 44.0), (18.0, 47.6), -W, W, 1.2, "paint", inside=(24, 40))
    fill_under_slope(m, hull, "rear_fill", -W + 0.2, W - 0.2, 19.5, 30.0,
                     lambda y: 44.0 + (30.0 - y) * 3.6 / 12.0 - 0.9, 43.9, steps=6)
    m.box(hull, "lower_rear", (-13.6, 7.5, 43.5), (13.6, 18.5, 47.0), "paint")
    m.box(hull, "exhaust_deflector", (-12.0, 11.5, 47.0), (12.0, 17.2, 49.6), "rust")
    m.box(hull, "exhaust_deflector", (-12.0, 11.2, 49.0), (12.0, 11.8, 50.6), "rust")
    for s in (-1, 1):
        m.box(hull, "idler_mount", (s * 12.6, 6.0, 38.5), (s * 15.0, 11.0, 45.0), "paint")
        m.box(hull, "rear_fender", (s * 13.9, 19.0, 44.0), (s * W, 19.4, 48.2), "paint")
        m.box(hull, "tail_light", (s * 17.0 - 1.0, 21.0, 46.6), (s * 17.0 + 1.0, 23.0, 47.8), "steel",
              faces={"south": "lamp"})
        jerrycan(m, hull, (s * 7.0, 21.6, 49.0))
        m.box(hull, "jerrycan_rack", (s * 7.0 - 1.6, 18.6, 47.4), (s * 7.0 + 1.6, 19.0, 51.0), "steel")
    # engine deck: grille doors, fuel fillers, hatch
    m.box(hull, "engine_deck", (-W + 1.0, 30.0, 10.0), (W - 1.0, 30.3, 43.0), "paint_dk")
    for s in (-1, 1):
        m.box(hull, "engine_grille", (s * 2.5, 30.3, 26.0), (s * 13.5, 30.7, 41.5), "paint",
              faces={"up": "grille"})
        m.box(hull, "engine_door", (s * 2.5, 30.3, 12.0), (s * 13.5, 30.6, 24.5), "paint",
              faces={"up": "hatch"})
        m.disc(hull, "fuel_cap", (s * 17.5, 30.5, 14.5), 1.6, 0.6, "y", "steel", q=2)
        m.disc(hull, "fuel_cap", (s * 17.5, 30.5, 36.0), 1.6, 0.6, "y", "steel", q=2)
    # applique armour on the hull sides (ammunition racks)
    for s, zs in ((1, (-13.5, 3.0)), (-1, (-13.5,))):
        for z in zs:
            m.box(hull, "applique", (s * W, 21.5, z), (s * (W + 1.1), 28.8, z + 10.0), "paint_lt")
    # tools and cable on the fenders / sides
    shovel(m, hull, (-W - 0.6, 28.0, 4.0), (-W - 0.6, 28.0, 20.0))
    axe(m, hull, -W - 0.6, 21.8, 6.0, 16.0)
    tow_cable(m, hull, W + 0.5, 20.3, 8.0, 42.0)
    m.box(hull, "crowbar", (W + 0.2, 28.4, 4.0), (W + 0.8, 29.0, 22.0), "steel")
    # lifting eyes
    for x, z in ((-W + 1.5, -26.0), (W - 1.5, -26.0), (-W + 1.5, 42.0), (W - 1.5, 42.0)):
        m.box(hull, "lifting_eye", (x - 0.5, 30.0, z - 1.0), (x + 0.5, 31.4, z + 1.0), "steel")
    # national insignia (hull sides, engine deck air recognition star)
    for s, face in ((-1, "west"), (1, "east")):
        m.decal(hull, "star_hull", (s * W, 24.8, 31.0), (8.6, 8.6), face, "decal_a")
    m.decal(hull, "star_deck", (0, 30.7, 34.0), (10.0, 10.0), "up", "decal_a")

    # ---------------- turret ----------------
    tz = -5.0
    R = 42.4  # turret roof height
    tur = m.group("turret", (0, 30.0, tz), root)
    m.disc(tur, "turret_ring", (0, 30.4, tz), 28.0, 0.8, "y", "paint_dk")
    m.rrect(tur, "turret_cast", 0, tz + 1.6, 27.4, 32.6, 30.8, 34.8, 6.5, "paint")
    m.rrect(tur, "turret_cast", 0, tz + 2.2, 26.8, 34.6, 34.8, 39.4, 8.0, "paint")
    m.rrect(tur, "turret_cast", 0, tz + 2.2, 23.6, 30.4, 39.4, R, 8.0, "paint")
    m.box(tur, "turret_roof", (-10.0, R - 0.4, tz - 9.5), (10.0, R + 0.3, tz + 12.5), "paint_dk")
    front = tz + 1.6 - 16.3
    # gun shield rotor (fixed part of the mount) on the turret front
    m.box(tur, "rotor_shield", (-8.6, 32.0, front - 1.2), (8.6, 40.4, front + 1.0), "paint")
    # applique cheek armour (right front)
    m.slab_xz(tur, "cheek_applique", (10.8, front + 3.5), (13.6, front + 12.0), 32.0, 39.0, 1.2, "paint_lt")
    # commander's vision cupola (right rear) with its hatch
    cx, cz = 6.2, tz + 8.0
    m.disc(tur, "cupola_base", (cx, R + 0.8, cz), 9.6, 1.6, "y", "paint")
    m.disc(tur, "cupola_vision", (cx, R + 2.2, cz), 9.0, 1.2, "y", "glass")
    m.disc(tur, "cupola_top", (cx, R + 3.2, cz), 9.6, 0.8, "y", "paint")
    hat = m.group("hatch_commander", (cx, R + 3.6, cz + 3.5), tur)
    m.disc(hat, "hatch", (cx, R + 3.85, cz), 7.0, 0.5, "y", "paint_lt")
    m.box(hat, "hatch_handle", (cx - 1.0, R + 4.1, cz - 0.4), (cx + 1.0, R + 4.5, cz + 0.4), "steel")
    # loader's oval hatch (left)
    lh = m.group("hatch_loader", (-6.0, R + 0.3, tz + 10.5), tur)
    m.box(lh, "hatch", (-9.2, R + 0.3, tz + 3.0), (-2.8, R + 0.9, tz + 10.5), "paint", faces={"up": "hatch"})
    # periscopes, ventilator, lifting rings, pistol port, aerial base
    for x, z in ((-6.5, tz - 5.0), (3.0, tz - 6.0)):
        m.box(tur, "periscope", (x - 1.4, R + 0.2, z - 0.8), (x + 1.4, R + 1.6, z + 0.8), "steel",
              faces={"north": "glass"})
        m.box(tur, "periscope_guard", (x - 1.9, R + 0.2, z - 1.6), (x + 1.9, R + 2.0, z - 1.2), "steel")
    m.disc(tur, "ventilator", (0.5, R + 0.7, tz + 9.5), 2.6, 1.2, "y", "paint_dk", q=2)
    for x, z in ((-10.5, tz - 2.0), (10.5, tz - 2.0), (0.0, tz + 17.4)):
        m.box(tur, "lifting_ring", (x - 0.6, R - 1.4, z - 0.6), (x + 0.6, R + 0.8, z + 0.6), "steel")
    m.disc(tur, "pistol_port", (-13.2, 36.8, tz + 5.0), 2.6, 1.0, "x", "paint_dk", q=2)
    m.box(tur, "aerial_base", (-2.0, 39.6, tz + 17.6), (0.0, R, tz + 19.0), "steel")
    m.box(tur, "aerial", (-1.2, R, tz + 18.0), (-0.8, 64.0, tz + 18.4), "steel")
    for s, face in ((-1, "west"), (1, "east")):
        m.decal(tur, "star_turret", (s * 13.4, 36.8, tz + 4.0), (6.0, 6.0), face, "decal_b")
    seat(m, tur, "seat_commander", (cx, 34.0, cz))
    seat(m, tur, "seat_gunner", (5.0, 32.0, tz - 4.0))
    seat(m, tur, "seat_loader", (-6.0, 32.0, tz + 4.0))

    # .50 cal on the cupola ring
    ay = R + 3.6
    aa = m.group("mg_aa", (cx, ay, cz), tur)
    m.box(aa, "mg_post", (cx - 0.5, ay, cz + 3.9), (cx + 0.5, ay + 3.2, cz + 4.9), "steel")
    m.box(aa, "mg_cradle", (cx - 0.8, ay + 2.8, cz + 0.5), (cx + 0.8, ay + 3.6, cz + 5.5), "steel")
    m.box(aa, "mg_receiver", (cx - 1.0, ay + 3.6, cz + 0.5), (cx + 1.0, ay + 5.4, cz + 7.0), "steel")
    m.box(aa, "mg_barrel", (cx - 0.4, ay + 4.1, cz - 15.0), (cx + 0.4, ay + 4.9, cz + 0.5), "steel")
    m.box(aa, "mg_jacket", (cx - 0.6, ay + 3.9, cz - 3.5), (cx + 0.6, ay + 5.1, cz + 0.5), "steel")
    m.box(aa, "mg_ammo_box", (cx - 3.0, ay + 2.6, cz + 1.5), (cx - 1.0, ay + 5.0, cz + 5.0), "paint_dk")

    # main gun: 75 mm M3 in combination mount M34A1
    gy, gz = 36.2, front + 3.0
    gun = m.group("gun", (0, gy, gz), tur)
    mf = front - 1.2
    m.box(gun, "mantlet", (-9.6, 32.4, mf - 3.2), (9.6, 40.0, mf), "paint")
    m.disc(gun, "mantlet_edge", (-9.6, gy, mf - 1.6), 7.6, 3.2, "z", "paint", q=4)
    m.disc(gun, "mantlet_edge", (9.6, gy, mf - 1.6), 7.6, 3.2, "z", "paint", q=4)
    m.box(gun, "sight_port", (-6.8, 38.2, mf - 3.4), (-5.2, 39.4, mf - 3.1), "glass")
    m.box(gun, "coax_mg", (4.6, 35.4, mf - 7.4), (5.4, 36.2, mf - 3.2), "steel")
    brl = m.group("barrel", (0, gy, mf - 3.2), gun)
    z = barrel(m, brl, [(2.2, 4.8, "paint"), (14.0, 2.9), (19.0, 2.6), (1.6, 3.1), (0.8, 2.7)], gy, z0=mf - 3.2)
    muzzle_face(m, brl, 0, gy, z, 2.7)

    seat(m, root, "seat_driver", (-8.0, 22.0, -24.0))
    seat(m, root, "seat_codriver", (8.0, 22.0, -24.0))
    return m



# =========================================================================================
# Panzerkampfwagen IV Ausf. H, Germany
# =========================================================================================
def build_panzer4():
    m = Model("panzer_iv_h", "Panzerkampfwagen IV Ausf. H", "de_dunkelgelb", seed=42,
              decals={"decal_a": ("balkenkreuz", ""), "decal_b": ("number:red_white", "421")})
    root = m.group("panzer_iv", (0, 0, 0))
    hull = m.group("hull", (0, 0, 0), root)

    XA, XB, T = 16.6, 23.0, 1.3
    spr = (-40.0, 12.0, 4.9)
    idl = (39.0, 11.2, 4.3)
    WD = 7.5
    wy = WD / 2 + T
    bogies = [-28.0, -11.0, 6.0, 23.0]
    wheels = [b + d for b in bogies for d in (-3.9, 3.9)]
    rollers = [(z, 15.6, 1.6) for z in (-26.0, -9.0, 8.0, 25.0)]
    tracks(m, root, XA, XB, [spr, idl] + [(z, wy, WD / 2) for z in wheels] + rollers, 2.1, T)
    for side, s in SIDES:
        sus = m.group(f"suspension_{side}", (s * 19.8, 0, 0), root)
        sprocket(m, sus, f"sprocket_{side}", spr[0], spr[1], spr[2] * 2, XA, XB, s, teeth=16)
        idler(m, sus, f"idler_{side}", idl[0], idl[1], idl[2] * 2, XA + 0.4, XB - 0.4, s)
        for i, z in enumerate(wheels):
            road_wheel(m, sus, f"wheel_{side}_{i + 1}", z, wy, WD, XA + 0.5, XB - 0.5, s, disc="camo")
        for i, (z, y, r) in enumerate(rollers):
            roller(m, sus, f"roller_{side}_{i + 1}", z, y, r * 2, XA + 1.2, XB - 1.2, s)
        for b in bogies:  # leaf-spring bogie units
            m.box(sus, "bogie", (s * 15.6, 4.6, b - 2.6), (s * 17.2, 9.6, b + 2.6), "paint")
            m.box(sus, "leaf_spring", (s * 15.8, 8.6, b - 4.2), (s * 17.0, 9.8, b + 4.2), "steel")
            m.box(sus, "bogie_arm", (s * 16.0, 4.6, b - 4.4), (s * 17.0, 6.0, b + 4.4), "paint")
        m.disc(sus, "final_drive", (s * 15.4, spr[1], spr[0]), 6.4, 2.6, "x", "paint")
        m.box(sus, "idler_crank", (s * 15.2, idl[1] - 1.2, idl[0] - 5.0), (s * 16.8, idl[1] + 1.2, idl[0]), "paint")

    # lower hull and nose
    m.box(hull, "lower_hull", (-15.8, 6.5, -41.0), (15.8, 17.6, 40.0), "paint")
    m.box(hull, "bow_plate", (-15.8, 11.0, -45.6), (15.8, 17.2, -41.0), "camo")
    m.slab_yz(hull, "nose_lower", (11.0, -45.6), (6.5, -40.0), -15.8, 15.8, 1.2, "paint", inside=(11, -40))
    m.box(hull, "nose_lower_fill", (-15.2, 6.8, -42.0), (15.2, 11.0, -40.0), "paint")
    gl0, gl1 = (19.6, -33.0), (17.2, -45.6)
    m.slab_yz(hull, "glacis", gl0, gl1, -15.8, 15.8, 1.0, "camo", inside=(15, -40))
    for s in (-1, 1):  # brake access hatches on the glacis
        m.slab_yz(hull, "brake_hatch", (gl0[0] - 0.4 + 0.5, -35.0), (gl1[0] + 1.6 + 0.5, -43.0),
                  s * 2.5, s * 12.5, 0.5, "paint", faces={"up": "hatch"})
    for x in (-11.0, 11.0):  # tow shackles
        m.box(hull, "tow_shackle", (x - 1.0, 9.0, -47.0), (x + 1.0, 11.0, -45.4), "steel")
    # spare track links on the bow plate
    m.box(hull, "spare_link_rail", (-15.0, 16.6, -46.4), (15.0, 17.2, -45.6), "steel")
    for k in range(-6, 7):
        m.box(hull, "spare_link", (k * 2.15 - 1.0, 10.4, -46.6), (k * 2.15 + 1.0, 16.8, -45.6), "track")
    # superstructure
    SW_ = 18.6
    m.box(hull, "superstructure", (-SW_, 17.6, -33.0), (SW_, 28.2, 9.0), "camo")
    m.box(hull, "front_applique", (-SW_, 17.6, -34.6), (SW_, 28.2, -33.0), "camo")
    m.box(hull, "driver_visor", (-12.5, 23.0, -35.2), (-6.0, 25.4, -34.6), "steel", faces={"north": "vision"})
    m.box(hull, "visor_rain_guard", (-13.0, 25.4, -35.6), (-5.5, 25.9, -34.6), "steel")
    m.disc(hull, "bow_mg_ball", (9.5, 23.4, -35.0), 4.2, 1.4, "z", "paint_dk")
    m.box(hull, "bow_mg_barrel", (9.15, 23.05, -39.5), (9.85, 23.75, -35.5), "steel")
    for s in (-1, 1):
        m.box(hull, "vision_port_side", (s * SW_, 22.5, -29.0), (s * (SW_ + 0.5), 24.5, -24.0), "steel",
              faces={("east" if s > 0 else "west"): "vision"})
        m.box(hull, "hull_hatch", (s * 3.0, 28.2, -32.0), (s * 13.0, 28.7, -24.0), "paint", faces={"up": "hatch"})
        m.disc(hull, "ventilator", (s * 2.0, 28.6, -16.0), 2.4, 1.0, "y", "paint_dk", q=2)
    # engine compartment (lower roof) with side intakes
    m.box(hull, "engine_compartment", (-SW_, 17.6, 9.0), (SW_, 26.4, 40.0), "camo")
    m.box(hull, "engine_hatch", (-11.0, 26.4, 10.5), (-1.0, 26.9, 25.0), "paint", faces={"up": "hatch"})
    m.box(hull, "engine_hatch", (1.0, 26.4, 10.5), (11.0, 26.9, 25.0), "paint", faces={"up": "hatch"})
    m.box(hull, "engine_hatch_rear", (-11.0, 26.4, 26.5), (11.0, 26.9, 38.0), "paint", faces={"up": "grille"})
    for s, face in ((-1, "west"), (1, "east")):
        m.box(hull, "air_intake", (s * SW_, 19.0, 14.0), (s * (SW_ + 1.6), 24.5, 24.0), "paint", faces={face: "grille"})
    # rear plate, muffler, idler
    m.box(hull, "rear_plate", (-SW_, 8.0, 40.0), (SW_, 26.4, 41.0), "paint")
    m.disc(hull, "muffler", (-2.0, 15.0, 43.2), 4.4, 20.0, "x", "rust")
    m.box(hull, "muffler_pipe", (7.6, 16.0, 40.8), (9.0, 22.5, 42.2), "rust")
    m.disc(hull, "aux_exhaust", (12.0, 12.0, 42.0), 2.2, 3.5, "x", "rust", q=2)
    m.box(hull, "tow_pintle", (-1.2, 8.0, 41.0), (1.2, 10.0, 43.5), "steel")
    # fenders
    for s in (-1, 1):
        m.box(hull, "fender", (s * 15.8, 17.6, -40.0), (s * 23.4, 18.0, 41.0), "paint")
        m.slab_yz(hull, "front_fender", (18.0, -40.0), (15.8, -47.0), s * 15.8, s * 23.4, 0.4, "paint")
        m.slab_yz(hull, "rear_fender", (18.0, 41.0), (16.4, 45.0), s * 15.8, s * 23.4, 0.4, "paint")
    # equipment on the fenders
    m.disc(hull, "headlight", (-17.5, 20.2, -38.0), 2.8, 2.4, "z", "steel", q=4)
    m.box(hull, "headlight_lens", (-18.4, 19.3, -39.3), (-16.6, 21.1, -39.2), "lamp")
    shovel(m, hull, (21.0, 18.0, -12.0), (21.0, 18.0, 4.0))
    m.box(hull, "jack_block", (-22.6, 18.0, 30.0), (-19.6, 20.0, 36.0), "wood")
    m.disc(hull, "jack", (-21.1, 19.6, 24.0), 2.2, 9.0, "z", "paint_dk", q=2)
    m.box(hull, "fire_extinguisher", (20.0, 18.0, 20.0), (22.0, 20.0, 30.0), "paint_dk")
    m.box(hull, "spare_wheel_rack", (-9.0, 26.4, 39.0), (9.0, 27.0, 41.0), "steel")
    # Schurzen (5 mm side skirts) on hanger rails
    sk = m.group("skirts", (0, 18.0, 0), root)
    for side, s in SIDES:
        xo = s * 25.4
        m.box(sk, f"skirt_rail_{side}", (s * 23.4, 18.0, -31.0), (s * 25.5, 18.6, 36.0), "paint_dk")
        panels = [(-31.0, -18.2), (-17.7, -4.9), (-4.4, 8.4), (8.9, 21.7), (22.2, 35.0)]
        for i, (z0, z1) in enumerate(panels):
            tilt = (1.2, -0.8, 0.0, 1.6, -1.0)[i] * s
            m.box(sk, f"skirt_{side}", (xo - 0.25, 6.8, z0), (xo + 0.25, 18.5, z1), "camo",
                  rot=(0, 0, tilt), origin=(xo, 18.3, (z0 + z1) / 2))
            m.box(sk, f"skirt_hanger_{side}", (xo - 0.5, 17.4, z0 + 1.0), (xo + 0.5, 18.9, z0 + 2.6), "steel")
            m.box(sk, f"skirt_hanger_{side}", (xo - 0.5, 17.4, z1 - 2.6), (xo + 0.5, 18.9, z1 - 1.0), "steel")
        m.decal(sk, f"cross_hull_{side}", (s * 25.65, 12.6, 2.0), (8.5, 8.5), "east" if s > 0 else "west", "decal_a")

    # turret
    tz = -11.0
    tur = m.group("turret", (0, 28.2, tz), root)
    TF, TR = -26.5, 4.5
    m.disc(tur, "turret_ring", (0, 28.6, tz), 24.0, 0.8, "y", "paint_dk")
    m.box(tur, "turret_core", (-11.0, 28.2, TF), (11.0, 39.2, TR), "camo")
    m.box(tur, "turret_lower_band", (-13.2, 28.2, TF + 4.0), (13.2, 31.0, TR), "camo")
    for s in (-1, 1):
        m.slab_xy(tur, "turret_side", (s * 13.5, 28.2), (s * 11.0, 39.2), TF + 4.0, TR, 1.0, "camo",
                  inside=(0, 33))
        m.slab_xz(tur, "turret_front_corner", (s * 11.0, TF), (s * 13.4, TF + 4.0), 28.2, 39.2, 1.0, "camo")
        m.box(tur, "vision_port", (s * 11.0, 33.5, TF - 0.6), (s * 8.4, 35.0, TF), "steel", faces={"north": "vision"})
    m.box(tur, "turret_roof", (-11.0, 39.2, TF), (11.0, 39.8, TR), "paint")
    m.box(tur, "turret_rear_hatch_line", (-6.0, 30.0, TR), (6.0, 37.0, TR + 0.3), "paint_dk")
    m.box(tur, "stowage_bin", (-9.8, 30.2, TR + 0.3), (9.8, 37.4, TR + 7.6), "camo")
    m.box(tur, "stowage_bin_lid", (-10.0, 37.4, TR + 0.1), (10.0, 37.9, TR + 7.8), "paint")
    m.disc(tur, "fan_dome", (4.0, 40.0, TF + 7.0), 3.0, 1.0, "y", "paint_dk", q=2)
    # commander's cupola at the rear centre
    cz = TR - 2.0
    m.disc(tur, "cupola", (0, 40.8, cz), 10.0, 2.2, "y", "camo")
    m.disc(tur, "cupola_vision", (0, 42.3, cz), 9.6, 0.9, "y", "glass")
    m.disc(tur, "cupola_top", (0, 43.1, cz), 10.0, 0.8, "y", "paint")
    m.disc(tur, "cupola_ring", (0, 43.8, cz), 10.4, 0.6, "y", "steel", q=4)
    hat = m.group("hatch_commander", (0, 43.6, cz + 3.4), tur)
    m.disc(hat, "hatch", (0, 43.75, cz), 7.0, 0.5, "y", "paint")
    # mantlet and gun (7.5 cm KwK 40 L/48)
    gy = 33.4
    gun = m.group("gun", (0, gy, TF + 2.0), tur)
    m.box(gun, "mantlet", (-7.0, 30.0, TF - 2.2), (7.0, 36.8, TF), "camo")
    m.box(gun, "mantlet_cover", (-4.8, 30.6, TF - 3.4), (4.8, 36.2, TF - 2.2), "paint")
    m.box(gun, "coax_mg", (-5.4, 32.6, TF - 4.2), (-4.6, 33.4, TF - 2.2), "steel")
    m.box(gun, "sight_port", (-4.0, 34.6, TF - 2.6), (-2.6, 35.6, TF - 2.3), "glass")
    brl = m.group("barrel", (0, gy, TF - 3.4), gun)
    z = barrel(m, brl, [(4.0, 3.8, "paint"), (2.0, 3.0), (16.0, 2.6), (19.0, 2.3)], gy, z0=TF - 3.4)
    z = muzzle_brake(m, brl, 0, gy, z, 4.0, 4.6, "steel")
    muzzle_face(m, brl, 0, gy, z, 2.3)
    # turret Schurzen
    tsk = m.group("turret_skirts", (0, 33.0, tz), tur)
    for s in (-1, 1):
        m.box(tsk, "turret_skirt", (s * 17.0 - 0.25, 27.6, TF + 6.0), (s * 17.0 + 0.25, 38.6, TR + 6.0), "camo")
        m.slab_xz(tsk, "turret_skirt_front", (s * 17.0, TF + 6.0), (s * 14.0, TF + 2.0), 27.6, 38.6, 0.5, "camo")
        m.slab_xz(tsk, "turret_skirt_corner", (s * 17.0, TR + 6.0), (s * 13.0, TR + 10.5), 27.6, 38.6, 0.5, "camo")
        m.box(tsk, "turret_skirt_door", (s * 17.25 - 0.15, 29.0, -10.0 + tz + 2), (s * 17.25 + 0.15, 37.4, -2.0 + tz + 2),
              "paint", faces={("east" if s > 0 else "west"): "hatch"})
        for z in (TF + 9.0, TR + 1.0):
            m.box(tsk, "turret_skirt_arm", (s * 11.6, 37.0, z - 0.4), (s * 17.0, 37.8, z + 0.4), "steel")
        m.decal(tsk, "number", (s * 17.25, 33.4, TR - 7.0), (8.0, 8.0), "east" if s > 0 else "west", "decal_b")
    m.box(tsk, "turret_skirt_rear", (-13.0, 27.6, TR + 10.25), (13.0, 38.6, TR + 10.75), "camo")
    m.decal(tsk, "number_rear", (0, 33.4, TR + 10.75), (8.0, 8.0), "south", "decal_b")

    seat(m, tur, "seat_commander", (0, 32.0, cz))
    seat(m, tur, "seat_gunner", (-6.0, 30.0, tz - 4.0))
    seat(m, tur, "seat_loader", (6.0, 30.0, tz))
    seat(m, root, "seat_driver", (-9.0, 20.0, -28.0))
    seat(m, root, "seat_radio_operator", (9.0, 20.0, -28.0))
    return m


# =========================================================================================
# Panzerkampfwagen VI Tiger Ausf. E (mid production), Germany
# =========================================================================================
def build_tiger():
    m = Model("tiger_i", "Panzerkampfwagen VI Tiger Ausf. E", "de_dunkelgelb", seed=43,
              decals={"decal_a": ("balkenkreuz", ""), "decal_b": ("number:black_white", "211")})
    root = m.group("tiger", (0, 0, 0))
    hull = m.group("hull", (0, 0, 0), root)

    XA, XB, T = 17.0, 28.5, 1.6
    spr = (-45.0, 13.0, 6.0)
    idl = (44.5, 12.0, 5.4)
    WD = 12.8
    wy = WD / 2 + T
    axles = [-33.0 + k * 9.43 for k in range(8)]
    tracks(m, root, XA, XB, [spr, idl] + [(z, wy, WD / 2) for z in axles], 2.4, T)
    for side, s in SIDES:
        sus = m.group(f"suspension_{side}", (s * 22.7, 0, 0), root)
        sprocket(m, sus, f"sprocket_{side}", spr[0], spr[1], spr[2] * 2, XA, XB, s, teeth=18)
        idler(m, sus, f"idler_{side}", idl[0], idl[1], idl[2] * 2, XA + 0.5, XB - 0.5, s)
        for i, z in enumerate(axles):
            if i % 2 == 0:   # outer layer
                road_wheel(m, sus, f"wheel_{side}_{i + 1}", z, wy, WD, 23.6, 28.0, s, disc="camo")
            else:            # inner layer (interleaved)
                road_wheel(m, sus, f"wheel_{side}_{i + 1}", z, wy, WD, 18.0, 22.8, s, disc="paint")
            m.box(sus, "torsion_arm", (s * 16.4, wy - 1.0, z - 1.0), (s * 17.6, wy + 1.0, z + 5.0), "paint_dk")
        m.disc(sus, "final_drive", (s * 16.0, spr[1], spr[0]), 8.0, 2.6, "x", "paint")

    # lower hull and nose
    m.box(hull, "lower_hull", (-16.6, 7.5, -44.0), (16.6, 18.6, 46.0), "paint")
    m.box(hull, "nose_plate", (-16.6, 11.0, -50.6), (16.6, 19.8, -44.0), "camo")
    m.slab_yz(hull, "nose_lower", (11.0, -50.6), (7.5, -43.0), -16.6, 16.6, 1.2, "paint", inside=(11, -43))
    m.box(hull, "nose_lower_fill", (-16.0, 7.8, -46.0), (16.0, 11.0, -43.0), "paint")
    m.slab_yz(hull, "glacis", (21.8, -41.0), (19.8, -50.6), -16.6, 16.6, 1.2, "camo", inside=(15, -45))
    m.box(hull, "glacis_fill", (-16.4, 18.6, -49.6), (16.4, 20.2, -41.0), "paint")
    for x in (-12.5, 12.5):
        m.box(hull, "tow_clevis", (x - 1.4, 12.0, -52.0), (x + 1.4, 16.0, -50.4), "paint_dk")
        m.disc(hull, "tow_clevis_pin", (x, 14.0, -51.4), 1.0, 3.6, "x", "steel", q=2)
    # superstructure (overhangs the tracks)
    SW_ = 28.7
    m.box(hull, "superstructure", (-SW_, 18.6, -41.0), (SW_, 30.6, 47.0), "camo")
    m.box(hull, "superstructure_floor", (-SW_, 18.2, -41.0), (SW_, 18.6, 47.0), "paint_dk")
    m.box(hull, "front_plate", (-SW_, 18.6, -42.6), (SW_, 30.6, -41.0), "camo")
    m.box(hull, "driver_visor", (-15.0, 25.0, -43.2), (-8.0, 27.4, -42.6), "steel", faces={"north": "vision"})
    m.box(hull, "visor_rain_guard", (-15.6, 27.4, -43.8), (-7.4, 27.9, -42.6), "steel")
    m.disc(hull, "bow_mg_ball", (11.5, 25.2, -43.0), 4.6, 1.6, "z", "paint_dk")
    m.box(hull, "bow_mg_barrel", (11.15, 24.85, -47.5), (11.85, 25.55, -43.5), "steel")
    m.disc(hull, "headlight", (0.0, 31.6, -40.0), 3.0, 2.4, "z", "steel", q=4)
    m.box(hull, "headlight_lens", (-1.0, 30.6, -41.3), (1.0, 32.6, -41.2), "lamp")
    for s in (-1, 1):
        m.box(hull, "hull_hatch", (s * 6.0, 30.6, -39.5), (s * 15.5, 31.2, -31.0), "paint", faces={"up": "hatch"})
        m.box(hull, "periscope", (s * 9.0, 31.2, -40.4), (s * 12.0, 32.4, -39.5), "steel", faces={"north": "glass"})
        # front mudguards
        m.slab_yz(hull, "front_fender", (19.8, -42.6), (18.0, -52.0), s * 16.6, s * SW_, 0.5, "camo")
        m.box(hull, "fender_strip", (s * SW_ - 0.3, 16.8, -41.0), (s * SW_ + 0.3, 18.6, 47.0), "paint")
        tow_cable(m, hull, s * (SW_ + 0.5), 21.2, -36.0, 38.0)
        m.box(hull, "lifting_eye", (s * (SW_ - 2.0) - 0.5, 30.6, -40.0), (s * (SW_ - 2.0) + 0.5, 32.0, -38.0), "steel")
        m.decal(hull, "cross_hull", (s * SW_, 25.8, 6.0), (9.0, 9.0), "east" if s > 0 else "west", "decal_a")
    shovel(m, hull, (-SW_ - 0.6, 27.0, -30.0), (-SW_ - 0.6, 27.0, -14.0))
    axe(m, hull, -SW_ - 0.6, 24.5, 14.0, 24.0)
    m.box(hull, "track_tool", (SW_ + 0.2, 26.5, -26.0), (SW_ + 0.9, 27.4, 0.0), "steel")
    m.disc(hull, "jack", (0.0, 25.0, 50.0), 3.0, 10.0, "y", "paint_dk", q=2)
    # engine deck: centre hatch, fan grilles, intake grilles
    m.box(hull, "engine_hatch", (-7.0, 30.6, 22.0), (7.0, 31.2, 38.0), "paint", faces={"up": "hatch"})
    for s in (-1, 1):
        m.box(hull, "intake_grille", (s * 9.0, 30.6, 15.0), (s * 22.0, 31.0, 22.0), "paint", faces={"up": "grille"})
        for z in (28.0, 39.5):
            m.disc(hull, "fan_cover", (s * 16.0, 30.9, z), 9.0, 0.6, "y", "paint", q=4)
            m.box(hull, "fan_grille", (s * 16.0 - 3.6, 31.2, z - 3.6), (s * 16.0 + 3.6, 31.4, z + 3.6), "paint",
                  faces={"up": "fan"})
    # rear plate, exhausts with guards
    m.box(hull, "rear_plate", (-SW_, 18.6, 47.0), (SW_, 30.6, 48.4), "camo")
    m.box(hull, "lower_rear", (-16.6, 8.0, 46.0), (16.6, 18.6, 48.0), "paint")
    for s in (-1, 1):
        x = s * 9.5
        m.disc(hull, "exhaust_pipe", (x, 28.0, 50.0), 2.8, 14.0, "y", "rust", q=4)
        m.box(hull, "exhaust_guard", (x - 3.0, 21.0, 48.4), (x + 3.0, 35.4, 51.8), "paint_dk",
              faces={"south": "grille"})
        m.box(hull, "tail_light", (s * 22.0 - 1.0, 26.0, 48.4), (s * 22.0 + 1.0, 28.0, 49.4), "steel", faces={"south": "lamp"})
        m.slab_yz(hull, "rear_fender", (18.4, 48.4), (17.0, 51.0), s * 16.6, s * SW_, 0.4, "paint")

    # turret
    tz = -6.0
    TB = 30.6
    tur = m.group("turret", (0, TB, tz), root)
    m.disc(tur, "turret_ring", (0, TB + 0.4, tz), 30.0, 0.8, "y", "paint_dk")
    m.rrect(tur, "turret_wall", 0, tz + 2.0, 34.0, 40.0, TB, 43.2, 11.0, "camo")
    TF = tz + 2.0 - 20.0
    m.box(tur, "turret_front", (-15.0, TB, TF - 1.4), (15.0, 43.2, TF + 2.0), "camo")
    m.box(tur, "turret_roof", (-14.6, 43.2, TF + 1.0), (14.6, 43.8, tz + 18.0), "paint")
    # cupola (rear left), loader hatch (right), ventilator, smoke dischargers
    cx, cz = -8.6, tz + 8.0
    m.disc(tur, "cupola", (cx, 45.2, cz), 11.0, 2.8, "y", "camo")
    m.disc(tur, "cupola_vision", (cx, 47.0, cz), 10.4, 0.9, "y", "glass")
    m.disc(tur, "cupola_top", (cx, 47.8, cz), 11.0, 0.8, "y", "paint")
    hat = m.group("hatch_commander", (cx, 48.2, cz + 3.6), tur)
    m.disc(hat, "hatch", (cx, 48.45, cz), 7.4, 0.5, "y", "paint")
    lh = m.group("hatch_loader", (8.0, 43.8, tz - 2.0), tur)
    m.disc(lh, "hatch", (8.0, 44.1, tz - 6.0), 7.0, 0.6, "y", "paint")
    m.disc(tur, "ventilator", (0.0, 44.2, tz - 1.0), 3.0, 1.0, "y", "paint_dk", q=2)
    for s in (-1, 1):
        for k in range(3):
            m.box(tur, "smoke_discharger", (s * (14.5 + 0.0) - 0.7, 40.0 + k * 0.1, TF + 3.0 + k * 2.4 - 0.7),
                  (s * 14.5 + 0.7, 43.8 + k * 0.1, TF + 3.0 + k * 2.4 + 0.7), "paint_dk",
                  rot=(0, 0, s * (20 + k * 8)), origin=(s * 14.5, 40.0, TF + 3.0 + k * 2.4))
        # spare track links on the turret sides
        for k in range(3):
            m.box(tur, "spare_link", (s * 17.0 - 0.45, 33.0 + k * 2.6, tz - 8.0), (s * 17.0 + 0.45, 35.4 + k * 2.6, tz + 3.5),
                  "track")
        m.decal(tur, "number", (s * 17.0, 37.6, tz + 9.0), (8.5, 8.5), "east" if s > 0 else "west", "decal_b")
    # rear stowage bin
    m.rrect(tur, "stowage_bin", 0, tz + 25.2, 28.0, 7.0, 33.6, 41.4, 2.6, "camo", q=2)
    m.box(tur, "stowage_bin_lid", (-12.6, 41.4, tz + 22.2), (12.6, 41.9, tz + 28.2), "paint")
    # gun: 8.8 cm KwK 36 L/56 in the Walzenblende mantlet
    gy = 37.4
    gun = m.group("gun", (0, gy, TF + 2.0), tur)
    m.box(gun, "mantlet", (-13.4, 32.4, TF - 5.0), (13.4, 42.4, TF - 1.4), "camo")
    m.box(gun, "mantlet_lip", (-13.8, 31.8, TF - 2.6), (13.8, 43.0, TF - 1.4), "paint")
    m.box(gun, "gun_collar", (-4.4, 33.2, TF - 7.2), (4.4, 41.6, TF - 5.0), "camo")
    m.box(gun, "sight_port", (-8.2, 38.8, TF - 5.2), (-6.4, 40.4, TF - 4.9), "glass")
    m.box(gun, "sight_port", (-10.6, 38.8, TF - 5.2), (-8.8, 40.4, TF - 4.9), "glass")
    m.box(gun, "coax_mg_port", (6.4, 36.6, TF - 5.2), (7.6, 37.8, TF - 4.9), "steel")
    brl = m.group("barrel", (0, gy, TF - 7.2), gun)
    z = barrel(m, brl, [(3.0, 5.0, "paint"), (17.0, 3.8), (18.0, 3.3), (15.0, 3.0)], gy, z0=TF - 7.2)
    z = muzzle_brake(m, brl, 0, gy, z, 5.2, 6.2, "steel")
    muzzle_face(m, brl, 0, gy, z, 3.0)

    seat(m, tur, "seat_commander", (cx, 36.0, cz))
    seat(m, tur, "seat_gunner", (-7.0, 33.0, tz - 6.0))
    seat(m, tur, "seat_loader", (8.0, 33.0, tz))
    seat(m, root, "seat_driver", (-11.0, 22.0, -36.0))
    seat(m, root, "seat_radio_operator", (11.0, 22.0, -36.0))
    return m


# =========================================================================================
# T-34-85 (1944, ZiS-S-53), USSR
# =========================================================================================
def build_t34_85():
    m = Model("t34_85", "T-34-85", "su_4bo", seed=44,
              decals={"decal_a": ("number:white", "213"), "decal_b": ("red_star", "")})
    root = m.group("t34", (0, 0, 0))
    hull = m.group("hull", (0, 0, 0), root)

    XA, XB, T = 16.0, 24.0, 1.6
    idl = (-44.0, 9.4, 5.4)    # idler at the FRONT
    spr = (42.5, 9.8, 5.8)     # drive sprocket at the REAR
    WD = 13.3
    wy = WD / 2 + T
    wheels = [-33.5, -18.5, -1.0, 14.0, 29.0]
    tracks(m, root, XA, XB, [spr, idl] + [(z, wy, WD / 2) for z in wheels], 2.75, T)
    for side, s in SIDES:
        sus = m.group(f"suspension_{side}", (s * 20.0, 0, 0), root)
        sprocket(m, sus, f"sprocket_{side}", spr[0], spr[1], spr[2] * 2, XA, XB, s, teeth=10, mat="paint")
        idler(m, sus, f"idler_{side}", idl[0], idl[1], idl[2] * 2, XA + 0.4, XB - 0.4, s)
        for i, z in enumerate(wheels):
            road_wheel(m, sus, f"wheel_{side}_{i + 1}", z, wy, WD, XA + 0.6, XB - 0.6, s, disc="paint", hub="paint_dk")
            m.box(sus, "suspension_arm", (s * 15.0, wy - 1.0, z - 1.0), (s * 16.2, wy + 1.0, z + 4.5), "paint_dk")

    zof = lambda y: -49.0 + (y - 11.5) * 24.0 / 14.0   # glacis surface z at height y
    # lower hull
    m.box(hull, "lower_hull", (-15.4, 7.0, -46.0), (15.4, 17.2, 41.0), "paint")
    m.slab_yz(hull, "nose_lower", (11.5, -49.0), (6.8, -41.0), -15.4, 15.4, 1.4, "paint", inside=(12, -41))
    m.box(hull, "nose_fill", (-15.0, 7.2, -46.5), (15.0, 11.5, -41.0), "paint")
    m.box(hull, "nose_beam", (-15.6, 10.6, -49.6), (15.6, 12.2, -47.6), "paint_dk")
    # glacis: lower part between the tracks, upper part stepped to meet the sloped sides
    m.slab_yz(hull, "glacis_lower", (11.5, -49.0), (17.2, zof(17.2)), -15.4, 15.4, 1.6, "paint", inside=(14, -38))
    strips = [(17.2, 20.0, 23.4), (20.0, 23.0, 21.2), (23.0, 25.6, 19.0)]
    for (ya, yb, xw) in strips:
        m.slab_yz(hull, "glacis_upper", (ya, zof(ya)), (yb, zof(yb)), -xw, xw, 1.6, "paint", inside=(20, -20))
    fill_under_slope(m, hull, "glacis_fill", -15.0, 15.0, 11.5, 25.6, lambda y: zof(y) + 1.4, -24.0, steps=8)
    # sloped upper hull sides (40 deg)
    side_line = lambda y: 24.2 - (y - 17.2) * 6.0 / 8.4
    for s in (-1, 1):
        for (ya, yb, xw) in strips:
            m.slab_xy(hull, "side_plate", (s * side_line(ya), ya), (s * side_line(yb), yb),
                      zof(yb) + 0.8, 37.0, 1.4, "paint", inside=(0, 21))
            m.box(hull, "side_fill", (s * 15.0, ya, zof(yb) + 1.0), (s * (side_line(yb) - 0.6), yb, 37.0), "paint")
        m.box(hull, "fender", (s * 15.4, 16.8, zof(17.2)), (s * 24.4, 17.2, 37.0), "paint")
        m.slab_yz(hull, "front_fender", (17.2, zof(17.2)), (15.4, -51.0), s * 15.4, s * 24.4, 0.5, "paint")
        m.slab_yz(hull, "rear_fender", (17.2, 37.0), (15.6, 48.6), s * 15.4, s * 24.4, 0.5, "paint")
        # external fuel tanks on the sloped sides
        n = (8.4 / 10.33, 6.0 / 10.33)
        cxx = s * (side_line(21.3) + n[0] * 2.8)
        cyy = 21.3 + n[1] * 2.8
        for z0 in (-8.0, 7.0, 22.0):
            m.disc(hull, "fuel_tank", (cxx, cyy, z0 + 5.0), 4.8, 10.0, "z", "paint_dk", q=4)
            for dz in (1.6, 8.4):
                m.disc(hull, "fuel_tank_strap", (cxx, cyy, z0 + dz), 5.1, 0.6, "z", "steel", q=4)
        # desant hand rails
        m.box(hull, "hand_rail", (s * 18.9 - 0.3, 26.6, -14.0), (s * 18.9 + 0.3, 27.2, 30.0), "steel")
        for z in (-14.0, 8.0, 30.0):
            m.box(hull, "hand_rail_post", (s * 18.9 - 0.3, 25.6, z - 0.3), (s * 18.9 + 0.3, 26.8, z + 0.3), "steel")
    m.box(hull, "upper_hull", (-18.0, 17.2, -24.0), (18.0, 25.6, 37.0), "paint")
    m.box(hull, "upper_hull_roof", (-18.6, 25.0, zof(25.6) + 1.0), (18.6, 25.6, 37.0), "paint")
    # glacis fittings: driver's hatch, bow MG, headlight, tow hooks, spare links
    m.slab_yz(hull, "driver_hatch", (18.8 + 0.7, zof(18.8) - 0.4), (24.4 + 0.7, zof(24.4) - 0.4), -11.0, -2.0, 0.8, "paint",
              faces={"up": "hatch"})
    m.box(hull, "driver_periscope", (-9.0, 24.6, zof(24.6) - 1.6), (-4.0, 25.8, zof(24.6) - 0.6), "steel",
          faces={"north": "glass"})
    yb_ = 20.0
    m.disc(hull, "bow_mg_armour", (8.5, yb_, zof(yb_) - 0.4), 4.4, 1.8, "z", "paint_dk")
    m.box(hull, "bow_mg_barrel", (8.15, yb_ - 0.35, zof(yb_) - 5.6), (8.85, yb_ + 0.35, zof(yb_) - 1.0), "steel")
    m.disc(hull, "headlight", (-13.0, 22.4, zof(22.4) - 1.4), 2.6, 2.4, "z", "steel", q=4)
    m.box(hull, "headlight_lens", (-13.9, 21.5, zof(22.4) - 2.7), (-12.1, 23.3, zof(22.4) - 2.6), "lamp")
    for x in (-11.0, 11.0):
        m.box(hull, "tow_hook", (x - 1.0, 9.0, -50.4), (x + 1.0, 11.2, -48.8), "steel")
    # engine deck and sloped rear
    m.box(hull, "engine_hatch", (-7.0, 25.6, 14.0), (7.0, 26.2, 30.0), "paint", faces={"up": "hatch"})
    for s in (-1, 1):
        m.box(hull, "intake_grille", (s * 8.5, 25.6, 8.0), (s * 16.5, 26.0, 34.0), "paint", faces={"up": "grille"})
    m.slab_yz(hull, "rear_upper", (25.6, 37.0), (15.4, 45.8), -18.6, 18.6, 1.4, "paint", inside=(20, 36))
    fill_under_slope(m, hull, "rear_fill", -18.0, 18.0, 15.4, 25.6, lambda y: 37.0 + (25.6 - y) * 8.8 / 10.2 - 1.2, 36.0, steps=6)
    m.slab_yz(hull, "rear_lower", (15.4, 45.8), (7.0, 40.0), -15.4, 15.4, 1.4, "paint", inside=(12, 40))
    m.disc(hull, "transmission_hatch", (0.0, 21.4, 41.8), 10.0, 1.0, "z", "paint_dk", q=4)
    for s in (-1, 1):
        m.disc(hull, "exhaust", (s * 9.5, 17.2, 46.6), 2.8, 3.4, "z", "rust", q=4)
        m.box(hull, "exhaust_armour", (s * 9.5 - 2.4, 19.0, 45.0), (s * 9.5 + 2.4, 19.6, 48.0), "paint")
        m.disc(hull, "smoke_drum", (s * 8.0, 11.0, 47.2), 5.0, 8.0, "x", "paint_dk", q=4)
        m.box(hull, "spare_link", (s * 20.0 - 4.0, 16.4, 41.0), (s * 20.0 + 4.0, 17.4, 44.0), "track")
    m.decal(hull, "star_rear", (0.0, 21.4, 42.3), (6.0, 6.0), "south", "decal_b")
    shovel(m, hull, (-21.5, 17.2, -4.0 - 26.0), (-21.5, 17.2, -12.0))

    # turret (1944 pattern, large cast)
    tz = -10.0
    TB = 25.6
    tur = m.group("turret", (0, TB, tz), root)
    m.disc(tur, "turret_ring", (0, TB + 0.4, tz), 28.0, 0.8, "y", "paint_dk")
    m.rrect(tur, "turret_cast", 0, tz + 1.5, 31.0, 36.0, TB + 0.4, 29.6, 6.5, "paint")
    m.rrect(tur, "turret_cast", 0, tz + 2.0, 30.0, 37.0, 29.6, 33.6, 8.5, "paint")
    m.rrect(tur, "turret_cast", 0, tz + 2.0, 26.0, 32.0, 33.6, 36.4, 8.5, "paint")
    m.box(tur, "turret_roof", (-11.0, 36.2, tz - 11.0), (11.0, 36.8, tz + 14.0), "paint_dk")
    TF = tz + 1.5 - 18.0
    m.box(tur, "gun_embrasure", (-9.0, 27.0, TF - 0.6), (9.0, 35.0, TF + 2.0), "paint")
    cx, cz = -6.8, tz + 7.0
    m.disc(tur, "cupola", (cx, 38.2, cz), 10.6, 3.2, "y", "paint")
    m.disc(tur, "cupola_vision", (cx, 39.8, cz), 10.2, 1.0, "y", "glass")
    m.disc(tur, "cupola_top", (cx, 40.6, cz), 10.6, 0.8, "y", "paint")
    hat = m.group("hatch_commander", (cx + 3.6, 41.0, cz), tur)
    m.disc(hat, "hatch", (cx, 41.25, cz), 7.4, 0.5, "y", "paint_lt")
    lh = m.group("hatch_loader", (6.5, 36.8, cz + 3.0), tur)
    m.disc(lh, "hatch", (6.5, 37.1, cz), 6.4, 0.6, "y", "paint_lt")
    for x, z in ((-2.0, tz + 12.0), (3.0, tz + 12.0)):
        m.disc(tur, "ventilator_dome", (x, 37.2, z), 3.2, 1.4, "y", "paint_dk", q=4)
    m.box(tur, "periscope", (5.0, 36.8, tz - 8.0), (8.0, 38.0, tz - 6.6), "steel", faces={"north": "glass"})
    for s in (-1, 1):
        m.box(tur, "lifting_hook", (s * 12.4 - 0.5, 33.4, tz - 6.0), (s * 12.4 + 0.5, 35.2, tz - 4.0), "steel")
        m.box(tur, "turret_grab_rail", (s * 15.9 - 0.3, 27.4, tz - 4.0), (s * 15.9 + 0.3, 28.0, tz + 9.0), "steel")
        m.decal(tur, "number", (s * 15.02, 31.6, tz + 2.0), (8.0, 8.0), "east" if s > 0 else "west", "decal_a")
    # gun: 85 mm ZiS-S-53
    gy = 31.0
    gun = m.group("gun", (0, gy, TF + 2.0), tur)
    m.box(gun, "mantlet", (-7.2, 27.4, TF - 3.8), (7.2, 34.6, TF - 0.6), "paint")
    m.disc(gun, "mantlet_round", (-7.2, gy, TF - 2.2), 7.2, 3.2, "z", "paint", q=4)
    m.disc(gun, "mantlet_round", (7.2, gy, TF - 2.2), 7.2, 3.2, "z", "paint", q=4)
    m.box(gun, "gun_collar", (-3.6, 28.0, TF - 6.6), (3.6, 34.0, TF - 3.8), "paint")
    m.box(gun, "coax_mg", (4.4, 30.0, TF - 6.0), (5.2, 30.8, TF - 3.8), "steel")
    m.box(gun, "sight_port", (-5.6, 32.0, TF - 4.0), (-4.2, 33.2, TF - 3.7), "glass")
    brl = m.group("barrel", (0, gy, TF - 6.6), gun)
    z = barrel(m, brl, [(3.0, 4.2, "paint"), (10.0, 3.1), (20.0, 2.8), (18.0, 2.55), (1.8, 3.0)], gy, z0=TF - 6.6)
    muzzle_face(m, brl, 0, gy, z, 2.55)

    seat(m, tur, "seat_commander", (cx, 30.0, cz))
    seat(m, tur, "seat_gunner", (-6.0, 28.0, tz - 5.0))
    seat(m, tur, "seat_loader", (6.0, 28.0, tz))
    seat(m, root, "seat_driver", (-6.5, 18.0, -32.0))
    seat(m, root, "seat_radio_operator", (8.5, 18.0, -32.0))
    return m


ALL = {
    "m4a3_sherman": build_sherman,
    "panzer_iv_h": build_panzer4,
    "tiger_i": build_tiger,
    "t34_85": build_t34_85,
}
