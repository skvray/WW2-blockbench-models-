"""
Starter animations, added to every model at build time.

They show what each bone is for and are a starting point for real animations; they are not
tied to any plugin. Values are in the library's bone convention (see bbgen.Animation):
positive X rotation raises a part that points north, +Z moves a part backwards, positive Y
rotation turns a part that points north to the left (anticlockwise seen from above).

Tanks:      turret_traverse, gun_elevation, fire, drive, hatches_open
Guns:       fire, gun_elevation, traverse, plus trails_close + wheels_roll (towed guns).
            (The Flak 36 outriggers hinge under the turntable, so they cannot fold up without
            passing through it; they have bones but no fold animation.)
Aircraft:   propeller, gear_retract, gear_extend, canopy_open, control_check
"""
import math

import numpy as np

from bbgen import Cube, euler_to_mat

DRIVE_SPEED = 24.0      # units per second (1.5 m/s) for rolling wheels
HATCH_OPEN = 105.0      # degrees
GEAR_FOLD = 87.0        # degrees
TRAIL_GAP = 0.3        # units left between closed trail legs
CONTROL = dict(aileron=18.0, elevator=20.0, rudder=22.0)


def _corners(c):
    lo, hi = np.array(c.frm, float), np.array(c.to, float)
    pts = np.array([[hi[k] if (i >> k) & 1 else lo[k] for k in range(3)] for i in range(8)])
    if c.rotation:
        o = np.array(c.origin, float)
        pts = (euler_to_mat(c.rotation) @ (pts - o).T).T + o
    return pts


def bone_points(g):
    """Corner points of every cube directly inside bone g (bone space, no bone rotations)."""
    pts = [_corners(c) for c in g.children if isinstance(c, Cube)]
    return np.vstack(pts) if pts else np.zeros((0, 3))


def _wheel_radius(g):
    P = bone_points(g)
    o = np.array(g.origin, float)
    return float(np.hypot(P[:, 1] - o[1], P[:, 2] - o[2]).max())


def _bones(m, *prefixes):
    return [g for g in m.groups() if g.name.startswith(prefixes)]



def _spin(a, bones, length, axis=0, sign=-1, speed=DRIVE_SPEED):
    """Rolling wheels: each wheel turns a whole number of times per loop, close to `speed`."""
    for g in bones:
        turns = max(1, round(speed * length / (2 * math.pi * _wheel_radius(g))))
        end = [0.0, 0.0, 0.0]
        end[axis] = sign * 360.0 * turns
        a.rotate(g, [(0, (0, 0, 0)), (length, end)])


def _recoil(m, distance, length=1.0):
    a = m.animation("fire", length, "once")
    a.move("barrel", [(0, (0, 0, 0)), (0.06, (0, 0, distance)), (0.2, (0, 0, distance)), (length, (0, 0, 0))])
    return a


def _elevation(m, depression, elevation, length=4.0):
    a = m.animation("gun_elevation", length, "loop")
    a.rotate("gun", [(0, (0, 0, 0)), (length * 0.3, (elevation, 0, 0)), (length * 0.7, (-depression, 0, 0)),
                     (length, (0, 0, 0))])
    return a


def _hinge_open(a, g, angle, t0=0.0, t1=1.0):
    """Open a hatch / hood about the edge its pivot sits on (X axis for front/rear hinges,
    Z axis for side hinges), always lifting the free edge upwards."""
    P = bone_points(g)
    c = (P.min(0) + P.max(0)) / 2
    dx, dz = g.origin[0] - c[0], g.origin[2] - c[2]
    if abs(dz) >= abs(dx):
        end = (angle if dz > 0 else -angle, 0, 0)
    else:
        end = (0, 0, -angle if dx > 0 else angle)
    a.rotate(g, [(t0, (0, 0, 0)), (t1, end)])


def tank(m, depression, elevation, recoil):
    """depression / elevation: gun limits in degrees; recoil: barrel recoil in units."""
    a = m.animation("turret_traverse", 8.0, "loop")
    a.rotate("turret", [(0, (0, 0, 0)), (8.0, (0, -360, 0))])        # clockwise seen from above
    _elevation(m, depression, elevation)
    _recoil(m, recoil)
    _spin(m.animation("drive", 2.0, "loop"), _bones(m, "wheel_", "sprocket_", "idler_", "roller_"), 2.0)
    a = m.animation("hatches_open", 1.0, "hold")
    for g in _bones(m, "hatch_"):
        _hinge_open(a, g, HATCH_OPEN)


