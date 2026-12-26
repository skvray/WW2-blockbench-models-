"""Lightweight ("lite") versions of the models, for servers that run many vehicles at once.

Entity-model plugins show each bone as a display entity, and a bone whose cubes are not all
at Minecraft's own element angles (0, +-22.5 or +-45 degrees about one axis) costs one extra
display entity per extra angle (or is rejected by plugins that only accept those angles).
make_lite() rebuilds a full Model so that:

  * every cube's rotation is one Minecraft accepts. Cubes keep their size and position; their
    rotations are snapped to the nearest angle Minecraft can show. A part whose cubes all share
    one rotation (a sloped plate with the bolts and markings on it) is snapped as a whole about
    its own centre, so it stays in one piece. No corner of any cube moves more than DELTA units
    (pixels; MARK_DELTA for the marking plates, which are lifted clear of stepped surfaces). Where snapping would move a part further than that, the part goes into a static
    sub-bone (`<bone>_part<n>`) that carries its exact angle.
  * bones that never move are merged into the nearest animated bone above them, or into the
    model's body (hull / fuselage / gun root). Each remaining bone with cubes is one display.
  * tanks' road wheels and return rollers are part of the suspension, so the `drive` animation
    only turns the drive sprockets and idlers. Every other animation is unchanged.
  * cube faces hidden inside other cubes of the same rigid part are left out (no texture), and
    cubes with no visible face at all are removed.

The panel texture is painted afterwards from the new geometry, at the same 1 px per unit.
"""
import copy
import itertools
import math

import numpy as np

from bbgen import CLEAR, DECAL_KEYS, MAT_MODE, Cube, Group, euler_to_mat, mat_to_euler

DELTA = 0.75     # largest corner movement allowed when snapping a part, in units (1/16 block)
MARK_DELTA = 1.0  # the same for marking plates, which may also be lifted clear (raise_markings)
BODY = {"tanks": "hull", "fighters": "fuselage"}   # artillery: the root bone
DROP_ANIMATED = {"tanks": ("wheel_", "roller_")}    # bones whose animation the lite model drops
FACES = ("north", "east", "south", "west", "up", "down")
NORMAL = {"east": (0, 1), "west": (0, -1), "up": (1, 1), "down": (1, -1), "south": (2, 1), "north": (2, -1)}
FACE_OF = {v: k for k, v in NORMAL.items()}
FACE_CORNERS = {  # TL, TR, BL, BR (0 = min, 1 = max per axis), as Blockbench lays out face UVs
    "north": [(1, 1, 0), (0, 1, 0), (1, 0, 0), (0, 0, 0)],
    "south": [(0, 1, 1), (1, 1, 1), (0, 0, 1), (1, 0, 1)],
    "east": [(1, 1, 1), (1, 1, 0), (1, 0, 1), (1, 0, 0)],
    "west": [(0, 1, 0), (0, 1, 1), (0, 0, 0), (0, 0, 1)],
    "up": [(0, 1, 0), (1, 1, 0), (0, 1, 1), (1, 1, 1)],
    "down": [(0, 0, 1), (1, 0, 1), (0, 0, 0), (1, 0, 0)],
}

# Minecraft element rotations: none, or 22.5 / 45 degrees either way about one axis
ELEMENT_ROTS = [None] + [tuple(a if i == ax else 0.0 for i in range(3))
                         for a in (22.5, -22.5, 45.0, -45.0) for ax in range(3)]
E_MATS = [np.eye(3) if r is None else euler_to_mat(r) for r in ELEMENT_ROTS]
# the 24 quarter-turn rotations: an axis-aligned box turned by one is another axis-aligned box
P_MATS = [np.eye(3)]
for _perm in itertools.permutations(range(3)):
    for _sg in itertools.product((1, -1), repeat=3):
        _M = np.zeros((3, 3))
        for _i, _j in enumerate(_perm):
            _M[_i, _j] = _sg[_i]
        if np.linalg.det(_M) > 0 and not np.allclose(_M, np.eye(3)):
            P_MATS.append(_M)
