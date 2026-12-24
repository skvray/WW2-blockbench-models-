"""WW2 tank models. Each build_* function returns a bbgen.Model. 16 units = 1 m, front = -Z."""
import math

import numpy as np

import animations
from bbgen import Model, rx
from turrets import turret_sherman, turret_panzer4, turret_tiger, turret_t34_85
from parts import (SIDES, road_wheel, sprocket, idler, roller, tracks, fill_under_slope, seat, jerrycan, shovel,
                   axe, tow_cable)


# =========================================================================================
# M4A3 Sherman (75 mm), USA
# =========================================================================================
def build_sherman():
    m = Model("m4a3_sherman", "M4A3 Sherman (75mm)", "us_od", seed=41,
              decals={"decal_a": "us_star_circle", "decal_b": "us_star"})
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
    axe(m, hull, -W - 0.4, 21.8, 6.0, 16.0)
    tow_cable(m, hull, W + 0.4, 20.3, 8.0, 42.0)
    m.box(hull, "crowbar", (W + 0.2, 28.4, 4.0), (W + 0.8, 29.0, 22.0), "steel")
    # lifting eyes
    for x, z in ((-W + 1.5, -26.0), (W - 1.5, -26.0), (-W + 1.5, 42.0), (W - 1.5, 42.0)):
        m.box(hull, "lifting_eye", (x - 0.5, 30.0, z - 1.0), (x + 0.5, 31.4, z + 1.0), "steel")
    # national insignia (hull sides, engine deck air recognition star)
    for s, face in ((-1, "west"), (1, "east")):
        m.decal(hull, "star_hull", (s * W, 24.8, 31.0), (8.6, 8.6), face, "decal_a")
    # strip between the two grilles so the deck star lies on a continuous surface
    m.box(hull, "engine_deck_centre", (-2.5, 30.3, 26.0), (2.5, 30.7, 41.5), "paint_dk")
    m.decal(hull, "star_deck", (0, 30.7, 34.0), (10.0, 10.0), "up", "decal_a")

    turret_sherman(m, root)

    seat(m, root, "seat_driver", (-8.0, 22.0, -24.0))
    seat(m, root, "seat_codriver", (8.0, 22.0, -24.0))
    animations.tank(m, depression=10, elevation=25, recoil=5)
    return m



# =========================================================================================
# Panzerkampfwagen IV Ausf. H, Germany
# =========================================================================================
def build_panzer4():
    m = Model("panzer_iv_h", "Panzerkampfwagen IV Ausf. H", "de_dunkelgelb", seed=42,
              decals={"decal_a": "balkenkreuz"})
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
    m.disc(hull, "headlight", (-17.5, 19.4, -38.0), 2.8, 2.4, "z", "steel", q=4)
    m.box(hull, "headlight_lens", (-18.4, 18.5, -39.3), (-16.6, 20.3, -39.2), "lamp")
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

    turret_panzer4(m, root)

    seat(m, root, "seat_driver", (-9.0, 20.0, -28.0))
    seat(m, root, "seat_radio_operator", (9.0, 20.0, -28.0))
    animations.tank(m, depression=8, elevation=20, recoil=8)
    return m


# =========================================================================================
# Panzerkampfwagen VI Tiger Ausf. E (mid production), Germany
# =========================================================================================
def build_tiger():
    m = Model("tiger_i", "Panzerkampfwagen VI Tiger Ausf. E", "de_dunkelgelb", seed=43,
              decals={"decal_a": "balkenkreuz"})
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
        tow_cable(m, hull, s * (SW_ + 0.4), 21.2, -36.0, 38.0)
        m.box(hull, "lifting_eye", (s * (SW_ - 2.0) - 0.5, 30.6, -40.0), (s * (SW_ - 2.0) + 0.5, 32.0, -38.0), "steel")
        m.decal(hull, "cross_hull", (s * SW_, 25.8, 6.0), (9.0, 9.0), "east" if s > 0 else "west", "decal_a")
    shovel(m, hull, (-SW_ - 0.6, 27.0, -30.0), (-SW_ - 0.6, 27.0, -14.0))
    axe(m, hull, -SW_ - 0.4, 24.5, 14.0, 24.0)
    m.box(hull, "track_tool", (SW_, 26.5, -26.0), (SW_ + 0.7, 27.4, 0.0), "steel")
    m.disc(hull, "jack", (0.0, 25.0, 49.9), 3.0, 10.0, "y", "paint_dk", q=2)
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

    turret_tiger(m, root)

    seat(m, root, "seat_driver", (-11.0, 22.0, -36.0))
    seat(m, root, "seat_radio_operator", (11.0, 22.0, -36.0))
    animations.tank(m, depression=8, elevation=15, recoil=9)
    return m


# =========================================================================================
# T-34-85 (1944, ZiS-S-53), USSR
# =========================================================================================
def build_t34_85():
    m = Model("t34_85", "T-34-85", "su_4bo", seed=44,
              decals={"decal_b": "red_star"})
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
    # the round transmission hatch (and the star on it) lie flat on the sloped upper rear plate
    tilt = -math.degrees(math.atan2(8.8, 10.2))
    Rt = rx(tilt)
    n = Rt @ np.array([0.0, 0.0, 1.0])
    surf = np.array([0.0, 21.4, 37.0 + (25.6 - 21.4) * 8.8 / 10.2])
    # an octagon from overlapping rectangles whose corners lie on its slanted edges, all tilted
    # the same way only, so the lightweight model needs no extra display for it
    r = 5.0
    for a in (r, 0.854 * r, r / math.sqrt(2)):
        b = r * math.sqrt(2) - a
        for size in [(2 * a, 2 * b)] + ([(2 * b, 2 * a)] if abs(a - b) > 1e-6 else []):
            m.obox(hull, "transmission_hatch", tuple(surf + 0.5 * n), size + (1.0,), Rt, "paint_dk")
    for s in (-1, 1):
        m.disc(hull, "exhaust", (s * 9.5, 17.2, 46.6), 2.8, 3.4, "z", "rust", q=4)
        m.box(hull, "exhaust_armour", (s * 9.5 - 2.4, 19.0, 45.0), (s * 9.5 + 2.4, 19.6, 48.0), "paint")
        m.disc(hull, "smoke_drum", (s * 8.0, 11.0, 47.2), 5.0, 8.0, "x", "paint_dk", q=4)
        m.box(hull, "spare_link", (s * 20.0 - 4.0, 16.4, 41.0), (s * 20.0 + 4.0, 17.4, 44.0), "track")
    m.decal(hull, "star_rear", tuple(surf + 1.0 * n), (6.0, 6.0), "south", "decal_b", rot=(tilt, 0, 0))
    shovel(m, hull, (-21.5, 17.2, -4.0 - 26.0), (-21.5, 17.2, -12.0))

    turret_t34_85(m, root)

    seat(m, root, "seat_driver", (-6.5, 18.0, -32.0))
    seat(m, root, "seat_radio_operator", (8.5, 18.0, -32.0))
    animations.tank(m, depression=5, elevation=22, recoil=5)
    return m


ALL = {
    "m4a3_sherman": build_sherman,
    "panzer_iv_h": build_panzer4,
    "tiger_i": build_tiger,
    "t34_85": build_t34_85,
}
