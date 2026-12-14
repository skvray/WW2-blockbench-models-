"""
The aircraft. Dimensions are written in metres in the level-flight frame (thrust line at y = 0,
spinner tip at z = 0, z increasing towards the tail, +x = starboard) and converted to Blockbench
units with mm(). sit_on_ground() then pitches the model onto its wheels.
"""
import math

import animations
from aircraft import (_interp, bows, exhausts, gun, loft, main_gear, mm, pitot, planform, propeller, side_decal,
                      sit_on_ground, spinner, surface, tail_wheel, wing_bottom, wing_decal)
from bbgen import Model


def M(*v):
    return tuple(mm(x) for x in v)


def st_m(rows):
    """Loft stations in metres (z, a, top, bot[, material]) -> units."""
    return [tuple(mm(x) for x in r[:4]) + tuple(r[4:]) for r in rows]


def elliptic(c_root, s_tip, s):
    return c_root * math.sqrt(max(0.0, 1 - (s / s_tip) ** 2))


class Airframe:
    """Bones shared by every aircraft:

    plane (root: ground attitude, pivot under the main wheels)
    |- fuselage, canopy (sliding hood), propeller (spins about Z)
    |- wing_left / wing_right (dihedral) -> aileron_*, gear_* -> wheel_*
    |- tail -> elevator, rudder, tailwheel -> wheel_tail
    |- seat_pilot, muzzle_* markers
    """

    def __init__(self, ident, title, palette, decals, seed):
        self.m = Model(ident, title, palette, decals, seed)
        m = self.m
        self.root = m.group("plane", (0, 0, 0))
        self.fus = m.group("fuselage", (0, 0, 0), self.root)

    def wings(self, st, top, dihedral, root_s, ail, mat="camo", le_mat=None, le_range=None, origin_z=0.0):
        """st: right-wing stations (s>0) in units. Builds both wings (left mirrored)."""
        m = self.m
        self.wing_st, self.wing_top, self.ail = st, top, ail
        self.wing = {}
        for side in (-1, 1):
            sname = "left" if side < 0 else "right"
            g = m.group(f"wing_{sname}", (side * root_s, top, origin_z), self.root, rotation=(0, 0, side * dihedral))
            ag = m.group(f"aileron_{sname}", (side * ail[0], top - 1.0, origin_z), g)
            sst = [(side * s, le, te, th) for (s, le, te, th) in st]
            surface(m, g, "wing", sst, mat, "x", top=top,
                    cs=dict(s0=side * ail[0], s1=side * ail[1], frac=ail[2], group=ag, name="aileron"),
                    le_mat=le_mat, le_range=le_range)
            # hinge line of the aileron bone at its mid-span
            smid = (ail[0] + ail[1]) / 2
            _, le, te, th = _interp(st, smid)
            ag.origin = [side * smid, top - th * 0.4, te - ail[2] * (te - le)]
            self.wing[side] = g
        return self.wing

    def tail(self, tp_st, tp_mid, elev_frac, fin_st, fin_mid_x, rudder, mat="camo", elev_s0=1.2):
        m = self.m
        g = m.group("tail", (0, tp_mid, tp_st[0][1]), self.root)
        _, le, te, _ = tp_st[0]
        el = m.group("elevator", (0, tp_mid, te - elev_frac * (te - le)), g)
        for side in (-1, 1):
            sst = [(side * s, le_, te_, th) for (s, le_, te_, th) in tp_st]
            surface(m, g, "tailplane", sst, mat, "x", mid=tp_mid,
                    cs=dict(s0=side * elev_s0, s1=side * tp_st[-2][0], frac=elev_frac, group=el, name="elevator"))
        lo, hi, frac = rudder
        _, le, te, _ = _interp(fin_st, (lo + hi) / 2)
        rg = m.group("rudder", (fin_mid_x, (lo + hi) / 2, te - frac * (te - le)), g)
        surface(m, g, "fin", fin_st, mat, "y", mid=fin_mid_x,
                cs=dict(s0=lo, s1=hi, frac=frac, group=rg, name="rudder"))
        # hinge on the rudder's leading edge at the bottom station
        _, le0, te0, _ = _interp(fin_st, lo)
        rg.origin = [fin_mid_x, lo, te0 - frac * (te0 - le0)]
        self.tail_g, self.rudder, self.elevator = g, rg, el
        return g

    def finish(self, gear):
        """gear: 'out' or 'in', the way the main wheels fold (for the starter animations)."""
        m = self.m
        self.angle = sit_on_ground(m, self.root)
        animations.aircraft(m, gear)
        return m


def fin_decal(m, g, name, fin_st, y, z, size, mat, hinge_frac):
    """Marking on both sides of a constant-thickness fin, kept ahead of the rudder hinge.
    z=None centres it in the usable chord; raises if it does not fit."""
    w, h = size
    fwd, aft = -1e9, 1e9
    for yy in (y - h / 2, y, y + h / 2):
        _, le, te, th = _interp(fin_st, yy)
        fwd, aft = max(fwd, le + 1.5), min(aft, te - hinge_frac * (te - le) - 0.5)
    if z is None:
        z = (fwd + aft) / 2
    if not (fwd <= z - w / 2 and z + w / 2 <= aft):
        raise ValueError(f"{name}: fin marking does not fit ({fwd:.1f}..{aft:.1f})")
    th = fin_st[0][3]
    for side in (-1, 1):
        m.decal(g, name, (side * th / 2, y, z), (w, h), "east" if side > 0 else "west", mat)


# ========================================================================================
# Supermarine Spitfire LF Mk IXc
# ========================================================================================