# every orientation a cube can take inside one display: element rotation E after quarter turn P
ORIENT = [(e, p) for e in range(len(E_MATS)) for p in range(len(P_MATS))]
ORIENT_M = np.array([E_MATS[e] @ P_MATS[p] for e, p in ORIENT])
ORIENT_NO_TURN = np.array([k for k, (e, p) in enumerate(ORIENT) if p == 0])


def _aff(origin, rot):
    M = np.eye(4)
    if rot:
        o = np.array(origin, float)
        R = euler_to_mat(rot)
        M[:3, :3] = R
        M[:3, 3] = o - R @ o
    return M


def _rest_matrices(m):
    """{group: 4x4 rest transform of the group (its own and all its parents' rotations)}"""
    out = {}

    def walk(items, M):
        for it in items:
            if isinstance(it, Group):
                Mg = M @ _aff(it.origin, it.rotation)
                out[it] = Mg
                walk(it.children, Mg)
    walk(m.root, np.eye(4))
    return out


def _parents(m):
    out = {}

    def walk(items, parent):
        for it in items:
            out[it] = parent
            if isinstance(it, Group):
                walk(it.children, it)
    walk(m.root, None)
    return out


class _Piece:
    """A cube in its target bone's frame: rotation R, centre c, half size h (old box axes)."""

    def __init__(self, cube, T):
        R = euler_to_mat(cube.rotation) if cube.rotation else np.eye(3)
        o = np.array(cube.origin, float)
        lo, hi = np.array(cube.frm, float), np.array(cube.to, float)
        c = o + R @ ((lo + hi) / 2 - o)
        self.cube = cube
        self.R = T[:3, :3] @ R
        self.c = T[:3, :3] @ c + T[:3, 3]
        self.h = (hi - lo) / 2
        self.decal = any(f in DECAL_KEYS for f in cube.faces.values())

    def corners(self):
        s = np.array([[sx, sy, sz] for sx in (1, -1) for sy in (1, -1) for sz in (1, -1)], float)
        return self.c + (s * self.h) @ self.R.T


def _clusters(pieces):
    """Pieces that share one rotation are one rigid part."""
    out = {}
    for p in pieces:
        key = tuple(np.round(p.R, 5).ravel())
        out.setdefault(key, []).append(p)
    return list(out.values())


def _fit(cluster, D, M):
    """Best (orientation index, max corner movement) for snapping the whole cluster inside a
    display rotated by D: the cluster turns rigidly about its centre by dR = D @ O @ R^-1.
    M: the bone's rest transform; a part may not be pushed further below the ground (y = 0)."""
    R = cluster[0].R
    allowed = ORIENT_NO_TURN if any(p.decal for p in cluster) else np.arange(len(ORIENT))
    X = np.concatenate([p.corners() for p in cluster])
    piv = np.mean([p.c for p in cluster], axis=0)
    V = X - piv                                             # (n, 3)
    dR = np.einsum("ij,ajk,lk->ail", D, ORIENT_M[allowed], R)   # D @ O @ R^T for each O
    moved = np.einsum("aij,nj->ani", dR, V) - V[None]
    err = np.linalg.norm(moved, axis=2).max(1)
    y_old = X @ M[1, :3] + M[1, 3]
    y_new = (V[None] + moved + piv) @ M[1, :3] + M[1, 3]
    err[y_new.min(1) < min(y_old.min(), 0.0) - 0.005] = np.inf
    # keep the box's faces where they were (no quarter turn) whenever that is close enough, so
    # each face keeps its texture layout; otherwise take the closest orientation of all
    no_turn = np.isin(allowed, ORIENT_NO_TURN)
    if (err[no_turn] <= DELTA).any():
        err = np.where(no_turn, err, np.inf)
    # equivalent orientations (a box at -45 deg, or at +45 deg with two sides swapped) fit
    # equally well: take the first in a fixed order, not whichever wins by rounding noise
    k = int(np.flatnonzero(err <= err.min() + 1e-7)[0])
    return int(allowed[k]), float(err[k])


