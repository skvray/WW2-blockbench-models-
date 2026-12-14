"""
Shared aircraft building blocks: fuselage lofts, wings and tail surfaces with control surfaces,
spinner and propeller, landing gear, and the ground-attitude solver.

All functions take Blockbench units (16 per metre); planes.py writes its numbers in metres and
converts them with mm().
"""
import math

import numpy as np

from bbgen import Group, euler_to_mat, rx, rz

U = 16.0


def mm(v):
    """metres -> Blockbench units"""
    return v * U


# ----------------------------------------------------------------------------------------
# Fuselage-type bodies
# ----------------------------------------------------------------------------------------

def loft(m, g, name, st, mat="camo", k=0.3, T=None, top_mat=None, bottom_mat=None):
    """Body with an octagonal cross-section through stations (z, a, top, bot[, material]), z increasing
    aft, a = half width; an optional 5th value sets the material of the segment starting there.
    top_mat / bottom_mat = (z0, z1, material) paint the top (or bottom) plate and its chamfers
    between z0 and z1 differently (anti-glare panels, yellow cowlings).
    Each segment: two core boxes (a plus-shaped solid that stays inside the shape), flat top and
    bottom plates, side plates and four chamfer plates that follow the taper."""
    eps = 0.12
    for SA, SB in zip(st, st[1:]):
        (zA, aA, tA, bA), (zB, aB, tB, bB) = SA[:4], SB[:4]
        if zB - zA < 1e-6:
            continue
        mat_s = SA[4] if len(SA) > 4 else mat
        hA, hB = (tA - bA) / 2, (tB - bB) / 2
        cA, cB = k * min(aA, hA), k * min(aB, hB)
        ycA, ycB = (tA + bA) / 2, (tB + bB) / 2
        # cores
        x1 = min(aA, aB) - eps
        lo, hi = max(bA + cA, bB + cB) + eps, min(tA - cA, tB - cB) - eps
        if hi > lo and x1 > 0:
            m.box(g, name, (-x1, lo, zA), (x1, hi, zB), mat_s)
        x2 = min(aA - cA, aB - cB) - eps
        lo, hi = max(bA, bB) + eps, min(tA, tB) - eps
        if hi > lo and x2 > 0:
            m.box(g, name, (-x2, lo, zA), (x2, hi, zB), mat_s)
        t = T or max(0.5, min(1.5, 0.3 * min(hA, hB, aA, aB)))
        zc = (zA + zB) / 2
        wtop = (aA - cA) + (aB - cB)                     # full width of the flat top/bottom
        m_top = top_mat[2] if top_mat and top_mat[0] - 1e-6 <= zA and zB <= top_mat[1] + 1e-6 else mat_s
        m_bot = bottom_mat[2] if bottom_mat and bottom_mat[0] - 1e-6 <= zA and zB <= bottom_mat[1] + 1e-6 else mat_s
        m.slab_yz(g, name, (tA, zA), (tB, zB), -wtop / 2, wtop / 2, t, m_top, inside=((ycA + ycB) / 2, zc))
        m.slab_yz(g, name, (bA, zA), (bB, zB), -wtop / 2, wtop / 2, t, m_bot, inside=((ycA + ycB) / 2, zc))
        fl = (hA - cA) + (hB - cB)                       # full height of the flat sides
        for s in (-1, 1):
            m.beam(g, name, (s * (aA - t / 2), ycA, zA), (s * (aB - t / 2), ycB, zB), t, fl, mat_s)
        r2 = math.sqrt(0.5)
        for sx in (-1, 1):
            for sy in (-1, 1):
                pA = np.array([sx * (aA - cA / 2), ycA + sy * (hA - cA / 2), zA])
                pB = np.array([sx * (aB - cB / 2), ycB + sy * (hB - cB / 2), zB])
                nrm = np.array([sx * r2, sy * r2, 0.0])
                w = (cA + cB) / 2 * math.sqrt(2)
                if w < 0.05:
                    continue
                m.beam(g, name, pA - nrm * t / 2, pB - nrm * t / 2, t, w, m_top if sy > 0 else m_bot,
                       roll=45 if sx * sy > 0 else -45)