def build_spitfire():
    A = Airframe("spitfire_mk9", "Supermarine Spitfire LF Mk IXc", "raf_day",
                 {"decal_a": "raf_c1", "decal_b": "raf_b", "decal_c": "fin_flash", "decal_d": "raf_c"}, seed=61)
    m = A.m
    K = 0.22
    fus = st_m([
        (0.62, 0.36, 0.36, -0.40),
        (1.00, 0.40, 0.42, -0.50),
        (1.70, 0.43, 0.46, -0.58),
        (2.40, 0.44, 0.48, -0.64),
        (2.75, 0.44, 0.50, -0.66),
        (4.30, 0.42, 0.50, -0.62),
        (5.00, 0.38, 0.47, -0.54),
        (5.30, 0.36, 0.46, -0.50),
        (6.20, 0.30, 0.42, -0.40),
        (6.75, 0.25, 0.39, -0.31, "accent"),     # Sky fuselage band
        (7.05, 0.22, 0.38, -0.26),
        (7.90, 0.14, 0.33, -0.12),
        (8.60, 0.09, 0.30, 0.00),
        (9.02, 0.05, 0.28, 0.08),
    ])
    loft(m, A.fus, "fuselage", fus, k=K)
    m.split_y = mm(-0.36)
    # anti-glare / canopy fairing behind the hood
    loft(m, A.fus, "canopy_fairing", st_m([(4.22, 0.30, 0.84, 0.40), (4.60, 0.26, 0.76, 0.40),
                                           (5.40, 0.15, 0.50, 0.40)]), k=0.4)
    # windscreen (fixed) and sliding hood
    loft(m, A.fus, "windscreen", st_m([(2.80, 0.27, 0.52, 0.40, "glass"), (3.12, 0.30, 0.84, 0.40)]), "glass", k=0.4)
    loft(m, A.fus, "windscreen_frame", st_m([(3.10, 0.315, 0.86, 0.40), (3.16, 0.315, 0.86, 0.40)]), "camo", k=0.42)
    hood = m.group("canopy", M(0, 0.86, 3.16), A.fus)
    loft(m, hood, "canopy_glass", st_m([(3.16, 0.30, 0.86, 0.42), (4.14, 0.30, 0.86, 0.42)]), "glass", k=0.45)
    loft(m, hood, "canopy_frame", st_m([(4.14, 0.315, 0.875, 0.42), (4.24, 0.315, 0.875, 0.42)]), "camo", k=0.45)
    m.boxc(hood, "canopy_rail", M(0, 0.86, 3.65), M(0.04, 0.03, 0.98), "camo")
    m.group("seat_pilot", M(0, 0.10, 3.75), A.fus)
    m.box(A.fus, "head_armour", M(-0.16, 0.48, 4.08), M(0.16, 0.80, 4.12), "paint_dk")
    # nose: exhausts, carburettor intake
    for side in (-1, 1):
        exhausts(m, A.fus, side, mm(0.98), mm(1.80), 6, mm(0.13), mm(0.415), length=mm(0.11))
    m.box(A.fus, "carb_intake", M(-0.13, -0.74, 1.55), M(0.13, -0.56, 2.45), "under",
          faces={"north": "intake"})
    # mast and aerial wire
    m.beam(A.fus, "aerial_mast", M(0, 0.55, 5.05), M(0, 0.98, 5.24), mm(0.05), mm(0.10), "camo")
    m.beam(A.fus, "aerial_wire", M(0, 0.97, 5.24), M(0, 1.42, 8.84), 0.25, 0.25, "cable")

    # propeller: Rotol four-blade, 3.27 m
    prop = m.group("propeller", M(0, 0, 0.40), A.root)
    spinner(m, prop, "spinner", [(mm(z), mm(d)) for z, d in
                                 [(0, 0.06), (0.08, 0.24), (0.18, 0.40), (0.32, 0.56), (0.48, 0.68), (0.64, 0.74)]],
            0, "accent")
    propeller(m, prop, 0, mm(0.40), 4, mm(3.27), mm(0.26), mm(0.30), tip="yellow", start=45)

    # wings: elliptical, 11.23 m span, 6 deg dihedral
    top = mm(-0.40)
    cr, stip = 2.54, 5.66

    def le_fn(s, c):
        return mm(2.30) + 0.30 * (mm(cr) - c)
    pts = [0.30, 0.9, 1.6, 2.3, 3.0, 3.6, 4.2, 4.7, 5.1, 5.40, 5.58]
    wst = planform([mm(p) for p in pts], lambda s: mm(elliptic(cr, stip, s / 16)), le_fn,
                   lambda s: mm(0.33 - (0.33 - 0.09) * (s / 16 - 0.30) / (5.58 - 0.30)))
    wings = A.wings(wst, top, 6.0, mm(0.30), (mm(3.35), mm(5.05), 0.24))
    for side, g in wings.items():
        sn = "left" if side < 0 else "right"
        # radiator under each wing
        s0, s1 = mm(1.25), mm(1.85)
        _, le, te, th = _interp(wst, (s0 + s1) / 2)
        yb = wing_bottom(wst, top, s1)
        m.box(g, "radiator", (side * s0, yb - mm(0.26), le + mm(0.55)), (side * s1, yb + 1, te - mm(0.55)), "under",
              faces={"north": "intake"})
        m.box(g, "radiator_flap", (side * s0, yb - mm(0.24), te - mm(0.58)), (side * s1, yb - mm(0.10), te - mm(0.30)),
              "under")
        # Hispano cannon with fairing, two .303 Brownings
        sc = mm(1.95)
        _, le, te, th = _interp(wst, sc)
        y = top - th * 0.55
        m.tube(g, "cannon_fairing", (side * sc, y, le + 2), (side * sc, y, le - mm(0.28)), mm(0.13), "camo")
        gun(m, g, f"muzzle_cannon_{sn}", (side * sc, y, le - mm(0.25)), (side * sc, y, le - mm(0.62)), mm(0.06))
        for k, s in enumerate((mm(2.75), mm(3.05))):
            _, le, te, th = _interp(wst, s)
            gun(m, g, f"muzzle_mg{k + 1}_{sn}", (side * s, top - th * 0.5, le + 1), (side * s, top - th * 0.5, le - 0.9),
                mm(0.04), "paint_dk")
        wing_decal(m, g, f"roundel_top_{sn}", [(side * s, *r) for s, *r in wst], top, side * mm(3.25), mm(3.12),
                   (mm(1.00), mm(1.00)), "up", "decal_b", ail=A.ail)
        wing_decal(m, g, f"roundel_under_{sn}", [(side * s, *r) for s, *r in wst], top, side * mm(3.25), mm(3.12),
                   (mm(0.85), mm(0.85)), "down", "decal_d", ail=A.ail)
        main_gear(m, g, side, M(side * 0.70, -0.62, 2.42), M(side * 0.86, -1.55, 2.18), mm(0.66), mm(0.17))
    # pitot under the left wing
    gl = wings[-1]
    pitot(m, gl, [(-s, *r) for s, *r in wst], top, -mm(4.3))

    # tail
    tp = planform([mm(p) for p in (0.0, 0.6, 1.0, 1.3, 1.5, 1.62)],
                  lambda s: mm(elliptic(0.98, 1.66, s / 16)), lambda s, c: mm(8.30) + 0.35 * (mm(0.98) - c),
                  lambda s: mm(0.12))
    fin = [(mm(y), mm(le), mm(te), mm(0.11)) for y, le, te in
           [(0.02, 8.60, 9.47), (0.30, 8.30, 9.47), (0.62, 8.44, 9.47), (0.92, 8.60, 9.44), (1.16, 8.76, 9.36),
            (1.34, 8.92, 9.24), (1.45, 9.05, 9.12)]]
    A.tail(tp, mm(0.14), 0.38, fin, 0.0, (mm(0.05), mm(1.40), 0.46))
    fin_decal(m, A.tail_g, "fin_flash", fin, mm(0.625), mm(8.78), (mm(0.24), mm(0.45)), "decal_c", 0.46)
    for side in (-1, 1):
        side_decal(m, A.fus, f"roundel_{'left' if side < 0 else 'right'}", fus, mm(5.75), mm(0.01), (mm(0.64), mm(0.64)),
                   side, "decal_a", k=K)
    tail_wheel(m, A.tail_g, M(0, 0.02, 8.42), M(0, -0.36, 8.55), mm(0.30))
    return A.finish(gear="out")