def _new_faces(cube, p_idx, old_uv):
    """Face materials (and UV fixes for full-swatch faces) after turning the box by P_MATS[p_idx].
    old_uv: {face: [u1, v1, u2, v2]} of the faces whose texture orientation must be kept."""
    P = P_MATS[p_idx]
    faces, fix, moved = {}, {}, {}
    lo, hi = np.array(cube.frm, float), np.array(cube.to, float)
    h = (hi - lo) / 2
    # new half sizes: the old ones in the new axis order (exact, no arithmetic, so the face
    # sizes the painter rounds to whole pixels are the same on every machine)
    hn = np.array([h[int(np.argmax(np.abs(P[i])))] for i in range(3)])
    for f, mat in cube.faces.items():
        ax, sg = NORMAL[f]
        n = P[:, ax] * sg
        nax = int(np.argmax(np.abs(n)))
        nf = FACE_OF[(nax, int(round(n[nax])))]
        faces[nf] = mat
        moved[f] = nf
        if f in old_uv:
            u1, v1, u2, v2 = old_uv[f]
            uv_old = [(u1, v1), (u2, v1), (u1, v2), (u2, v2)]          # TL, TR, BL, BR
            pos_old = [P @ (np.array(k, float) * 2 - 1) * h for k in FACE_CORNERS[f]]
            pos_new = [(np.array(k, float) * 2 - 1) * hn for k in FACE_CORNERS[nf]]
            want = []
            for q in pos_new:
                j = int(np.argmin([np.linalg.norm(q - po) for po in pos_old]))
                want.append(uv_old[j])
            # Blockbench: with face rotation r = 90k, the corner at clockwise position i
            # (TL, TR, BR, BL) shows UV corner (i - k) mod 4 of (u1v1, u2v1, u2v2, u1v2)
            d = [want[0], want[1], want[3], want[2]]
            for k in range(4):
                C = [d[(j + k) % 4] for j in range(4)]
                if (abs(C[0][1] - C[1][1]) < 1e-9 and abs(C[1][0] - C[2][0]) < 1e-9
                        and abs(C[2][1] - C[3][1]) < 1e-9 and abs(C[3][0] - C[0][0]) < 1e-9):
                    fix[nf] = ([C[0][0], C[0][1], C[2][0], C[2][1]], 90 * k)
                    break
            else:
                raise RuntimeError(f"no UV rotation keeps {cube.name}.{f} the right way round")
    return faces, fix, hn, moved


def _keep_orientation(m, cube):
    """Faces whose texture is drawn whole from the swatch (not painted per face)."""
    out = {}
    for f, mat in cube.faces.items():
        if mat == CLEAR or mat in DECAL_KEYS:
            continue
        if MAT_MODE.get(mat) == "full":
            out[f] = m._face_uv(cube, f, mat)
    return out