def section(st, z):
    """Interpolated (a, top, bot) of a loft at z."""
    for SA, SB in zip(st, st[1:]):
        (zA, aA, tA, bA), (zB, aB, tB, bB) = SA[:4], SB[:4]
        if zA <= z <= zB:
            f = (z - zA) / (zB - zA) if zB > zA else 0
            return aA + (aB - aA) * f, tA + (tB - tA) * f, bA + (bB - bA) * f
    raise ValueError(f"z={z} outside loft")


def side_decal(m, g, name, st, z, y, size, side, mat, k=0.3):
    """Insignia on a fuselage side, lying on the loft's flat side plate. Checks that it fits."""
    w, h = size
    seg = None
    for SA, SB in zip(st, st[1:]):
        if SA[0] <= z - w / 2 and z + w / 2 <= SB[0]:
            seg = SA[:4], SB[:4]
    if seg is None:
        raise ValueError(f"{name}: decal at z={z} (width {w}) is not inside one fuselage segment")
    (zA, aA, tA, bA), (zB, aB, tB, bB) = seg
    for zz in (z - w / 2, z + w / 2):
        a, tp, bt = section(st, zz)
        hh = (tp - bt) / 2
        c = k * min(a, hh)
        yc = (tp + bt) / 2
        if y + h / 2 > yc + hh - c + 0.01 or y - h / 2 < yc - (hh - c) - 0.01:
            raise ValueError(f"{name}: decal at z={z} does not fit on the flat fuselage side")
    a = section(st, z)[0]
    psi = math.degrees(math.atan2(side * (aB - aA), zB - zA))
    face = "east" if side > 0 else "west"
    return m.decal(g, name, (side * a, y, z), (w, h), face, mat, rot=(0, psi, 0) if abs(psi) > 1e-6 else None)


def bows(m, g, name, st, zs, mat="camo", k=0.4, width=1.0, out=0.15):
    """Canopy frame bows: thin rings slightly proud of a glass loft at each z in zs."""
    for z in zs:
        z0, z1 = z - width / 2, z + width / 2
        rows = []
        for zz in (z0, z1):
            a_, t_, b_ = section(st, min(max(zz, st[0][0]), st[-1][0]))
            rows.append((zz, a_ + out, t_ + out, b_))
        loft(m, g, name, rows, mat, k=k)


# ----------------------------------------------------------------------------------------
# Wings, tailplanes, fins
# ----------------------------------------------------------------------------------------

def _interp(st, s):
    for a, b in zip(st, st[1:]):
        if min(a[0], b[0]) - 1e-9 <= s <= max(a[0], b[0]) + 1e-9:
            f = (s - a[0]) / (b[0] - a[0]) if b[0] != a[0] else 0
            return tuple(a[i] + (b[i] - a[i]) * f for i in range(4))
    raise ValueError("span position outside the surface")


def _with_breaks(st, breaks):
    out = list(st)
    for s in breaks:
        if all(abs(p[0] - s) > 1e-6 for p in out):
            out.append(_interp(st, s))
    return sorted(out, key=lambda p: abs(p[0]))


class _Frame:
    """Maps surface coordinates (s = span, z = chord, n = thickness) to x, y, z."""

    def __init__(self, axis):
        self.axis = axis

    def box(self, m, g, name, s0, s1, z0, z1, n0, n1, mat):
        if self.axis == "x":
            return m.box(g, name, (s0, n0, z0), (s1, n1, z1), mat)
        return m.box(g, name, (n0, s0, z0), (n1, s1, z1), mat)

    def strip(self, m, g, name, p0, p1, n0, n1, depth, inward, mat):
        """Plate whose outer face runs along the line p0-p1 (s, z) and extends `depth` inward
        (inward=+1: towards +z / aft, -1: forward)."""
        (s0, z0), (s1, z1) = p0, p1
        if s1 < s0:
            (s0, z0), (s1, z1) = (s1, z1), (s0, z0)
        ds, dz = s1 - s0, z1 - z0
        L = math.hypot(ds, dz)
        if self.axis == "x":
            ang = math.degrees(math.atan2(-dz, ds))
            a = math.radians(ang)
            off = np.array([math.sin(a), 0, math.cos(a)]) * inward * depth / 2
            c = np.array([(s0 + s1) / 2, (n0 + n1) / 2, (z0 + z1) / 2]) + off
            return m.boxc(g, name, c, (L, n1 - n0, depth), mat, rot=(0, ang, 0))
        phi = math.degrees(math.atan2(dz, ds))
        a = math.radians(phi)
        off = np.array([0, -math.sin(a), math.cos(a)]) * inward * depth / 2
        c = np.array([(n0 + n1) / 2, (s0 + s1) / 2, (z0 + z1) / 2]) + off
        return m.boxc(g, name, c, (n1 - n0, L, depth), mat, rot=(phi, 0, 0))

    def plate(self, m, g, name, p0, p1, z0, z1, t, inside, mat):
        """Sloped thickness plate (wing underside) through (s, n) points."""
        return m.slab_xy(g, name, p0, p1, z0, z1, t, mat, inside=inside)


