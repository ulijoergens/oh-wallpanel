#!/usr/bin/env python3
"""Minimal software renderer for the case previews (no OpenGL / PIL needed): orthographic
z-buffer with flat shading, PNG written with zlib.

    python3 render.py out.png azimuth elevation part.stl[:r,g,b] ...   [--width 1400] [--section y=..]

azimuth 0 = looking from the front (desk -Y towards +Y); -90 looks from +X; elevation in degrees.
"""
import struct
import sys
import zlib

import numpy as np
import trimesh


def png(path, img):
    h, w, _ = img.shape
    raw = b"".join(b"\0" + img[y].tobytes() for y in range(h))

    def chunk(t, b):
        return struct.pack(">I", len(b)) + t + b + struct.pack(">I", zlib.crc32(t + b))
    with open(path, "wb") as f:
        f.write(b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", struct.pack(">IIBBBBB", w, h, 8, 2, 0, 0, 0)) +
                chunk(b"IDAT", zlib.compress(raw, 6)) + chunk(b"IEND", b""))


def render(meshes, az, el, width=1400, height=None, clip=None):
    a, e = np.radians(az), np.radians(el)
    fwd = np.array([np.sin(a) * np.cos(e), np.cos(a) * np.cos(e), -np.sin(e)])    # viewing direction
    up0 = np.array([0, 0, 1.0])
    right = np.cross(fwd, up0)
    right /= np.linalg.norm(right)
    up = np.cross(right, fwd)
    tris, cols = [], []
    for m, c in meshes:
        v = m.vertices[m.faces]
        if clip is not None:
            axis, val = clip
            keep = v[:, :, axis].max(1) <= val
            v = v[keep]
        tris.append(v)
        cols.append(np.tile(np.array(c, float), (len(v), 1)))
    tris, cols = np.vstack(tris), np.vstack(cols)
    p = np.stack([tris @ right, tris @ up, tris @ fwd], -1)          # screen x, y, depth
    lo, hi = p[:, :, :2].reshape(-1, 2).min(0), p[:, :, :2].reshape(-1, 2).max(0)
    span = hi - lo
    if height is None:
        height = int(width * span[1] / span[0]) + 1
    s = min((width - 40) / span[0], (height - 40) / span[1])
    off = np.array([(width - span[0] * s) / 2, (height - span[1] * s) / 2])
    xy = (p[:, :, :2] - lo) * s + off
    xy[:, :, 1] = height - xy[:, :, 1]
    n = np.cross(tris[:, 1] - tris[:, 0], tris[:, 2] - tris[:, 0])
    n /= np.linalg.norm(n, axis=1, keepdims=True) + 1e-12
    light = -fwd * 0.6 + up * 0.5 + right * 0.3
    light /= np.linalg.norm(light)
    shade = 0.35 + 0.65 * np.abs(n @ light)
    zbuf = np.full((height, width), np.inf)
    img = np.full((height, width, 3), 255, np.uint8)
    for i in range(len(tris)):
        x, y, z = xy[i, :, 0], xy[i, :, 1], p[i, :, 2]
        x0, x1 = max(int(x.min()), 0), min(int(x.max()) + 1, width - 1)
        y0, y1 = max(int(y.min()), 0), min(int(y.max()) + 1, height - 1)
        if x1 < x0 or y1 < y0:
            continue
        gx, gy = np.meshgrid(np.arange(x0, x1 + 1) + 0.5, np.arange(y0, y1 + 1) + 0.5)
        d = (y[1] - y[2]) * (x[0] - x[2]) + (x[2] - x[1]) * (y[0] - y[2])
        if abs(d) < 1e-9:
            continue
        w0 = ((y[1] - y[2]) * (gx - x[2]) + (x[2] - x[1]) * (gy - y[2])) / d
        w1 = ((y[2] - y[0]) * (gx - x[2]) + (x[0] - x[2]) * (gy - y[2])) / d
        w2 = 1 - w0 - w1
        inside = (w0 >= -1e-6) & (w1 >= -1e-6) & (w2 >= -1e-6)
        if not inside.any():
            continue
        zz = w0 * z[0] + w1 * z[1] + w2 * z[2]
        sub = zbuf[y0:y1 + 1, x0:x1 + 1]
        upd = inside & (zz < sub)
        sub[upd] = zz[upd]
        img[y0:y1 + 1, x0:x1 + 1][upd] = np.clip(cols[i] * shade[i] * 255, 0, 255).astype(np.uint8)
    # outlines: depth discontinuities
    dz = np.zeros_like(zbuf)
    zf = np.where(np.isinf(zbuf), 1e6, zbuf)
    dz[1:, :] = np.maximum(dz[1:, :], np.abs(zf[1:, :] - zf[:-1, :]))
    dz[:, 1:] = np.maximum(dz[:, 1:], np.abs(zf[:, 1:] - zf[:, :-1]))
    img[dz > 1.5 / 1.0 * (1 / s) * 3] = (40, 40, 40)
    return img


def main():
    args = sys.argv[1:]
    width, clip = 1400, None
    if "--width" in args:
        i = args.index("--width")
        width = int(args[i + 1])
        del args[i:i + 2]
    if "--section" in args:
        i = args.index("--section")
        ax, val = args[i + 1].split("=")
        clip = ("xyz".index(ax), float(val))
        del args[i:i + 2]
    out, az, el = args[0], float(args[1]), float(args[2])
    meshes = []
    for spec in args[3:]:
        path, _, col = spec.partition(":")
        c = [float(v) for v in col.split(",")] if col else [0.8, 0.8, 0.8]
        meshes.append((trimesh.load(path), c))
    png(out, render(meshes, az, el, width, clip=clip))


if __name__ == "__main__":
    main()