# ----------------------------------------------------------------------------------------
# helpers shared by the remaining aircraft
# ----------------------------------------------------------------------------------------

def straight_wing(c_root, c_tip, half_span, le_root, sweep_frac, th_root, th_tip, pts, tip_round=True):
    """Tapered wing stations (units). sweep_frac: share of the chord reduction taken at the leading
    edge (1 = straight trailing edge). The last two stations round off the tip."""
    s_tip = pts[-1]

    def chord(s):
        c = c_root + (c_tip - c_root) * s / half_span
        if tip_round and s > half_span - 0.35:
            c *= math.sqrt(max(0.05, 1 - ((s - (half_span - 0.35)) / 0.40) ** 2))
        return c

    rows = []
    for s in pts:
        c = chord(s)
        c_lin = c_root + (c_tip - c_root) * s / half_span
        le = le_root + sweep_frac * (c_root - c_lin) + (c_lin - c) * 0.5
        th = th_root + (th_tip - th_root) * s / s_tip
        rows.append((mm(s), mm(le), mm(le + c), mm(th)))
    return rows


def tail_planform(c_root, c_tip, half_span, le_root, th, pts, sweep_frac=0.6):
    rows = []
    for s in pts:
        c = c_root + (c_tip - c_root) * s / half_span
        if s > half_span - 0.25:
            c *= math.sqrt(max(0.1, 1 - ((s - (half_span - 0.25)) / 0.28) ** 2))
        le = le_root + sweep_frac * (c_root - (c_root + (c_tip - c_root) * s / half_span))
        rows.append((mm(s), mm(le), mm(le + c), mm(th)))
    return rows


def fin_rows(rows, th):
    return [(mm(y), mm(le), mm(te), mm(th)) for y, le, te in rows]


def cowl_muzzles(m, g, x, y, z):
    """Empty marker bones where the cowl machine guns fire (metres)."""
    for side in (-1, 1):
        m.group(f"muzzle_cowl_{'left' if side < 0 else 'right'}", M(side * x, y, z), g)


def wing_guns(m, A, side, spans, d, mat="steel", stick=0.30, prefix="mg"):
    sn = "left" if side < 0 else "right"
    for k, s in enumerate(spans):
        _, le, te, th = _interp(A.wing_st, mm(s))
        y = A.wing_top - th * 0.5
        label = f"{prefix}{k + 1}" if len(spans) > 1 else prefix
        gun(m, A.wing[side], f"muzzle_{label}_{sn}", (side * mm(s), y, le + 1.5),
            (side * mm(s), y, le - mm(stick)), mm(d), mat)


# ========================================================================================
# North American P-51D Mustang
# ========================================================================================