def surface(m, g, name, st, mat="camo", axis="x", top=None, mid=None, cs=None, le_mat=None, le_range=None):
    """Lifting surface through stations (s, le, te, th) ordered root -> tip (s signed span position).
    axis="x": wing / tailplane (span along x). With `top` the upper surface is flat at y=top and the
    thickness tapers on the underside (wings, so insignia lie flat); with `mid` the surface is
    symmetric about y=mid and must have constant thickness (tailplanes).
    axis="y": fin (span = height), symmetric about x=mid, constant thickness.
    cs = dict(s0, s1, frac, group, name): control surface (aileron, elevator, rudder) taking `frac` of
    the local chord between span positions s0 and s1, built into its own bone.
    le_mat: material for the leading-edge strips (e.g. yellow ID stripes), out to |s| <= le_range.
    Wing and tailplane cubes are registered in m.surface_cubes so the painter gives the lower half of
    their edges the undersurface colour; fins are painted like the fuselage sides."""
    F = _Frame(axis)
    tag = axis == "x"
    if cs:
        st = _with_breaks(st, [cs["s0"], cs["s1"]])
    for A, B in zip(st, st[1:]):
        s0, le0, te0, th0 = A
        s1, le1, te1, th1 = B
        sm = (s0 + s1) / 2
        lm = le_mat if le_mat and (le_range is None or abs(sm) <= le_range) else None
        if cs and min(cs["s0"], cs["s1"]) - 1e-6 <= sm <= max(cs["s0"], cs["s1"]) + 1e-6:
            h0, h1 = te0 - cs["frac"] * (te0 - le0), te1 - cs["frac"] * (te1 - le1)
            _segment(m, g, name, F, (s0, le0, h0, th0), (s1, le1, h1, th1), mat, top, mid, lm, tag)
            gap = 0.15
            _segment(m, cs["group"], cs["name"], F, (s0, h0 + gap, te0, th0 * 0.8), (s1, h1 + gap, te1, th1 * 0.8),
                     mat, top, mid, None, tag, flat=top is not None)
        else:
            _segment(m, g, name, F, A, B, mat, top, mid, lm, tag)


def _segment(m, g, name, F, A, B, mat, top, mid, le_mat, tag, flat=False):
    s0, le0, te0, th0 = A
    s1, le1, te1, th1 = B
    lo_s, hi_s = min(s0, s1), max(s0, s1)
    c_min = min(te0 - le0, te1 - le1)
    rl = min(1.0, 0.1 * c_min)
    rt = min(1.0, 0.1 * c_min)
    le_max, te_min = max(le0, le1), min(te0, te1)
    cz0, cz1 = le_max + rl, te_min - rt
    thm = min(th0, th1)
    if top is not None:
        n_lo, n_hi = top - thm, top
        le_n = (top - thm * 0.88, top - 0.22)
        te_n = (top - max(0.3, thm * 0.45), top - 0.12)
    else:
        if abs(th0 - th1) > 1e-6:
            raise ValueError(f"{name}: symmetric surfaces need constant thickness")
        n_lo, n_hi = mid - th0 / 2, mid + th0 / 2
        le_n = (mid - th0 * 0.4, mid + th0 * 0.4)
        te_n = (mid - th0 * 0.25, mid + th0 * 0.25)
    made = []
    if cz1 > cz0:
        made.append(F.box(m, g, name, lo_s, hi_s, cz0, cz1, n_lo, n_hi, mat))
    else:
        cz0 = cz1 = (le_max + te_min) / 2
    L = math.hypot(s1 - s0, le1 - le0)
    d_le = (abs(le1 - le0) + (cz0 - le_max)) * abs(s1 - s0) / L + 0.3
    made.append(F.strip(m, g, name, (s0, le0), (s1, le1), le_n[0], le_n[1], d_le, +1, le_mat or mat))
    L = math.hypot(s1 - s0, te1 - te0)
    d_te = (abs(te1 - te0) + (te_min - cz1)) * abs(s1 - s0) / L + 0.3
    made.append(F.strip(m, g, name, (s0, te0), (s1, te1), te_n[0], te_n[1], d_te, -1, mat))
    if top is not None and abs(th0 - th1) > 1e-6:
        t = max(0.4, min(1.0, thm * 0.4))
        made.append(F.plate(m, g, name, (s0, top - th0), (s1, top - th1), le_max + rl * 0.5, te_min - rt * 0.5, t,
                            ((s0 + s1) / 2, top), mat))
    if tag:
        for c in made:
            m.surface_cubes.add(c.uuid)
    return made