def _snap_bone(m, bone, pieces, M, report):
    """Rebuild bone's cubes from pieces, adding static sub-bones where needed."""
    clusters = _clusters(pieces)
    left = list(range(len(clusters)))
    groups = []
    D = np.eye(3)
    fits = {i: _fit(clusters[i], D, M) for i in left}
    first = [i for i in left if fits[i][1] <= DELTA]
    groups.append((D, first, fits))
    left = [i for i in left if i not in set(first)]
    while left:
        best = None
        for i in left:
            Dc = clusters[i][0].R
            f = {j: _fit(clusters[j], Dc, M) for j in left}
            cov = [j for j in left if f[j][1] <= DELTA]
            if best is None or len(cov) > len(best[1]):
                best = (Dc, cov, f)
        groups.append(best)
        left = [i for i in left if i not in set(best[1])]

    worst = 0.0
    for gi, (D, members, fits) in enumerate(groups):
        if not members:
            continue
        if gi == 0:
            holder, q = bone, None
        else:
            cents = np.concatenate([[p.c for p in clusters[i]] for i in members])
            q = np.round(cents.mean(0), 4)
            holder = Group(m, f"{bone.name}_part{gi}", list(q), [round(v, 4) for v in mat_to_euler(D)])
            if holder.name in m.group_names:
                raise ValueError(f"bone name {holder.name} already used in {m.ident}")
            m.group_names.add(holder.name)
            m._sub_bones.add(holder)
            bone.children.append(holder)
        for i in members:
            o_idx, err = fits[i]
            worst = max(worst, err)
            e_idx, p_idx = ORIENT[o_idx]
            cl = clusters[i]
            piv = np.mean([p.c for p in cl], axis=0)
            dR = D @ ORIENT_M[o_idx] @ cl[0].R.T
            for p in cl:
                cube = p.cube
                keep = _keep_orientation(m, cube) if p_idx else {}
                faces, fix, hn, moved = _new_faces(cube, p_idx, keep)
                m._face_moved[cube.uuid] = moved
                cw = piv + dR @ (p.c - piv)                     # new centre in the bone's frame
                cl_ = cw if q is None else q + D.T @ (cw - q)   # ... in the holder's frame
                cl_ = np.round(cl_, 4)                          # the precision files store
                cube.frm = list(cl_ - hn)
                cube.to = list(cl_ + hn)
                cube.origin = list(cl_)
                r = ELEMENT_ROTS[e_idx]
                cube.rotation = list(r) if r else None
                cube.faces = faces
                for f in FACES:
                    m._face_override.pop((cube.uuid, f), None)
                for f, v in fix.items():
                    m._face_override[(cube.uuid, f)] = v
                holder.children.append(cube)
    report[bone.name] = (sum(1 for D, mem, _ in groups if mem), worst)


def lite_buried_faces(m, rigid, step=0.25, inset=0.05, lift=0.02):
    """Like Model.buried_faces, but a face can be hidden by any cube of the same rigid part
    (a bone together with its static sub-bones), and sampled twice as densely: a face called
    hidden here gets no texture at all, so a missed sliver would be a hole. rigid: {group: rigid key}."""
    transparent = set(DECAL_KEYS) | {CLEAR}
    mats = m.cube_matrices()
    parents = _parents(m)
    sets = {}
    for c in m.elements:
        sets.setdefault(rigid[parents[c]], []).append(c)
    hidden = set()

    def world(c):
        return mats[c.uuid] @ _aff(c.origin, c.rotation)

    for cubes in sets.values():
        occ = [c for c in cubes if not (set(c.faces.values()) & transparent)]
        if len(cubes) < 2 or not occ:
            continue
        W = np.array([world(c) for c in occ])
        Winv = np.linalg.inv(W)
        LO = np.array([c.frm for c in occ], float) + 1e-4
        HI = np.array([c.to for c in occ], float) - 1e-4
        corners = np.array([[(i >> k) & 1 for k in range(3)] for i in range(8)], float)
        C = LO[:, None, :] + corners[None] * (HI - LO)[:, None, :]
        Cw = np.einsum("nij,nkj->nki", W[:, :3, :3], C) + W[:, None, :3, 3]
        BLO, BHI = Cw.min(1), Cw.max(1)
        idx = {id(c): i for i, c in enumerate(occ)}
        for c in cubes:
            Wc = world(c)
            lo, hi = np.array(c.frm, float), np.array(c.to, float)
            for f, fmat in c.faces.items():
                if fmat in transparent:
                    continue
                ax, sgn = NORMAL[f]
                u_ax, v_ax = [a for a in range(3) if a != ax]
                du, dv = hi[u_ax] - lo[u_ax], hi[v_ax] - lo[v_ax]
                nu, nv = int(math.ceil(du / step)) + 1, int(math.ceil(dv / step)) + 1
                uu = lo[u_ax] + min(inset, du / 4) + np.linspace(0, 1, nu) * (du - 2 * min(inset, du / 4))
                vv = lo[v_ax] + min(inset, dv / 4) + np.linspace(0, 1, nv) * (dv - 2 * min(inset, dv / 4))
                Pl = np.zeros((nu * nv, 3))
                Pl[:, u_ax] = np.repeat(uu, nv)
                Pl[:, v_ax] = np.tile(vv, nu)
                Pl[:, ax] = (hi[ax] if sgn > 0 else lo[ax]) + sgn * lift
                Pw = Pl @ Wc[:3, :3].T + Wc[:3, 3]
                plo, phi = Pw.min(0), Pw.max(0)
                cand = np.where(np.all(BLO <= phi, 1) & np.all(BHI >= plo, 1))[0]
                cand = cand[cand != idx.get(id(c), -1)]
                if len(cand) == 0:
                    continue
                L = np.einsum("nij,kj->nki", Winv[cand][:, :3, :3], Pw) + Winv[cand][:, None, :3, 3]
                inside = np.all((L > LO[cand][:, None, :]) & (L < HI[cand][:, None, :]), axis=2)
                if inside.any(0).all():
                    hidden.add((c.uuid, f))
    return hidden