def build_p51d():
    A = Airframe("p51d_mustang", "North American P-51D Mustang", "usaaf_nmf",
                 {"decal_a": "us_star_bar"}, seed=62)
    m = A.m
    K = 0.22
    fus = st_m([
        (0.80, 0.34, 0.34, -0.36, "accent"),      # red nose band
        (1.05, 0.37, 0.39, -0.46),
        (2.00, 0.40, 0.44, -0.56),
        (2.70, 0.42, 0.46, -0.60),
        (3.30, 0.43, 0.48, -0.62),
        (4.10, 0.43, 0.50, -0.64),
        (4.90, 0.40, 0.50, -0.62),
        (5.60, 0.36, 0.45, -0.58),
        (6.40, 0.30, 0.39, -0.50),
        (7.30, 0.22, 0.33, -0.38),
        (8.20, 0.14, 0.28, -0.24),
        (9.00, 0.09, 0.25, -0.10),
        (9.45, 0.06, 0.24, -0.02),
    ])
    loft(m, A.fus, "fuselage", fus, k=K, top_mat=(mm(1.05), mm(3.30), "paint_dk"))
    m.split_y = mm(-0.62)
    # belly radiator scoop
    scoop = st_m([(4.20, 0.21, -0.52, -0.86), (4.70, 0.24, -0.52, -0.90), (5.70, 0.24, -0.52, -0.88),
                  (6.50, 0.18, -0.48, -0.72), (7.00, 0.10, -0.44, -0.50)])
    loft(m, A.fus, "belly_scoop", scoop, k=0.3)
    m.box(A.fus, "scoop_intake", M(-0.17, -0.84, 4.19), M(0.17, -0.58, 4.25), "paint_dk", faces={"north": "intake"})
    m.box(A.fus, "scoop_exit_flap", M(-0.16, -0.66, 6.95), M(0.16, -0.60, 7.30), "paint")
    # chin carburettor intake
    m.box(A.fus, "carb_intake", M(-0.10, -0.60, 0.95), M(0.10, -0.42, 1.85), "paint", faces={"north": "intake"})
    # bubble canopy
    ws = st_m([(3.30, 0.26, 0.50, 0.40), (3.62, 0.28, 0.85, 0.40)])
    loft(m, A.fus, "windscreen", ws, "glass", k=0.4)
    bows(m, A.fus, "windscreen_frame", ws, [mm(3.30) + 0.5, mm(3.62) - 0.5], "paint", k=0.4)
    hood = m.group("canopy", M(0, 0.86, 3.66), A.fus)
    hs = st_m([(3.64, 0.29, 0.88, 0.42), (4.40, 0.30, 0.90, 0.42), (4.95, 0.24, 0.78, 0.42), (5.35, 0.12, 0.54, 0.42)])
    loft(m, hood, "canopy_glass", hs, "glass", k=0.5)
    bows(m, hood, "canopy_frame", hs, [mm(3.64) + 0.5], "paint", k=0.5)
    for side in (-1, 1):
        m.box(hood, "canopy_rail", (side * mm(0.30) - 0.4, mm(0.40), mm(3.64)), (side * mm(0.30) + 0.4, mm(0.50), mm(5.30)),
              "paint")
    m.group("seat_pilot", M(0, 0.12, 4.25), A.fus)
    m.box(A.fus, "head_armour", M(-0.17, 0.48, 4.66), M(0.17, 0.80, 4.70), "paint_dk")
    for side in (-1, 1):
        exhausts(m, A.fus, side, mm(1.25), mm(2.30), 6, mm(0.17), mm(0.395), length=mm(0.11))
    m.beam(A.fus, "aerial_mast", M(0, 0.47, 5.70), M(0, 0.78, 5.86), mm(0.04), mm(0.12), "paint")

    prop = m.group("propeller", M(0, 0, 0.55), A.root)
    spinner(m, prop, "spinner", [(mm(z), mm(d)) for z, d in
                                 [(0, 0.06), (0.10, 0.22), (0.24, 0.40), (0.40, 0.54), (0.60, 0.64), (0.80, 0.68)]],
            0, "accent")
    propeller(m, prop, 0, mm(0.55), 4, mm(3.40), mm(0.30), mm(0.30), tip="yellow", start=45)

    top = mm(-0.30)
    pts = [0.35, 0.9, 1.6, 2.3, 3.0, 3.7, 4.4, 5.0, 5.35, 5.58]
    wst = straight_wing(2.66, 1.27, 5.64, 2.85, 0.85, 0.40, 0.15, pts)
    wings = A.wings(wst, top, 5.0, mm(0.35), (mm(3.30), mm(5.40), 0.24))
    for side, g in wings.items():
        wing_guns(m, A, side, (2.25, 2.48, 2.71), 0.05)
        main_gear(m, g, side, M(side * 1.62, -0.64, 3.40), M(side * 1.80, -1.62, 3.08), mm(0.69), mm(0.19))
    wst_l = [(-s, *r) for s, *r in wst]
    wing_decal(m, wings[-1], "star_top_left", wst_l, top, -mm(3.75), None, (mm(1.30), mm(0.65)), "up", "decal_a",
               ail=A.ail)
    wing_decal(m, wings[1], "star_under_right", wst, top, mm(3.75), None, (mm(1.30), mm(0.65)), "down", "decal_a",
               ail=A.ail)
    pitot(m, wings[1], wst, top, mm(4.6))

    tp = tail_planform(1.25, 0.70, 2.08, 8.40, 0.14, [0.0, 0.6, 1.2, 1.7, 1.95, 2.08])
    fin = fin_rows([(0.02, 9.00, 9.80), (0.24, 7.60, 9.83), (0.40, 8.25, 9.83), (0.60, 8.55, 9.83),
                    (1.00, 8.78, 9.80), (1.35, 8.98, 9.72), (1.52, 9.12, 9.58), (1.60, 9.24, 9.44)], 0.12)
    A.tail(tp, mm(0.08), 0.40, fin, 0.0, (mm(0.05), mm(1.50), 0.40))
    for side in (-1, 1):
        side_decal(m, A.fus, f"star_{'left' if side < 0 else 'right'}", fus, mm(6.85), mm(-0.06),
                   (mm(0.86), mm(0.43)), side, "decal_a", k=K)
    tail_wheel(m, A.tail_g, M(0, -0.02, 8.60), M(0, -0.45, 8.72), mm(0.32))
    return A.finish(gear="in")


# ========================================================================================
# Messerschmitt Bf 109 G-6
# ========================================================================================