def wing_bottom(st, top, s):
    """y of a flat-topped wing's underside at span position s."""
    return top - _interp(st, s)[3]


def wing_decal(m, g, name, st, top, s, z, size, face, mat, ail=None):
    """Insignia on the upper (flat) or lower (sloped) wing surface. Checks that it lies on the wing
    core: behind the leading-edge strip and ahead of the trailing edge / aileron hinge.
    size = (span-wise width, chord-wise depth); z=None centres it in the usable chord;
    ail = (s0, s1, frac) of the aileron (unsigned span positions)."""
    w, d = size
    fwd, aft_lim = -1e9, 1e9
    for ss in (s - w / 2, s, s + w / 2):
        _, le, te, _ = _interp(st, ss)
        aft = te
        if ail and ail[0] - w <= abs(ss) <= ail[1] + w:
            aft = te - ail[2] * (te - le)
        fwd, aft_lim = max(fwd, le + 1.5), min(aft_lim, aft - 1.0)
    if z is None:                       # centre it in the usable part of the chord
        z = (fwd + aft_lim) / 2
    if not (fwd <= z - d / 2 and z + d / 2 <= aft_lim):
        raise ValueError(f"{name}: wing insignia ({d:.1f} deep) does not fit in the chord ({fwd:.1f}..{aft_lim:.1f})")
    if face == "up":
        return m.decal(g, name, (s, top, z), (w, d), "up", mat)
    y0, y1 = wing_bottom(st, top, s - 1), wing_bottom(st, top, s + 1)
    phi = math.degrees(math.atan2(y1 - y0, 2.0))
    return m.decal(g, name, (s, wing_bottom(st, top, s), z), (w, d), "down", mat,
                   rot=(0, 0, phi) if abs(phi) > 1e-6 else None)


def pitot(m, g, st, top, s):
    """Pitot tube on a short mast under a flat-topped wing at span position s."""
    _, le, te, th = _interp(st, s)
    yb = wing_bottom(st, top, s)
    m.box(g, "pitot_mast", (s - 0.25, yb - 1.3, le + 1.5), (s + 0.25, yb + 0.5, le + 3.5), "steel_lt")
    m.tube(g, "pitot", (s, yb - 1.2, le + 3.5), (s, yb - 1.2, le - 5.0), 0.5, "steel_lt")


def planform(span_pts, chord_fn, le_fn, th_fn):
    """Stations (s, le, te, th) from functions of |s|."""
    out = []
    for s in span_pts:
        c = chord_fn(abs(s))
        le = le_fn(abs(s), c)
        out.append((s, le, le + c, th_fn(abs(s))))
    return out


# ----------------------------------------------------------------------------------------
# Propeller
# ----------------------------------------------------------------------------------------

def spinner(m, g, name, prof, cy, mat):
    """prof: [(z, diameter)] front to back; stacked octagonal discs."""
    for (z0, d0), (z1, d1) in zip(prof, prof[1:]):
        m.disc(g, name, (0, cy, (z0 + z1) / 2), (d0 + d1) / 2, z1 - z0, "z", mat)


