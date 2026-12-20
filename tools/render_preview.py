"""
Render preview images of .bbmodel files (cube-only Generic models) without Blockbench.

Implements Blockbench's conventions: element/group rotation about their origin with Euler
order ZYX, face corner <-> UV corner mapping identical to three.js BoxGeometry as used by
Blockbench, nearest-neighbour texture sampling and alpha cut-out.

usage: python render_preview.py model.bbmodel out.png
"""
import base64
import io
import json
import math
import sys

import numpy as np
from PIL import Image, ImageDraw


def rx(a):
    a = math.radians(a); c, s = math.cos(a), math.sin(a)
    return np.array([[1, 0, 0], [0, c, -s], [0, s, c]])


def ry(a):
    a = math.radians(a); c, s = math.cos(a), math.sin(a)
    return np.array([[c, 0, s], [0, 1, 0], [-s, 0, c]])


def rz(a):
    a = math.radians(a); c, s = math.cos(a), math.sin(a)
    return np.array([[c, -s, 0], [s, c, 0], [0, 0, 1]])


def affine(origin, rot):
    """4x4: translate(origin) * R * translate(-origin)"""
    M = np.eye(4)
    if rot:
        R = rz(rot[2]) @ ry(rot[1]) @ rx(rot[0])
        o = np.array(origin, float)
        M[:3, :3] = R
        M[:3, 3] = o - R @ o
    return M


# face -> (TL, TR, BL, BR) corners, as index triples into (min,max) per axis (0=min, 1=max)
FACE_CORNERS = {
    "north": [(1, 1, 0), (0, 1, 0), (1, 0, 0), (0, 0, 0)],
    "south": [(0, 1, 1), (1, 1, 1), (0, 0, 1), (1, 0, 1)],
    "east":  [(1, 1, 1), (1, 1, 0), (1, 0, 1), (1, 0, 0)],
    "west":  [(0, 1, 0), (0, 1, 1), (0, 0, 0), (0, 0, 1)],
    "up":    [(0, 1, 0), (1, 1, 0), (0, 1, 1), (1, 1, 1)],
    "down":  [(0, 0, 1), (1, 0, 1), (0, 0, 0), (1, 0, 0)],
}


def animation_pose(data, name, t):
    """{bone name: (rotation, position)} of animation `name` at time t (linear keyframes), in the
    bones' own convention (format 4.x files store rotation X/Y and position X negated)."""
    anim = next(a for a in data.get("animations", []) if a["name"] == name)
    pose = {}
    for an in anim["animators"].values():
        out = []
        for ch, flip in (("rotation", (-1, -1, 1)), ("position", (-1, 1, 1))):
            kfs = sorted((kf["time"], [float(kf["data_points"][0][a]) * f for a, f in zip("xyz", flip)])
                         for kf in an.get("keyframes", []) if kf["channel"] == ch)
            if not kfs:
                out.append((0.0, 0.0, 0.0))
            elif t <= kfs[0][0]:
                out.append(tuple(kfs[0][1]))
            elif t >= kfs[-1][0]:
                out.append(tuple(kfs[-1][1]))
            else:
                (t0, v0), (t1, v1) = next((a, b) for a, b in zip(kfs, kfs[1:]) if a[0] <= t <= b[0])
                k = (t - t0) / (t1 - t0) if t1 > t0 else 1.0
                out.append(tuple(a + (b - a) * k for a, b in zip(v0, v1)))
        pose[an["name"]] = tuple(out)
    return pose