def towed_gun(m, depression, elevation, recoil, traverse):
    """traverse: carriage traverse either side, degrees."""
    _recoil(m, recoil)
    _elevation(m, depression, elevation)
    a = m.animation("traverse", 4.0, "loop")
    a.rotate("carriage", [(0, (0, 0, 0)), (1.0, (0, traverse, 0)), (3.0, (0, -traverse, 0)), (4.0, (0, 0, 0))])
    # close the split trails towards the towing position, stopping where the two legs meet
    a = m.animation("trails_close", 1.5, "hold")
    legs = []
    for name, side in (("trail_left", -1), ("trail_right", 1)):
        g = m.group_by_name(name)
        P = bone_points(g)
        o = np.array(g.origin, float)
        far = P[np.argmax(np.hypot(P[:, 0] - o[0], P[:, 2] - o[2]))]
        full = math.degrees(math.atan2(abs(far[0] - o[0]), far[2] - o[2]))   # leg points straight back
        legs.append((g, side, P, o, full))

    def turned(P, o, ang):
        R = euler_to_mat((0, ang, 0))
        return (R @ (P - o).T).T + o

    frac = 1.0
    while frac > 0:
        (gl, sl, Pl, ol, fl), (gr, sr, Pr, orr, fr) = legs
        gap = turned(Pr, orr, -sr * fr * frac)[:, 0].min() - turned(Pl, ol, -sl * fl * frac)[:, 0].max()
        if gap >= TRAIL_GAP:
            break
        frac -= 0.01
    for g, side, P, o, full in legs:
        a.rotate(g, [(0, (0, 0, 0)), (1.5, (0, round(-side * full * frac, 2), 0))])
    _spin(m.animation("wheels_roll", 2.0, "loop"), _bones(m, "wheel_"), 2.0)


def flak(m, depression, elevation, recoil):
    _recoil(m, recoil)
    _elevation(m, depression, elevation, 6.0)
    a = m.animation("traverse", 8.0, "loop")
    a.rotate("carriage", [(0, (0, 0, 0)), (8.0, (0, -360, 0))])


def aircraft(m, gear):
    """gear: 'out' (wheels fold outwards, Spitfire / Bf 109) or 'in' (inwards)."""
    a = m.animation("propeller", 0.5, "loop")
    a.rotate("propeller", [(0, (0, 0, 0)), (0.5, (0, 0, -360))])       # clockwise seen from the cockpit
    s = -1 if gear == "out" else 1                                       # sign for gear_left
    for name, t0, t1 in (("gear_retract", 0.0, GEAR_FOLD), ("gear_extend", GEAR_FOLD, 0.0)):
        a = m.animation(name, 2.5, "hold")
        a.rotate("gear_left", [(0, (0, 0, s * t0)), (2.5, (0, 0, s * t1))])
        a.rotate("gear_right", [(0, (0, 0, -s * t0)), (2.5, (0, 0, -s * t1))])
    a = m.animation("canopy_open", 1.5, "hold")
    hood = m.group_by_name("canopy")
    P = bone_points(hood)
    if abs(hood.origin[0]) > 1.0:          # side-hinged hood (Bf 109)
        _hinge_open(a, hood, 100.0, 0, 1.5)
    else:                                  # sliding hood: back by about half its length
        a.move(hood, [(0, (0, 0, 0)), (1.5, (0, 0, round(0.55 * np.ptp(P[:, 2]), 2)))])
    a = m.animation("control_check", 4.0, "loop")
    ail, ele, rud = CONTROL["aileron"], CONTROL["elevator"], CONTROL["rudder"]
    a.rotate("aileron_left", [(0, (0, 0, 0)), (0.5, (ail, 0, 0)), (1.0, (-ail, 0, 0)), (1.5, (0, 0, 0))])
    a.rotate("aileron_right", [(0, (0, 0, 0)), (0.5, (-ail, 0, 0)), (1.0, (ail, 0, 0)), (1.5, (0, 0, 0))])
    a.rotate("elevator", [(1.5, (0, 0, 0)), (2.0, (ele, 0, 0)), (2.5, (-ele, 0, 0)), (3.0, (0, 0, 0))])
    a.rotate("rudder", [(3.0, (0, 0, 0)), (3.33, (0, rud, 0)), (3.67, (0, -rud, 0)), (4.0, (0, 0, 0))])