def propeller(m, g, cy, cz, n, dia, chord, r_hub, mat="black", tip="yellow", pitch=22.0, start=90.0):
    """n blades from radius r_hub to dia/2 in the plane z=cz, twisted by `pitch` degrees."""
    R = dia / 2
    for k in range(n):
        ang = start + k * 360.0 / n
        a = math.radians(ang)
        rdir = np.array([math.cos(a), math.sin(a), 0.0])
        Rm = rz(ang - 90) @ euler_to_mat((0, pitch, 0))
        parts = [(r_hub - 0.5, r_hub + 1.6, chord * 0.42, 1.1, "black"),            # round shank
                 (r_hub + 1.6, R * 0.62, chord, 0.6, mat),
                 (R * 0.62, R - (2.2 if tip else 0), chord * 0.86, 0.55, mat)]
        if tip:
            parts.append((R - 2.2, R, chord * 0.7, 0.55, tip))
        for r0, r1, w, t, mt in parts:
            c = np.array([0, cy, cz]) + rdir * (r0 + r1) / 2
            m.obox(g, "blade", c, (w, r1 - r0, t), Rm, mt)


# ----------------------------------------------------------------------------------------
# Landing gear
# ----------------------------------------------------------------------------------------

def to_local(g, p):
    """Level-frame point -> coordinates inside bone g (inverse of g's own rotation)."""
    if not g.rotation:
        return np.array(p, float)
    R = euler_to_mat(g.rotation)
    o = np.array(g.origin, float)
    return o + R.T @ (np.array(p, float) - o)


def main_gear(m, parent, side, pivot, axle, wheel_d, wheel_w, leg_d=1.4, door=True, door_mat="under"):
    """Leg from `pivot` (bone origin, retraction hinge) to `axle`; wheel in its own bone.
    pivot/axle are in the level frame; they are converted into the parent bone's frame."""
    sname = "left" if side < 0 else "right"
    P, A = to_local(parent, pivot), to_local(parent, axle)
    gear = m.group(f"gear_{sname}", tuple(P), parent)
    d = A - P
    L = np.linalg.norm(d)
    u = d / L
    mid = P + u * L * 0.55
    m.tube(gear, "gear_leg", P - u * 1.5, mid, leg_d, "under")          # runs up into the wing
    m.tube(gear, "gear_oleo", mid - u * 0.5, A + u * 0.4, leg_d * 0.7, "steel_lt")
    m.boxc(gear, "gear_axle_fork", tuple(A), (wheel_w * 0.5 + 1.2, 1.2, 1.6), "under")
    m.beam(gear, "torque_link", mid + np.array([0, 0, 0.9]), A + np.array([0, 0.6, 0.9]), 0.4, 0.5, "steel")
    if door:
        # flat cover on the outboard side of the leg: thin across the span, wide fore-and-aft
        nrm = np.cross(u, np.array([0.0, 0.0, 1.0]))
        nrm /= np.linalg.norm(nrm)
        if nrm[0] * side < 0:
            nrm = -nrm
        wdir = np.cross(u, nrm)
        p0, p1 = P - u * 0.5, A - u * (wheel_d * 0.55)
        c = (p0 + p1) / 2 + nrm * (leg_d / 2 + 0.2)
        R = np.column_stack([nrm, wdir, u])
        if np.linalg.det(R) < 0:
            R[:, 1] = -R[:, 1]
        m.obox(gear, "gear_door", c, (0.25, wheel_d * 0.9, np.linalg.norm(p1 - p0)), R, door_mat)
    wheel = m.group(f"wheel_{sname}", tuple(A), gear)
    x_in = A[0] - side * (wheel_w / 2 + 0.6)                        # tyre sits inboard of the leg
    c = (x_in, A[1], A[2])
    m.disc(wheel, "tyre", c, wheel_d, wheel_w, "x", "rubber")
    m.disc(wheel, "hub", c, wheel_d * 0.56, wheel_w + 0.2, "x", "under")
    m.disc(wheel, "hub_cap", c, wheel_d * 0.22, wheel_w + 0.5, "x", "steel")
    return gear, wheel