def load(path, pose=None):
    """pose: optional {bone name: (rotation offset, position offset)} applied like Blockbench's
    animation preview (added to the bone's rotation, bone moved in its parent's space)."""
    data = json.load(open(path))
    pose = pose or {}
    texs = []
    for tex in data["textures"]:
        img = Image.open(io.BytesIO(base64.b64decode(tex["source"].split(",", 1)[1]))).convert("RGBA")
        tw, th = tex.get("uv_width", img.width), tex.get("uv_height", img.height)
        texs.append((np.asarray(img).astype(np.float32), (img.width / tw, img.height / th)))
    els = {e["uuid"]: e for e in data["elements"]}
    tris = []  # (3x3 world pts, 3x2 uv)

    def emit(e, M):
        lo, hi = np.array(e["from"], float), np.array(e["to"], float)
        Me = M @ affine(e.get("origin", [0, 0, 0]), e.get("rotation"))
        for fname, face in e["faces"].items():
            if face.get("texture") is None:
                continue
            c = []
            for idx in FACE_CORNERS[fname]:
                p = np.array([hi[i] if idx[i] else lo[i] for i in range(3)] + [1.0])
                c.append((Me @ p)[:3])
            u1, v1, u2, v2 = face["uv"]
            # corners clockwise from top left get UV corner (i - k) mod 4, k = rotation / 90
            cyc = [(u1, v1), (u2, v1), (u2, v2), (u1, v2)]
            k = int(face.get("rotation", 0)) // 90
            tl, tr, br, bl = (cyc[(i - k) % 4] for i in range(4))
            uv = [tl, tr, bl, br]
            ti = face["texture"]
            tris.append((np.array([c[0], c[1], c[2]]), np.array([uv[0], uv[1], uv[2]]), ti))
            tris.append((np.array([c[1], c[3], c[2]]), np.array([uv[1], uv[3], uv[2]]), ti))

    def walk(items, M):
        for it in items:
            if isinstance(it, str):
                emit(els[it], M)
            else:
                rot, pos = pose.get(it["name"], ((0, 0, 0), (0, 0, 0)))
                rest = it.get("rotation") or (0, 0, 0)
                T = np.eye(4)
                T[:3, 3] = pos
                walk(it.get("children", []), M @ T @ affine(it["origin"], [a + b for a, b in zip(rest, rot)]))
    walk(data["outliner"], np.eye(4))
    return tris, texs, None, data


def view_bounds(tris, yaw, pitch):
    """(min, max) of the model in view space; pass several merged ones to render() as `bounds`
    to keep the framing fixed across animation frames."""
    v = np.array([t[0] for t in tris]).reshape(-1, 3) @ (rx(pitch) @ ry(-yaw)).T
    return v.min(0), v.max(0)