def raise_markings(m, rigid, step=0.02, limit=0.75):
    """Squaring off a tapered surface leaves steps, and a marking plate lying across one can sink
    into the higher side. Move each such plate straight out, just as far as uncovers it (a fitting
    that stands on a marking keeps covering it). Returns the number of plates moved."""
    mats = m.cube_matrices()
    parents = _parents(m)
    sets = {}
    for c in m.elements:
        if CLEAR not in c.faces.values():
            sets.setdefault(rigid[parents[c]], []).append(c)
    moved = 0
    for c in m.elements:
        faces = [f for f, mat in c.faces.items() if mat != CLEAR]
        if len(faces) != 1 or CLEAR not in c.faces.values():
            continue
        ax, sgn = NORMAL[faces[0]]
        occ = sets.get(rigid[parents[c]], [])
        W = mats[c.uuid] @ _aff(c.origin, c.rotation)
        T = [np.linalg.inv(mats[o.uuid] @ _aff(o.origin, o.rotation)) @ W for o in occ]
        lo, hi = np.array(c.frm, float), np.array(c.to, float)
        u, v = [a for a in range(3) if a != ax]
        P = np.ones((21 * 21, 4))
        P[:, u] = np.repeat(np.linspace(lo[u] + 0.05, hi[u] - 0.05, 21), 21)
        P[:, v] = np.tile(np.linspace(lo[v] + 0.05, hi[v] - 0.05, 21), 21)

        def covered(d):
            P[:, ax] = (hi[ax] if sgn > 0 else lo[ax]) + sgn * d
            hit = np.zeros(len(P), bool)
            for o, t in zip(occ, T):
                L = np.round((P @ t.T)[:, :3], 5)
                hit |= np.all((L > np.array(o.frm) + 1e-4) & (L < np.array(o.to) - 1e-4), 1)
            return float(hit.mean())
        cov = [covered(k * step) for k in range(int(limit / step) + 1)]
        n = next(k for k, a in enumerate(cov) if a <= min(cov) + 0.01)
        if n:
            d = round((n + 1) * step, 4) * sgn
            c.frm[ax] += d
            c.to[ax] += d
            c.origin = [o + (d if a == ax and not c.rotation else 0.0) for a, o in enumerate(c.origin)]
            moved += 1
    return moved


