"""Reusable vehicle parts built on bbgen.Model (all dimensions in Blockbench units, 16 = 1 m)."""
import math

from bbgen import track_links

SIDES = (("left", -1), ("right", 1))


def road_wheel(m, parent, name, z, y, D, xa, xb, s, tire="rubber", disc="paint", hub="steel", rim=True):
    """Rubber-tyred road wheel on an X axle. xa/xb: inner/outer x (positive), s: side sign."""
    xc = s * (xa + xb) / 2
    W = xb - xa
    g = m.group(name, (xc, y, z), parent)
    if rim:
        m.disc(g, "tyre", (xc, y, z), D, W, "x", tire)
        m.disc(g, "wheel_disc", (xc, y, z), D * 0.78, W + 0.3, "x", disc)
    else:
        m.disc(g, "wheel_disc", (xc, y, z), D, W, "x", disc)
    m.disc(g, "hub", (xc, y, z), D * 0.34, W + 0.9, "x", hub)
    m.disc(g, "hub_cap", (xc, y, z), D * 0.16, W + 1.4, "x", "steel_lt", q=2)
    return g


def sprocket(m, parent, name, z, y, D, xa, xb, s, teeth=12, mat="paint_dk"):
    xc = s * (xa + xb) / 2
    W = xb - xa
    g = m.group(name, (xc, y, z), parent)
    for x in (s * (xa + 0.7), s * (xb - 0.7)):
        m.disc(g, "ring", (x, y, z), D, 1.4, "x", mat)
        for k in range(teeth // 2):
            m.boxc(g, "teeth", (x, y, z), (1.1, D + 1.4, 1.2), "steel", rot=(k * 360 / teeth + 360 / teeth / 2, 0, 0))
    m.disc(g, "drum", (xc, y, z), D * 0.62, W, "x", "paint")
    m.disc(g, "hub", (xc, y, z), D * 0.36, W + 1.4, "x", "steel")
    m.disc(g, "hub_cap", (xc, y, z), D * 0.18, W + 2.0, "x", "steel_lt", q=2)
    return g


def idler(m, parent, name, z, y, D, xa, xb, s, mat="paint"):
    xc = s * (xa + xb) / 2
    W = xb - xa
    g = m.group(name, (xc, y, z), parent)
    for x in (s * (xa + 0.75), s * (xb - 0.75)):
        m.disc(g, "rim", (x, y, z), D, 1.5, "x", "steel")
    m.disc(g, "web", (xc, y, z), D * 0.8, W - 1.0, "x", mat)
    m.disc(g, "hub", (xc, y, z), D * 0.32, W + 1.2, "x", "steel")
    m.disc(g, "hub_cap", (xc, y, z), D * 0.16, W + 1.8, "x", "steel_lt", q=2)
    return g


def roller(m, parent, name, z, y, D, xa, xb, s):
    xc = s * (xa + xb) / 2
    g = m.group(name, (xc, y, z), parent)
    m.disc(g, "roller", (xc, y, z), D, xb - xa, "x", "rubber", q=4)
    m.disc(g, "hub", (xc, y, z), D * 0.45, xb - xa + 0.8, "x", "steel", q=2)
    return g


def tracks(m, root, xa, xb, circles, pitch, thick, link_mat="track"):
    """One track group per side; circles = [(z, y, r), ...] the track wraps around."""
    links, real_pitch = track_links(circles, pitch, thick)
    for side, s in SIDES:
        g = m.group(f"track_{side}", (s * (xa + xb) / 2, 0, 0), root)
        for i, (p0, p1) in enumerate(links):
            m.slab_yz(g, f"link_{i}", p0, p1, s * xa, s * xb, thick, link_mat, extend=0.1)
    return len(links), real_pitch


def fill_under_slope(m, parent, name, x0, x1, y_floor, y_top, z_of_y, z_back, steps=8, mat="paint"):
    """Fill the triangular volume under a sloped plate with horizontal slices (hidden by the plate)."""
    h = (y_top - y_floor) / steps
    for k in range(steps):
        ya, yb = y_floor + k * h, y_floor + (k + 1) * h
        zf = max(z_of_y(ya), z_of_y(yb)) if z_back > z_of_y(yb) else min(z_of_y(ya), z_of_y(yb))
        m.box(parent, name, (x0, ya, zf), (x1, yb, z_back), mat)


def barrel(m, parent, segments, y, x=0.0, mat="steel", z0=0.0):
    """segments: list of (length, diameter[, material]) running from z0 towards -Z (north).
    returns z of the muzzle."""
    z = z0
    for seg in segments:
        L, D = seg[0], seg[1]
        mt = seg[2] if len(seg) > 2 else mat
        m.disc(parent, "barrel", (x, y, z - L / 2), D, L, "z", mt)
        z -= L
    return z


def muzzle_brake(m, parent, x, y, z, D, L, mat="steel", baffles=2):
    """German style multi-baffle muzzle brake; z = rear end, extends towards -Z."""
    seg = L / (baffles * 2 + 1)
    zz = z
    for k in range(baffles * 2 + 1):
        if k % 2 == 0:
            m.disc(parent, "muzzle_brake", (x, y, zz - seg / 2), D, seg, "z", mat)
        else:
            m.disc(parent, "muzzle_brake", (x, y, zz - seg / 2), D * 0.62, seg, "z", mat, q=2)
            m.boxc(parent, "muzzle_brake", (x, y, zz - seg / 2), (D * 1.05, D * 0.5, seg), mat)
        zz -= seg
    return zz


def muzzle_face(m, parent, x, y, z, D):
    """Dark bore decal on the muzzle (z = muzzle plane)."""
    m.decal(parent, "bore", (x, y, z), (D * 0.82, D * 0.82), "north", "bore")


def seat(m, parent, name, pos):
    """Empty bone marking a crew / passenger position (for mount plugins)."""
    return m.group(name, pos, parent)


def jerrycan(m, parent, center, mat="paint_dk"):
    m.boxc(parent, "jerrycan", center, (2.6, 5.4, 4.2), mat)
    m.boxc(parent, "jerrycan", (center[0], center[1] + 3.0, center[2]), (1.0, 0.8, 2.4), "steel")


def shovel(m, parent, p0, p1, axis_x=False):
    """Shovel lying flat along Z (or X) between p0 and p1 (3D)."""
    (x0, y0, z0), (x1, y1, z1) = p0, p1
    if axis_x:
        m.box(parent, "shovel_handle", (x0, y0, z0 - 0.35), (x1 - 3.2, y0 + 0.7, z0 + 0.35), "wood")
        m.box(parent, "shovel_blade", (x1 - 3.2, y0, z0 - 1.3), (x1, y0 + 0.4, z0 + 1.3), "steel")
    else:
        m.box(parent, "shovel_handle", (x0 - 0.35, y0, z0), (x0 + 0.35, y0 + 0.7, z1 - 3.2), "wood")
        m.box(parent, "shovel_blade", (x0 - 1.3, y0, z1 - 3.2), (x0 + 1.3, y0 + 0.4, z1), "steel")


def axe(m, parent, x, y, z0, z1, vertical_face="east"):
    m.box(parent, "axe_handle", (x - 0.35, y - 0.35, z0), (x + 0.35, y + 0.35, z1), "wood")
    m.box(parent, "axe_head", (x - 0.4, y - 0.6, z1 - 0.2), (x + 0.4, y + 1.8, z1 + 1.2), "steel")


def tow_cable(m, parent, x, y, z0, z1, side_face=True):
    m.box(parent, "tow_cable", (x - 0.4, y - 0.4, z0), (x + 0.4, y + 0.4, z1), "cable")
    for z in (z0, z1):
        m.boxc(parent, "tow_cable_eye", (x, y, z), (0.8, 1.6, 1.6), "steel")
