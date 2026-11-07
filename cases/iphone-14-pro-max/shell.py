#!/usr/bin/env python3
"""In-house TPU case shell for iPhone 14 Pro Max — designed from scratch by 3D Agentic Studio.

Source of truth: Apple's public dimensional drawing "iPhone 14 Pro Max Dimensional Drawings" (2022-09-21),
https://developer.apple.com/download/files/accessories/dimensional-drawings/iphone-14-pro-max.pdf
(numbers only; the drawing itself is Apple's and is not redistributed). No third-party case geometry is used.

Lessons carried over as parameters (not geometry) from our earlier V1–V6 trials:
  * V1 printed too tight: its inner length (160.50 mm) was shorter than the phone (160.71 mm). -> planar clearance.
  * Apple note 8: case thickness on the back side 2.1 mm max (MagSafe / wireless charging). -> BACK = 2.0 mm.
  * Apple note 6: do not touch the cover glass. -> lip opening is larger than the glass.
  * V4/V5: open-to-rim button notches and an open bottom made the phone usable. -> same here.

Coordinates (mm): looking at the screen (+z up out of the screen), x right, y up; z = 0 is the outside of the case
back, which is the face that lies on the print bed. Outputs go to ./build/.

Run:  ../../.venv/bin/python shell.py
"""
from pathlib import Path
import json
import numpy as np
import manifold3d as md
import trimesh
from scipy.interpolate import PchipInterpolator
from shapely.geometry import Polygon, box
from shapely.geometry.polygon import orient

HERE = Path(__file__).resolve().parent
OUT = HERE / "build"
OUT.mkdir(exist_ok=True)

# ---- Apple numbers (drawing sheet 1) ----
W, L, H = 77.58, 160.71, 7.85                 # product width, length, thickness
CORNER = [(0, -15.55), (.21, -10.98), (1.47, -6.60), (4.25, -3.01), (8.23, -.81), (12.74, -.06), (17.32, 0.)]  # detail D
# Edge profile (detail B): z from the back face, inset from the outline. Housing 7.70 + 0.15 front glass inset 1.05.
PROFILE_Z = [0, .04, .28, .69, 1.12, 6.58, 7.01, 7.42, 7.66, 7.70, 7.70, 7.85]
PROFILE_IN = [.92, .49, .14, .01, 0, 0, .01, .14, .49, .92, 1.05, 1.05]
CAMERA_BACKVIEW = (2.19, 2.19, 44.12, 45.61)  # plateau extent from the top-left corner of the back view (detail A)
CAMERA_RADIUS = 12.0                          # plateau corner radius: not dimensioned, assumed (as in our V4 model)
LEFT_BUTTONS = [(31.14, 2.96), (44.59, 5.90), (58.79, 5.90)]   # ring/silent, volume +, volume -: centre from top, half length
RIGHT_BUTTONS = [(55.54, 9.15)]                                 # side button
BOTTOM_FEATURES = (19.91, 62.17)              # first and last bottom port/mic/speaker centre from the left edge

# ---- our design parameters ----
P = dict(clearance=0.25, back=2.0, wall=1.5, lip=0.9, lip_inset=0.90, camera_clearance=0.8,
         button_margin=1.2, button_floor=1.6, bottom_open=(17.0, 64.6), bottom_floor=1.0, edge_round=0.7)


def outline():
    xy = np.array(CORNER)
    u = np.r_[0, np.cumsum(np.linalg.norm(np.diff(xy, axis=0), axis=1))]
    t = np.linspace(0, u[-1], 61)
    c = np.column_stack([PchipInterpolator(u, xy[:, j])(t) for j in (0, 1)]) + np.array([-W / 2, L / 2])
    pts = np.vstack([c, c[::-1] * [-1, 1], c * [-1, -1], c[::-1] * [1, -1]])
    poly = orient(Polygon(pts).buffer(0), sign=1)
    assert poly.is_valid and abs(poly.bounds[2] - poly.bounds[0] - W) < 1e-6
    return np.array(poly.exterior.coords[:-1])


PTS = outline()
_e = np.roll(PTS, -1, axis=0) - PTS
_e /= np.linalg.norm(_e, axis=1)[:, None]
_n = np.column_stack([-_e[:, 1], _e[:, 0]])
_n0 = np.roll(_n, 1, axis=0)
INWARD = (_n + _n0) / (1 + np.sum(_n * _n0, axis=1))[:, None]  # mitred inward normals: offsets keep vertex count


def ring(inset):
    """Phone outline moved inward by `inset` mm (negative = outward)."""
    return PTS + inset * INWARD


def hull(slices):
    """Convex hull of (polygon, z) slices. The outline is convex, so the hull is the exact loft."""
    pts = np.vstack([np.column_stack([p, np.full(len(p), z)]) for p, z in slices])
    return md.Manifold.hull_points(pts.astype(np.float64))


def phone(z0):
    return hull([(ring(i), z0 + z) for z, i in zip(PROFILE_Z, PROFILE_IN)])


def prism(poly2d, z0, z1):
    cs = md.CrossSection([np.asarray(poly2d, dtype=np.float64)], md.FillRule.EvenOdd)
    return cs.extrude(z1 - z0).translate((0, 0, z0))


def rounded_rect(x0, y0, x1, y1, r, n=24):
    return np.array(box(x0 + r, y0 + r, x1 - r, y1 - r).buffer(r, quad_segs=n).exterior.coords[:-1])