def make_lite(full, kind, drop_hidden_cubes=True):
    """A lite copy of the (unsaved) full model `full`. kind: tanks / artillery / fighters.
    Returns (model, {bone: (displays, largest corner movement)}). drop_hidden_cubes=False keeps
    cubes whose faces are all hidden (for testing the hidden-face test)."""
    m = copy.deepcopy(full)
    m.nudged = 0
    m.ident = full.ident + "_lite"
    m.title = full.title + " (lite)"
    m._face_override = {}
    m._sub_bones = set()
    m._face_moved = {}
    m.omit_hidden = True

    # 1. animations: drop the tracks of bones the lite model merges away
    drop = DROP_ANIMATED.get(kind, ())
    for a in m.animations:
        a.tracks = [t for t in a.tracks if not t[0].name.startswith(drop)]
    m.animations = [a for a in m.animations if a.tracks]
    animated = {t[0] for a in m.animations for t in a.tracks}

    # 2. move the cubes of every static bone to the nearest animated bone above it, or the body
    body = m.group_by_name(BODY.get(kind) or next(g for g in m.root if isinstance(g, Group)).name)
    rest = _rest_matrices(m)
    parents = _parents(m)
    pieces = {}

    def target(g):
        if g in animated or g is body:
            return g
        a = parents[g]
        while a is not None and a not in animated:
            a = parents[a]
        return a if a is not None else body

    had_cubes = set()
    for g in m.groups():
        cubes = [c for c in g.children if isinstance(c, Cube)]
        if cubes:
            had_cubes.add(g)
        t = target(g)
        T = np.linalg.inv(rest[t]) @ rest[g]
        for c in cubes:
            pieces.setdefault(t, []).append(_Piece(c, T))
        g.children = [ch for ch in g.children if not isinstance(ch, Cube)]

    # 3. snap each display bone's cubes (adds sub-bones where needed)
    report = {}
    order = {id(c): i for i, c in enumerate(m.elements)}
    for g in m.groups():
        if g in pieces:
            _snap_bone(m, g, sorted(pieces[g], key=lambda p: order[id(p.cube)]), rest[g], report)

    # 4. remove bones left empty (they had cubes, now have no children and nothing animates them)
    def prune(items):
        out = []
        for it in items:
            if isinstance(it, Group):
                it.children = prune(it.children)
                if it in had_cubes and not it.children and it not in animated:
                    m.group_names.discard(it.name)
                    continue
            out.append(it)
        return out
    m.root = prune(m.root)

    # 5. hidden faces: left out; cubes with nothing left to show: removed
    parents = _parents(m)
    rigid = {g: (parents[g] if g in m._sub_bones else g) for g in m.groups()}
    raise_markings(m, rigid)
    # snapping can line faces up: stop them flickering. Moved faces can uncover others and
    # removed cubes no longer cover anything, so repeat until hidden faces, removals and the
    # coplanar fixes all settle.
    report["_removed"] = 0
    for _ in range(5):
        hidden = lite_buried_faces(m, rigid)
        gone = {c.uuid for c in m.elements if all((c.uuid, f) in hidden for f in c.faces)} if drop_hidden_cubes else set()
        m.elements = [c for c in m.elements if c.uuid not in gone]
        for g in m.groups():
            g.children = [ch for ch in g.children if not (isinstance(ch, Cube) and ch.uuid in gone)]
        hidden = {k for k in hidden if k[0] not in gone}
        report["_removed"] += len(gone)
        n = m.fix_coplanar(hidden)
        m.nudged += n
        if not n:
            break
    else:
        raise RuntimeError(f"{m.ident}: hidden faces and coplanar fixes do not settle")
    m.fixed_hidden = hidden
    return m, report


def display_count(data):
    """Bones with at least one cube in a saved .bbmodel (one display entity each when every
    cube rotation is a Minecraft element rotation)."""
    def walk(items):
        n = 0
        for it in items:
            if isinstance(it, dict):
                n += any(isinstance(ch, str) for ch in it.get("children", [])) + walk(it.get("children", []))
        return n
    return walk(data["outliner"])


def legal_rotation(rot):
    """True if a cube rotation is one Minecraft accepts (none, or 22.5/45 deg about one axis)."""
    if not rot:
        return True
    nz = [r for r in rot if abs(r) > 1e-6]
    return len(nz) == 0 or (len(nz) == 1 and any(abs(abs(nz[0]) - a) < 1e-6 for a in (22.5, 45.0)))