def build_bf109g():
    A = Airframe("bf109_g6", "Messerschmitt Bf 109 G-6", "lw_7475_yellow",
                 {"decal_a": "balkenkreuz", "decal_b": "balkenkreuz_lv"}, seed=63)
    m = A.m
    K = 0.2
    fus = st_m([
        (0.55, 0.30, 0.30, -0.34),
        (1.00, 0.36, 0.38, -0.48),
        (1.80, 0.39, 0.42, -0.58),
        (2.40, 0.40, 0.44, -0.62),
        (3.00, 0.40, 0.45, -0.62),
        (4.10, 0.38, 0.45, -0.58),
        (4.70, 0.34, 0.42, -0.52),
        (5.20, 0.31, 0.40, -0.47),
        (6.10, 0.25, 0.36, -0.37),
        (7.00, 0.18, 0.33, -0.22),
        (7.90, 0.11, 0.30, -0.06),
        (8.55, 0.06, 0.28, 0.06),
    ])
    loft(m, A.fus, "fuselage", fus, k=K, bottom_mat=(mm(0.55), mm(2.40), "accent"))
    m.split_y = mm(0.05)
    # MG 131 breech bulges, supercharger intake, oil cooler
    for side in (-1, 1):
        m.box(A.fus, "gun_bulge", (side * mm(0.30) - mm(0.08), mm(0.38), mm(1.85)),
              (side * mm(0.30) + mm(0.08), mm(0.50), mm(2.45)), "camo")
    cowl_muzzles(m, A.fus, 0.10, 0.40, 0.95)
    m.box(A.fus, "supercharger_intake", M(-0.53, -0.08, 1.25), M(-0.38, 0.10, 1.95), "camo",
          faces={"north": "intake"})
    m.box(A.fus, "oil_cooler", M(-0.15, -0.70, 1.10), M(0.15, -0.50, 1.80), "accent", faces={"north": "intake"})
    # angular framed canopy
    ws = st_m([(2.62, 0.26, 0.45, 0.36), (2.95, 0.27, 0.80, 0.36)])
    loft(m, A.fus, "windscreen", ws, "glass", k=0.18)
    bows(m, A.fus, "windscreen_frame", ws, [mm(2.62) + 0.5, mm(2.95) - 0.5], "camo", k=0.18)
    hood = m.group("canopy", M(0.27, 0.80, 3.0), A.fus)
    hs = st_m([(2.97, 0.28, 0.81, 0.38), (3.75, 0.27, 0.80, 0.38)])
    loft(m, hood, "canopy_glass", hs, "glass", k=0.18)
    bows(m, hood, "canopy_frame", hs, [mm(2.97) + 0.5, mm(3.36), mm(3.75) - 0.5], "camo", k=0.18)
    m.box(hood, "canopy_top_bar", M(-0.03, 0.80, 2.97), M(0.03, 0.83, 3.75), "camo")
    rear = st_m([(3.77, 0.27, 0.79, 0.38), (4.30, 0.22, 0.62, 0.38), (4.70, 0.16, 0.46, 0.38)])
    loft(m, A.fus, "rear_glazing", rear, "glass", k=0.18)
    bows(m, A.fus, "rear_frame", rear, [mm(3.77) + 0.5, mm(4.30)], "camo", k=0.18)
    m.box(A.fus, "head_armour", M(-0.15, 0.45, 3.70), M(0.15, 0.76, 3.74), "paint_dk")
    m.group("seat_pilot", M(0, 0.05, 3.35), A.fus)
    for side in (-1, 1):
        exhausts(m, A.fus, side, mm(0.95), mm(1.85), 6, mm(0.00), mm(0.375), length=mm(0.10))
    m.beam(A.fus, "aerial_mast", M(0, 0.44, 4.75), M(0, 0.80, 4.90), mm(0.04), mm(0.12), "camo")
    m.beam(A.fus, "aerial_wire", M(0, 0.79, 4.90), M(0, 1.25, 7.85), 0.25, 0.25, "cable")
    m.group("muzzle_hub_cannon", M(0, 0, -0.02), A.fus)

    prop = m.group("propeller", M(0, 0, 0.36), A.root)
    spinner(m, prop, "spinner", [(mm(z), mm(d)) for z, d in
                                 [(0, 0.08), (0.10, 0.28), (0.22, 0.44), (0.36, 0.56), (0.55, 0.62)]], 0, "paint_dk")
    m.disc(prop, "spinner_ring", M(0, 0, 0.50), mm(0.63), mm(0.05), "z", "white")
    propeller(m, prop, 0, mm(0.36), 3, mm(3.00), mm(0.28), mm(0.26), tip=None, start=90)

    top = mm(-0.32)
    pts = [0.32, 0.8, 1.4, 2.0, 2.7, 3.4, 4.0, 4.5, 4.75, 4.92]
    wst = straight_wing(2.10, 1.18, 4.96, 2.45, 0.55, 0.30, 0.12, pts)
    wings = A.wings(wst, top, 6.5, mm(0.32), (mm(2.70), mm(4.65), 0.25))
    for side, g in wings.items():
        sn = "left" if side < 0 else "right"
        s0, s1 = mm(0.55), mm(1.20)
        _, le, te, th = _interp(wst, (s0 + s1) / 2)
        yb = wing_bottom(wst, top, s1)
        m.box(g, "radiator", (side * s0, yb - mm(0.17), le + mm(0.45)), (side * s1, yb + 1, te - mm(0.45)), "under",
              faces={"north": "intake"})
        m.box(g, "radiator_flap", (side * s0, yb - mm(0.16), te - mm(0.48)), (side * s1, yb - mm(0.06), te - mm(0.22)),
              "under")
        # legs hinge at the wing root and retract outwards
        main_gear(m, g, side, M(side * 0.40, -0.58, 2.62), M(side * 1.02, -1.62, 2.42), mm(0.65), mm(0.16))
    wst_l = [(-s, *r) for s, *r in wst]
    for side, sst in ((-1, wst_l), (1, wst)):
        sn = "left" if side < 0 else "right"
        wing_decal(m, wings[side], f"cross_top_{sn}", sst, top, side * mm(3.05), None, (mm(0.80), mm(0.80)), "up",
                   "decal_b", ail=A.ail)
        wing_decal(m, wings[side], f"cross_under_{sn}", sst, top, side * mm(3.05), None, (mm(0.80), mm(0.80)),
                   "down", "decal_a", ail=A.ail)
    pitot(m, wings[-1], wst_l, top, -mm(3.9))

    tp = tail_planform(0.98, 0.62, 1.60, 7.82, 0.11, [0.0, 0.5, 1.0, 1.35, 1.52, 1.60])
    fin = fin_rows([(0.05, 8.20, 9.02), (0.28, 7.72, 9.02), (0.50, 7.92, 9.02), (0.80, 8.12, 8.98),
                    (1.05, 8.30, 8.90), (1.18, 8.45, 8.80), (1.24, 8.58, 8.70)], 0.10)
    A.tail(tp, mm(0.46), 0.36, fin, 0.0, (mm(0.08), mm(1.18), 0.42))
    for side in (-1, 1):     # tailplane struts
        m.beam(A.tail_g, "tailplane_strut", (side * mm(0.06), mm(0.12), mm(8.20)), (side * mm(0.55), mm(0.42), mm(8.15)),
               0.5, 0.8, "camo")
    for side in (-1, 1):
        side_decal(m, A.fus, f"cross_{'left' if side < 0 else 'right'}", fus, mm(5.65), mm(-0.02), (mm(0.62), mm(0.62)),
                   side, "decal_a", k=K)
    tail_wheel(m, A.tail_g, M(0, 0.02, 7.85), M(0, -0.48, 7.95), mm(0.30))
    return A.finish(gear="out")


# ========================================================================================
# Focke-Wulf Fw 190 A-8
# ========================================================================================