def side_slot(x_side, y_top, half, z0, z1, r):
    """Open-to-rim notch through the left (x_side<0) or right wall, rounded at the bottom."""
    yc = L / 2 - y_top
    prof = rounded_rect(yc - half, z0, yc + half, z1 + 2 * r, r)  # in (y, z)
    m = md.CrossSection([prof], md.FillRule.EvenOdd).extrude(8)   # along +z of the section = along x
    m = m.rotate((0, 90, 0))  # section (y,z) plane -> we want profile in y-z, extrusion along x
    # after rotation about y by 90: (x,y,z)->(z,y,-x); profile coords were (y as x, z as y) so swap explicitly:
    pts = []
    for (a, b) in prof:
        pts.append((a, b))
    poly = np.array(pts)
    verts = []
    for xx in (x_side - 4, x_side + 4):
        for (a, b) in poly:
            verts.append((xx, a, b))
    return md.Manifold.hull_points(np.array(verts))


def build():
    c, B, T = P["clearance"], P["back"], P["wall"]
    lower = [(ring(i - c), B + z) for z, i in zip(PROFILE_Z, PROFILE_IN) if z <= 3.85]
    upper = [(ring(i - c), B + z + c) for z, i in zip(PROFILE_Z, PROFILE_IN) if 3.85 < z <= 7.70]
    cavity = hull(lower + upper)
    top = B + 7.70 + c + P["lip"]
    r = P["edge_round"]
    outer = hull([(ring(-(c + T) + r), 0), (ring(-(c + T)), r), (ring(-(c + T)), top - r), (ring(-(c + T) + r), top)])
    opening = prism(ring(P["lip_inset"]), B + 5, top + 1)
    case = outer - cavity - opening

    # camera plateau opening (back view -> front-view x is mirrored)
    x0b, y0b, x1b, y1b = CAMERA_BACKVIEW
    k = P["camera_clearance"]
    cam = rounded_rect(W / 2 - x1b - k, L / 2 - y1b - k, W / 2 - x0b + k, L / 2 - y0b + k, CAMERA_RADIUS + k)
    case = case - prism(cam, -1, B + 1)

    # buttons: left wall = ring/silent + volumes (merged when the gap is under 3 mm), right wall = side button
    m, zf = P["button_margin"], B + P["button_floor"]
    spans = sorted((y - h - m, y + h + m) for y, h in LEFT_BUTTONS)
    merged = [list(spans[0])]
    for a, b in spans[1:]:
        if a - merged[-1][1] < 3.0:
            merged[-1][1] = b
        else:
            merged.append([a, b])
    slots = [(-W / 2, a, b) for a, b in merged] + [(W / 2, y - h - m, y + h + m) for y, h in RIGHT_BUTTONS]
    for xs, a, b in slots:
        yc_top, half = (a + b) / 2, (b - a) / 2
        case = case - side_slot(xs, yc_top, half, zf, top, 1.2)

    # open bottom for the connector, speaker and microphones
    xa, xb = P["bottom_open"]
    bx0, bx1 = -W / 2 + xa, -W / 2 + xb
    bottom = rounded_rect(bx0, B + P["bottom_floor"], bx1, top + 6, 2.0)  # in (x, z)
    verts = [(a, yy, b) for yy in (-L / 2 - 6, -L / 2 + 4) for a, b in bottom]
    case = case - md.Manifold.hull_points(np.array(verts))
    return case, cavity, top, cam


def to_trimesh(m):
    g = m.to_mesh()
    return trimesh.Trimesh(np.asarray(g.vert_properties)[:, :3], np.asarray(g.tri_verts), process=True)


def main():
    case, cavity, top, cam = build()
    body = phone(P["back"])
    overlap = (case ^ body).volume()
    t = to_trimesh(case)
    lo, hi = t.bounds
    # fit-test frame: same shell, back centre removed (leaves an 8 mm border and the camera surround)
    window = rounded_rect(-W / 2 + 8, -L / 2 + 8, W / 2 - 8, L / 2 - 52, 6)
    frame = case - prism(window, -1, P["back"] + 0.5)
    tf = to_trimesh(frame)
    t.export(OUT / "IH1_shell_plain.stl")
    tf.export(OUT / "IH1_fit_test_frame.stl")
    to_trimesh(body).export(OUT / "iphone14pm_nominal_body.stl")
    rep = {"name": "IH1 in-house shell", "source": "Apple iPhone 14 Pro Max dimensional drawing 2022-09-21 (numbers only)",
           "parameters": P, "phone_mm": [W, L, H],
           "inner_length_mm": round(L + 2 * P["clearance"], 3), "inner_width_mm": round(W + 2 * P["clearance"], 3),
           "back_thickness_mm": P["back"], "apple_back_limit_mm": 2.1,
           "envelope_mm": [round(float(x), 3) for x in hi - lo],
           "phone_body_overlap_mm3": round(float(overlap), 6),
           "shell": {"watertight": bool(t.is_watertight), "volume_mm3": round(float(t.volume), 1), "components": len(t.split(only_watertight=False)), "triangles": len(t.faces)},
           "fit_frame": {"watertight": bool(tf.is_watertight), "volume_mm3": round(float(tf.volume), 1), "components": len(tf.split(only_watertight=False))},
           "assumptions": ["Camera plateau corner radius 12 mm (not dimensioned)", "No screen protector", "No TPU shrinkage modelled",
                           "Rigid check only: the lip must flex to insert the phone"]}
    (OUT / "IH1_report.json").write_text(json.dumps(rep, indent=1))
    print(json.dumps(rep, indent=1))
    assert overlap < 1e-3, "phone body intersects the shell"
    assert t.is_watertight and tf.is_watertight


if __name__ == "__main__":
    main()