def render(tris, texs, _unused, yaw, pitch, W, H, ss=2, light=(-0.45, 0.8, -0.4), bounds=None):
    W2, H2 = W * ss, H * ss
    cam = rx(pitch) @ ry(-yaw)  # world -> view (looking down -z in view space)
    mn, mx = bounds if bounds is not None else view_bounds(tris, yaw, pitch)
    scale = 0.9 * min(W2 / (mx[0] - mn[0]), H2 / (mx[1] - mn[1]))
    cxy = (mn[:2] + mx[:2]) / 2
    zbuf = np.full((H2, W2), -1e9, np.float32)
    col = np.zeros((H2, W2, 3), np.float32)
    # background
    g = np.linspace(0, 1, H2)[:, None, None]
    col[:] = (1 - g) * np.array([206, 212, 218]) + g * np.array([150, 156, 164])
    L = np.array(light, float); L /= np.linalg.norm(L)
    for P, UV, ti in tris:
        tex, tscale = texs[ti]
        th_, tw_ = tex.shape[0], tex.shape[1]
        n = np.cross(P[1] - P[0], P[2] - P[0])
        nn = np.linalg.norm(n)
        if nn < 1e-9:
            continue
        n /= nn
        Pv = P @ cam.T
        if (np.cross(Pv[1] - Pv[0], Pv[2] - Pv[0]))[2] <= 0:
            pass  # two-sided: keep all faces (thin plates)
        shade = 0.55 + 0.45 * max(0.0, float(n @ L)) + 0.08 * n[1]
        X = (Pv[:, 0] - cxy[0]) * scale + W2 / 2
        Y = H2 / 2 - (Pv[:, 1] - cxy[1]) * scale
        Z = Pv[:, 2]
        x0, x1 = int(max(0, math.floor(X.min()))), int(min(W2 - 1, math.ceil(X.max())))
        y0, y1 = int(max(0, math.floor(Y.min()))), int(min(H2 - 1, math.ceil(Y.max())))
        if x1 < x0 or y1 < y0:
            continue
        yy, xx = np.mgrid[y0:y1 + 1, x0:x1 + 1] + 0.5
        d = (Y[1] - Y[2]) * (X[0] - X[2]) + (X[2] - X[1]) * (Y[0] - Y[2])
        if abs(d) < 1e-12:
            continue
        a = ((Y[1] - Y[2]) * (xx - X[2]) + (X[2] - X[1]) * (yy - Y[2])) / d
        b = ((Y[2] - Y[0]) * (xx - X[2]) + (X[0] - X[2]) * (yy - Y[2])) / d
        c = 1 - a - b
        m = (a >= -1e-4) & (b >= -1e-4) & (c >= -1e-4)
        if not m.any():
            continue
        z = a * Z[0] + b * Z[1] + c * Z[2]
        u = (a * UV[0, 0] + b * UV[1, 0] + c * UV[2, 0]) * tscale[0]
        vv = (a * UV[0, 1] + b * UV[1, 1] + c * UV[2, 1]) * tscale[1]
        # nearest texel, clamped inside the face's UV rectangle (avoid bleeding)
        umin, umax = UV[:, 0].min() * tscale[0], UV[:, 0].max() * tscale[0]
        vmin, vmax = UV[:, 1].min() * tscale[1], UV[:, 1].max() * tscale[1]
        ui = np.clip(np.floor(np.clip(u, umin, umax - 1e-3)), 0, tw_ - 1).astype(int)
        vi = np.clip(np.floor(np.clip(vv, vmin, vmax - 1e-3)), 0, th_ - 1).astype(int)
        texel = tex[vi, ui]
        m &= texel[..., 3] > 127
        sub = zbuf[y0:y1 + 1, x0:x1 + 1]
        m &= z > sub
        sub[m] = z[m]
        col[y0:y1 + 1, x0:x1 + 1][m] = texel[..., :3][m] * shade
    img = Image.fromarray(np.clip(col, 0, 255).astype(np.uint8))
    return img.resize((W, H), Image.LANCZOS)


VIEWS = [("front-left 3/4", 215, 22), ("rear-right 3/4", 35, 22), ("left side", 270, 0), ("top", 180, 89.9)]


def sheet(path, out, title=None, W=760, H=460):
    tris, tex, ts, data = load(path)
    tiles = []
    for name, yaw, pitch in VIEWS:
        im = render(tris, tex, ts, yaw, pitch, W, H)
        d = ImageDraw.Draw(im)
        d.text((10, 8), name, fill=(30, 30, 30))
        tiles.append(im)
    S = Image.new("RGB", (W * 2, H * 2 + 30), (40, 42, 46))
    for i, t in enumerate(tiles):
        S.paste(t, ((i % 2) * W, 30 + (i // 2) * H))
    ImageDraw.Draw(S).text((10, 9), title or data["name"], fill=(235, 235, 235))
    S.save(out)


def hero(path, out, W=1200, H=720, yaw=215, pitch=20):
    tris, tex, ts, data = load(path)
    render(tris, tex, ts, yaw, pitch, W, H, ss=2).save(out)


def overview(paths, out, W=640, H=360, yaw=215, pitch=22, cols=3, labels=None):
    """Grid of hero renders of several models, optionally labelled."""
    tiles = []
    for i, p in enumerate(paths):
        tris, tex, ts, data = load(p)
        im = render(tris, tex, ts, yaw, pitch, W, H)
        if labels:
            ImageDraw.Draw(im).text((10, 8), labels[i], fill=(30, 30, 30))
        tiles.append(im)
    rows = (len(tiles) + cols - 1) // cols
    S = Image.new("RGB", (W * cols, H * rows), (40, 42, 46))
    for i, t in enumerate(tiles):
        S.paste(t, ((i % cols) * W, (i // cols) * H))
    S.save(out)


if __name__ == "__main__":
    sheet(sys.argv[1], sys.argv[2])