def tail_wheel(m, parent, pivot, axle, wheel_d, wheel_w=1.8):
    P, A = to_local(parent, pivot), to_local(parent, axle)
    tw = m.group("tailwheel", tuple(P), parent)
    m.tube(tw, "tailwheel_strut", P, A + np.array([0, 0.8, -0.6]), 1.0, "steel_lt")
    m.boxc(tw, "tailwheel_fork", (A[0], A[1] + 0.4, A[2] - 0.3), (wheel_w + 0.8, 1.6, 1.6), "under")
    wh = m.group("wheel_tail", tuple(A), tw)
    m.disc(wh, "tailwheel_tyre", tuple(A), wheel_d, wheel_w, "x", "rubber")
    m.disc(wh, "tailwheel_hub", tuple(A), wheel_d * 0.5, wheel_w + 0.2, "x", "steel")
    return tw


# ----------------------------------------------------------------------------------------
# Small details
# ----------------------------------------------------------------------------------------

def exhausts(m, g, side, z0, z1, n, y, x, length=2.0, mat="rust"):
    """Row of ejector exhaust stacks on a cowling side."""
    for i in range(n):
        z = z0 + (z1 - z0) * (i + 0.5) / n
        m.box(g, "exhaust_stack", (side * x - (length if side < 0 else 0), y - 0.6, z - 0.7),
              (side * x + (length if side > 0 else 0), y + 0.6, z + 0.7), mat)
    m.box(g, "exhaust_base", (side * (x - 0.4) - 0.4, y - 1.0, z0 - 0.4), (side * (x - 0.4) + 0.4, y + 1.0, z1 + 0.4),
          "steel")


def gun(m, g, muzzle_name, p_back, p_tip, d, mat="steel"):
    """Barrel with a muzzle bore and an empty bone at the tip for muzzle-flash effects."""
    m.tube(g, "gun_barrel", p_back, p_tip, d, mat)
    m.decal(g, "bore", (p_tip[0], p_tip[1], p_tip[2]), (d * 0.8, d * 0.8), "north", "bore")
    m.group(muzzle_name, tuple(p_tip), g)


# ----------------------------------------------------------------------------------------
# Ground attitude
# ----------------------------------------------------------------------------------------

def _points(m, group, mats):
    pts = []

    def walk(gr):
        for ch in gr.children:
            if isinstance(ch, Group):
                walk(ch)
            else:
                M = mats[ch.uuid]
                lo, hi = np.array(ch.frm), np.array(ch.to)
                R = euler_to_mat(ch.rotation) if ch.rotation else np.eye(3)
                o = np.array(ch.origin)
                for i in range(8):
                    p = np.array([hi[k] if (i >> k) & 1 else lo[k] for k in range(3)])
                    p = o + R @ (p - o)
                    pts.append(M[:3, :3] @ p + M[:3, 3])
    walk(group)
    return np.array(pts)


def find(m, name):
    def walk(items):
        for it in items:
            if isinstance(it, Group):
                if it.name == name:
                    return it
                r = walk(it.children)
                if r:
                    return r
        return None
    return walk(m.root)


def sit_on_ground(m, root):
    """Pitch the root bone nose-up about the main wheels until the tail wheel touches the ground,
    then move the whole model so the wheels stand on y = 0. Returns the ground angle (degrees)."""
    mats = m.cube_matrices()
    main = np.vstack([_points(m, find(m, "wheel_left"), mats), _points(m, find(m, "wheel_right"), mats)])
    tail = _points(m, find(m, "wheel_tail"), mats)
    pivot = np.array([0.0, main[:, 1].min(), main[:, 2].mean()])

    def low(P, th):
        R = rx(th)
        return ((P - pivot) @ R.T + pivot)[:, 1].min()

    lo_a, hi_a = 0.0, 30.0
    if low(tail, 0) < low(main, 0):
        raise ValueError("tail wheel is below the main wheels in the level frame")
    for _ in range(80):
        th = (lo_a + hi_a) / 2
        if low(tail, th) > low(main, th):
            lo_a = th
        else:
            hi_a = th
    th = (lo_a + hi_a) / 2
    root.origin = list(pivot)
    dy = -low(main, th)
    m.translate((0, dy, 0))
    root.rotation = [th, 0, 0]
    m.attitude = root
    m.ground_angle = th
    return th