def build_fw190a8():
    A = Airframe("fw190_a8", "Focke-Wulf Fw 190 A-8", "lw_7475_red",
                 {"decal_a": "balkenkreuz", "decal_b": "balkenkreuz_lv"}, seed=64)
    m = A.m
    K = 0.22
    fus = st_m([
        (0.48, 0.60, 0.58, -0.64),
        (0.95, 0.65, 0.63, -0.70),
        (1.55, 0.63, 0.62, -0.68),
        (2.05, 0.55, 0.58, -0.66),
        (2.60, 0.48, 0.54, -0.66),
        (3.50, 0.44, 0.52, -0.64),
        (4.30, 0.40, 0.50, -0.58),
        (5.20, 0.32, 0.44, -0.46),
        (5.90, 0.27, 0.40, -0.37, "accent"),      # red Defence-of-the-Reich band
        (6.35, 0.24, 0.38, -0.31),
        (7.20, 0.16, 0.34, -0.16),
        (8.00, 0.10, 0.31, -0.02),
        (8.55, 0.06, 0.29, 0.06),
    ])
    loft(m, A.fus, "fuselage", fus, k=K, top_mat=None)
    loft(m, A.fus, "cowling", st_m([(0.48, 0.60, 0.58, -0.64), (1.55, 0.63, 0.62, -0.68)]), "camo", k=0.42)
    m.split_y = mm(0.0)
    # engine face: cooling fan behind the spinner
    m.disc(A.fus, "engine_face", M(0, -0.03, 0.50), mm(1.10), mm(0.06), "z", "steel")
    for k in range(12):
        a = math.radians(k * 30)
        m.boxc(A.fus, "fan_blade", (mm(0.40) * math.cos(a), mm(-0.03) + mm(0.40) * math.sin(a), mm(0.46)),
               (mm(0.08), mm(0.08), mm(0.04)), "paint_dk")
    cowl_muzzles(m, A.fus, 0.12, 0.62, 1.30)
    m.box(A.fus, "cowl_gun_trough_l", M(-0.16, 0.60, 1.30), M(-0.08, 0.63, 2.10), "paint_dk")
    m.box(A.fus, "cowl_gun_trough_r", M(0.08, 0.60, 1.30), M(0.16, 0.63, 2.10), "paint_dk")
    ws = st_m([(2.60, 0.26, 0.54, 0.42), (2.92, 0.28, 0.86, 0.42)])
    loft(m, A.fus, "windscreen", ws, "glass", k=0.25)
    bows(m, A.fus, "windscreen_frame", ws, [mm(2.60) + 0.5, mm(2.92) - 0.5], "camo", k=0.25)
    hood = m.group("canopy", M(0, 0.88, 2.96), A.fus)
    hs = st_m([(2.94, 0.29, 0.88, 0.44), (3.70, 0.30, 0.90, 0.44), (4.30, 0.24, 0.78, 0.44), (4.75, 0.12, 0.56, 0.44)])
    loft(m, hood, "canopy_glass", hs, "glass", k=0.45)
    bows(m, hood, "canopy_frame", hs, [mm(2.94) + 0.5], "camo", k=0.45)
    m.box(hood, "head_armour", M(-0.16, 0.50, 3.85), M(0.16, 0.84, 3.89), "paint_dk")
    m.group("seat_pilot", M(0, 0.10, 3.45), A.fus)
    for side in (-1, 1):
        exhausts(m, A.fus, side, mm(1.62), mm(2.02), 4, mm(-0.38), mm(0.55), length=mm(0.08))
    m.beam(A.fus, "aerial_mast", M(0, 0.44, 5.05), M(0, 0.62, 5.18), mm(0.04), mm(0.10), "camo")
    m.beam(A.fus, "aerial_wire", M(0, 0.61, 5.18), M(0, 1.30, 7.95), 0.25, 0.25, "cable")

    prop = m.group("propeller", M(0, 0, 0.30), A.root)
    spinner(m, prop, "spinner", [(mm(z), mm(d)) for z, d in
                                 [(0, 0.10), (0.10, 0.40), (0.22, 0.58), (0.34, 0.68), (0.46, 0.70)]], 0, "paint_dk")
    propeller(m, prop, 0, mm(0.30), 3, mm(3.30), mm(0.32), mm(0.30), tip=None, start=90)

    top = mm(-0.34)
    pts = [0.40, 1.0, 1.7, 2.4, 3.1, 3.8, 4.4, 4.85, 5.10, 5.22]
    wst = straight_wing(2.40, 1.30, 5.25, 2.55, 0.55, 0.36, 0.13, pts)
    wings = A.wings(wst, top, 5.5, mm(0.40), (mm(3.15), mm(5.00), 0.25))
    for side, g in wings.items():
        sn = "left" if side < 0 else "right"
        wing_guns(m, A, side, (0.75,), 0.06, stick=0.15, prefix="root_cannon")
        wing_guns(m, A, side, (2.05,), 0.06, stick=0.22, prefix="outer_cannon")
        main_gear(m, g, side, M(side * 1.85, -0.62, 2.78), M(side * 1.75, -1.68, 2.46), mm(0.70), mm(0.19))
    wst_l = [(-s, *r) for s, *r in wst]
    for side, sst in ((-1, wst_l), (1, wst)):
        sn = "left" if side < 0 else "right"
        wing_decal(m, wings[side], f"cross_top_{sn}", sst, top, side * mm(3.55), None, (mm(0.85), mm(0.85)), "up",
                   "decal_b", ail=A.ail)
        wing_decal(m, wings[side], f"cross_under_{sn}", sst, top, side * mm(3.55), None, (mm(0.85), mm(0.85)),
                   "down", "decal_a", ail=A.ail)

    tp = tail_planform(0.98, 0.62, 1.65, 7.75, 0.12, [0.0, 0.5, 1.0, 1.40, 1.58, 1.65])
    fin = fin_rows([(0.05, 8.30, 9.00), (0.30, 7.62, 9.00), (0.55, 7.90, 9.00), (0.85, 8.15, 8.96),
                    (1.10, 8.35, 8.88), (1.24, 8.50, 8.78), (1.30, 8.60, 8.70)], 0.11)
    A.tail(tp, mm(0.20), 0.38, fin, 0.0, (mm(0.08), mm(1.22), 0.42))
    for side in (-1, 1):
        side_decal(m, A.fus, f"cross_{'left' if side < 0 else 'right'}", fus, mm(4.75), mm(-0.02), (mm(0.66), mm(0.66)),
                   side, "decal_a", k=K)
    tail_wheel(m, A.tail_g, M(0, 0.04, 7.72), M(0, -0.60, 7.85), mm(0.35))
    return A.finish(gear="in")


# ========================================================================================
# Yakovlev Yak-3
# ========================================================================================

def build_yak3():
    A = Airframe("yak3", "Yakovlev Yak-3", "vvs_grey", {"decal_a": "red_star"}, seed=65)
    m = A.m
    K = 0.22
    fus = st_m([
        (0.55, 0.28, 0.28, -0.32),
        (1.00, 0.34, 0.36, -0.46),
        (1.80, 0.37, 0.40, -0.54),
        (2.40, 0.38, 0.42, -0.58),
        (2.90, 0.38, 0.44, -0.60),
        (3.90, 0.36, 0.46, -0.58),
        (4.60, 0.32, 0.42, -0.52),
        (5.40, 0.26, 0.38, -0.42),
        (6.30, 0.19, 0.33, -0.30),
        (7.20, 0.12, 0.29, -0.14),
        (7.90, 0.07, 0.27, -0.02),
        (8.25, 0.05, 0.26, 0.04),
    ])
    loft(m, A.fus, "fuselage", fus, k=K)
    m.split_y = mm(-0.30)
    rad = st_m([(3.45, 0.18, -0.50, -0.74), (3.90, 0.20, -0.50, -0.78), (4.60, 0.19, -0.46, -0.72),
                (5.10, 0.12, -0.40, -0.52)])
    loft(m, A.fus, "radiator_scoop", rad, k=0.3)
    m.box(A.fus, "radiator_intake", M(-0.15, -0.72, 3.44), M(0.15, -0.53, 3.50), "paint_dk", faces={"north": "intake"})
    cowl_muzzles(m, A.fus, 0.12, 0.39, 0.95)
    for side in (-1, 1):
        m.box(A.fus, "cowl_gun_trough", (side * mm(0.12) - 1, mm(0.36), mm(0.95)), (side * mm(0.12) + 1, mm(0.41), mm(1.70)),
              "paint_dk")
    ws = st_m([(2.85, 0.25, 0.44, 0.36), (3.15, 0.27, 0.78, 0.36)])
    loft(m, A.fus, "windscreen", ws, "glass", k=0.3)
    bows(m, A.fus, "windscreen_frame", ws, [mm(2.85) + 0.5, mm(3.15) - 0.5], "camo", k=0.3)
    hood = m.group("canopy", M(0, 0.80, 3.18), A.fus)
    hs = st_m([(3.17, 0.28, 0.80, 0.40), (3.95, 0.28, 0.80, 0.40)])
    loft(m, hood, "canopy_glass", hs, "glass", k=0.45)
    bows(m, hood, "canopy_frame", hs, [mm(3.17) + 0.5, mm(3.95) - 0.5], "camo", k=0.45)
    rear = st_m([(3.97, 0.27, 0.78, 0.40), (4.45, 0.20, 0.62, 0.40), (4.80, 0.12, 0.44, 0.40)])
    loft(m, A.fus, "rear_glazing", rear, "glass", k=0.45)
    bows(m, A.fus, "rear_frame", rear, [mm(3.97) + 0.5], "camo", k=0.45)
    m.group("seat_pilot", M(0, 0.06, 3.55), A.fus)
    m.box(A.fus, "head_armour", M(-0.15, 0.46, 3.90), M(0.15, 0.74, 3.94), "paint_dk")
    for side in (-1, 1):
        exhausts(m, A.fus, side, mm(0.95), mm(1.90), 6, mm(0.10), mm(0.355), length=mm(0.10))
    m.group("muzzle_hub_cannon", M(0, 0, -0.02), A.fus)

    prop = m.group("propeller", M(0, 0, 0.34), A.root)
    spinner(m, prop, "spinner", [(mm(z), mm(d)) for z, d in
                                 [(0, 0.06), (0.10, 0.22), (0.24, 0.38), (0.40, 0.50), (0.55, 0.54)]], 0, "accent")
    propeller(m, prop, 0, mm(0.34), 3, mm(2.85), mm(0.26), mm(0.24), tip=None, start=90)

    top = mm(-0.32)
    pts = [0.32, 0.8, 1.4, 2.0, 2.6, 3.2, 3.8, 4.2, 4.45, 4.58]
    wst = straight_wing(2.18, 1.05, 4.60, 2.30, 0.60, 0.30, 0.11, pts)
    wings = A.wings(wst, top, 6.0, mm(0.32), (mm(2.60), mm(4.30), 0.26))
    for side, g in wings.items():
        sn = "left" if side < 0 else "right"
        _, le, te, th = _interp(wst, mm(0.55))
        m.box(g, "root_intake", (side * mm(0.38), top - th * 0.75, le - 0.3), (side * mm(0.72), top - th * 0.25, le + 2.0),
              "paint_dk", faces={"north": "intake"})
        main_gear(m, g, side, M(side * 1.05, -0.60, 2.55), M(side * 1.17, -1.38, 2.30), mm(0.60), mm(0.16))
    wst_l = [(-s, *r) for s, *r in wst]
    for side, sst in ((-1, wst_l), (1, wst)):
        sn = "left" if side < 0 else "right"
        wing_decal(m, wings[side], f"star_under_{sn}", sst, top, side * mm(3.00), None, (mm(0.80), mm(0.80)),
                   "down", "decal_a", ail=A.ail)

    tp = tail_planform(0.90, 0.58, 1.50, 7.48, 0.11, [0.0, 0.5, 1.0, 1.30, 1.45, 1.50])
    fin = fin_rows([(0.04, 7.80, 8.48), (0.26, 7.30, 8.50), (0.50, 7.55, 8.50), (0.80, 7.78, 8.44),
                    (1.02, 7.96, 8.34), (1.14, 8.10, 8.24), (1.18, 8.16, 8.20)], 0.10)
    A.tail(tp, mm(0.14), 0.38, fin, 0.0, (mm(0.06), mm(1.10), 0.36))
    fin_decal(m, A.tail_g, "star_fin", fin, mm(0.55), None, (mm(0.28), mm(0.28)), "decal_a", 0.36)
    for side in (-1, 1):
        side_decal(m, A.fus, f"star_{'left' if side < 0 else 'right'}", fus, mm(5.85), mm(0.01), (mm(0.52), mm(0.52)),
                   side, "decal_a", k=K)
    tail_wheel(m, A.tail_g, M(0, -0.02, 7.55), M(0, -0.36, 7.65), mm(0.28))
    return A.finish(gear="in")


# ========================================================================================
# Mitsubishi A6M5 Zero
# ========================================================================================

def build_a6m5():
    A = Airframe("a6m5_zero", "Mitsubishi A6M5 Zero", "ijn_green",
                 {"decal_a": "hinomaru_w", "decal_b": "hinomaru"}, seed=66)
    m = A.m
    K = 0.24
    fus = st_m([
        (0.40, 0.54, 0.52, -0.58, "paint_dk"),     # black cowling
        (0.80, 0.58, 0.56, -0.62, "paint_dk"),
        (1.40, 0.56, 0.56, -0.62),
        (2.00, 0.48, 0.54, -0.60),
        (2.60, 0.44, 0.52, -0.60),
        (3.60, 0.42, 0.52, -0.58),
        (4.40, 0.38, 0.50, -0.52),
        (5.30, 0.31, 0.44, -0.42),
        (6.30, 0.23, 0.38, -0.28),
        (7.30, 0.15, 0.34, -0.12),
        (8.10, 0.09, 0.31, 0.00),
        (8.65, 0.05, 0.29, 0.08),
    ])
    loft(m, A.fus, "fuselage", fus, k=K)
    loft(m, A.fus, "cowling", st_m([(0.40, 0.54, 0.52, -0.58), (1.40, 0.56, 0.56, -0.62)]), "paint_dk", k=0.42)
    m.split_y = mm(-0.06)
    # engine face: cylinder heads of the Sakae radial
    m.disc(A.fus, "engine_face", M(0, -0.03, 0.42), mm(0.96), mm(0.05), "z", "paint_dk")
    cowl_muzzles(m, A.fus, 0.14, 0.54, 1.05)
    for k in range(14):
        a = math.radians(k * 360 / 14)
        m.boxc(A.fus, "cylinder_head", (mm(0.34) * math.cos(a), mm(-0.03) + mm(0.34) * math.sin(a), mm(0.40)),
               (mm(0.12), mm(0.12), mm(0.05)), "steel_lt")
    for side in (-1, 1):
        exhausts(m, A.fus, side, mm(1.30), mm(1.60), 2, mm(-0.30), mm(0.55), length=mm(0.08))
        m.box(A.fus, "cowl_gun_trough", (side * mm(0.14) - 1, mm(0.52), mm(1.05)), (side * mm(0.14) + 1, mm(0.56), mm(1.90)),
              "paint_dk")
    ws = st_m([(2.55, 0.26, 0.52, 0.42), (2.85, 0.28, 0.84, 0.42)])
    loft(m, A.fus, "windscreen", ws, "glass", k=0.4)
    bows(m, A.fus, "windscreen_frame", ws, [mm(2.55) + 0.5, mm(2.85) - 0.5], "camo", k=0.4)
    hood = m.group("canopy", M(0, 0.86, 2.88), A.fus)
    hs = st_m([(2.87, 0.29, 0.86, 0.44), (3.85, 0.29, 0.86, 0.44)])
    loft(m, hood, "canopy_glass", hs, "glass", k=0.45)
    bows(m, hood, "canopy_frame", hs, [mm(2.87) + 0.5, mm(3.20), mm(3.52), mm(3.85) - 0.5], "camo", k=0.45)
    m.box(hood, "canopy_top_bar", M(-0.03, 0.86, 2.87), M(0.03, 0.89, 3.85), "camo")
    rear = st_m([(3.87, 0.28, 0.84, 0.44), (4.40, 0.24, 0.74, 0.44), (4.95, 0.15, 0.52, 0.44)])
    loft(m, A.fus, "rear_glazing", rear, "glass", k=0.45)
    bows(m, A.fus, "rear_frame", rear, [mm(3.87) + 0.5, mm(4.40)], "camo", k=0.45)
    m.group("seat_pilot", M(0, 0.10, 3.40), A.fus)
    m.beam(A.fus, "aerial_mast", M(0, 0.48, 5.05), M(0, 1.05, 5.18), mm(0.04), mm(0.10), "camo")
    m.beam(A.fus, "aerial_wire", M(0, 1.04, 5.18), M(0, 1.40, 8.20), 0.25, 0.25, "cable")

    prop = m.group("propeller", M(0, 0, 0.26), A.root)
    spinner(m, prop, "spinner", [(mm(z), mm(d)) for z, d in [(0, 0.06), (0.12, 0.22), (0.26, 0.34), (0.40, 0.40)]],
            0, "steel_lt")
    propeller(m, prop, 0, mm(0.26), 3, mm(3.05), mm(0.26), mm(0.22), mat="steel_lt", tip="accent", start=90)

    top = mm(-0.36)
    pts = [0.40, 1.0, 1.7, 2.4, 3.1, 3.8, 4.5, 5.0, 5.30, 5.46]
    wst = straight_wing(2.42, 1.25, 5.50, 2.25, 0.55, 0.36, 0.12, pts)
    wings = A.wings(wst, top, 6.5, mm(0.40), (mm(3.40), mm(5.25), 0.24), le_mat="yellow", le_range=mm(1.75))
    for side, g in wings.items():
        wing_guns(m, A, side, (2.35,), 0.07, stick=0.35, prefix="cannon")
        main_gear(m, g, side, M(side * 1.70, -0.62, 2.60), M(side * 1.79, -1.62, 2.38), mm(0.60), mm(0.16))
    wst_l = [(-s, *r) for s, *r in wst]
    for side, sst in ((-1, wst_l), (1, wst)):
        sn = "left" if side < 0 else "right"
        wing_decal(m, wings[side], f"hinomaru_top_{sn}", sst, top, side * mm(3.70), None, (mm(1.00), mm(1.00)), "up",
                   "decal_b", ail=A.ail)
        wing_decal(m, wings[side], f"hinomaru_under_{sn}", sst, top, side * mm(3.70), None, (mm(1.00), mm(1.00)),
                   "down", "decal_b", ail=A.ail)

    tp = tail_planform(1.00, 0.62, 1.80, 7.90, 0.12, [0.0, 0.6, 1.1, 1.55, 1.74, 1.80])
    fin = fin_rows([(0.05, 8.40, 9.10), (0.32, 7.75, 9.12), (0.60, 8.02, 9.12), (0.90, 8.26, 9.06),
                    (1.14, 8.46, 8.96), (1.28, 8.62, 8.84), (1.33, 8.70, 8.76)], 0.11)
    A.tail(tp, mm(0.20), 0.38, fin, 0.0, (mm(0.08), mm(1.26), 0.42))
    for side in (-1, 1):
        side_decal(m, A.fus, f"hinomaru_{'left' if side < 0 else 'right'}", fus, mm(5.80), mm(0.04),
                   (mm(0.52), mm(0.52)), side, "decal_a", k=K)
    tail_wheel(m, A.tail_g, M(0, 0.04, 8.10), M(0, -0.44, 8.22), mm(0.28))
    return A.finish(gear="in")


ALL = {
    "spitfire_mk9": build_spitfire,
    "p51d_mustang": build_p51d,
    "bf109_g6": build_bf109g,
    "fw190_a8": build_fw190a8,
    "yak3": build_yak3,
    "a6m5_zero": build_a6m5,
}
