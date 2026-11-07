#!/usr/bin/env python3
"""Height map -> printable solids for the IH1 case.

  carved case (option B):  IH1 shell with the relief carved into the outside of the back (prints back-down).
  coupon A:                40 x 40 mm tile, flat underside on the bed, relief on top (relief-up, no overhangs).
  coupon B:                40 x 40 mm tile, 2.0 mm thick, relief carved into the bed-facing side (as option B).

Run:  ../../.venv/bin/python mesh.py NAME [CX CY]   (coupon centre in mm, back view from the outer top-left corner)
"""
from pathlib import Path
import json, sys
import numpy as np
import manifold3d as md
import trimesh
import shell as S
from relief import GRID, DEPTH, OUTER

HERE = Path(__file__).resolve().parent
OUT = HERE / "build"


def heightfield_block(z_top, x0, y0, step, z_bottom):
    """Watertight block over a regular grid: bottom plane z_bottom, top surface z_top[iy, ix]; x right, y up."""
    ny, nx = z_top.shape
    xs = x0 + np.arange(nx) * step
    ys = y0 + np.arange(ny) * step
    X, Y = np.meshgrid(xs, ys)
    top = np.column_stack([X.ravel(), Y.ravel(), z_top.ravel()])
    bot = np.column_stack([X.ravel(), Y.ravel(), np.full(nx * ny, z_bottom)])
    V = np.vstack([top, bot])
    idx = np.arange(nx * ny).reshape(ny, nx)
    a, b, c, d = idx[:-1, :-1].ravel(), idx[:-1, 1:].ravel(), idx[1:, :-1].ravel(), idx[1:, 1:].ravel()
    off = nx * ny
    F = [np.column_stack([a, b, d]), np.column_stack([a, d, c]),                       # top (normal +z)
         np.column_stack([a + off, d + off, b + off]), np.column_stack([a + off, c + off, d + off])]  # bottom (-z)
    def wall(edge, flip):
        e0, e1 = edge[:-1], edge[1:]
        q = np.column_stack([e0, e1, e1 + off]), np.column_stack([e0, e1 + off, e0 + off])
        return [x[:, [0, 2, 1]] if flip else x for x in q]
    F += wall(idx[0, :], True) + wall(idx[-1, :], False) + wall(idx[:, 0], False) + wall(idx[:, -1], True)
    m = md.Manifold(md.Mesh(V.astype(np.float32), np.vstack(F).astype(np.uint32)))
    if m.status() != md.Error.NoError or m.volume() <= 0:
        # orientation fallback: flip everything
        m = md.Manifold(md.Mesh(V.astype(np.float32), np.vstack(F)[:, [0, 2, 1]].astype(np.uint32)))
    assert m.status() == md.Error.NoError and m.volume() > 0, "height-field block is not a valid solid"
    return m


def backview_to_model(carve):
    """Height map rows/cols are back view (row 0 = top, col 0 = left as seen from behind).
    Model coordinates look at the screen, so x is mirrored; y up."""
    return carve[::-1, ::-1]


def to_tm(m):
    g = m.to_mesh()
    return trimesh.Trimesh(np.asarray(g.vert_properties)[:, :3], np.asarray(g.tri_verts), process=True)


def main():
    name = sys.argv[1]
    carve = np.load(OUT / f"{name}_carve_mm.npy")
    case, _, _, cam = S.build()
    gm = backview_to_model(carve)
    ny, nx = gm.shape
    x0, y0 = -OUTER[0] / 2 + GRID / 2, -OUTER[1] / 2 + GRID / 2
    z = np.where(gm > 0.02, gm, -0.05)       # untouched areas stay below the back face: nothing removed there
    cut = heightfield_block(z.astype(np.float32), x0, y0, GRID, -1.0)
    carved = case - cut
    t = to_tm(carved)
    t.export(OUT / f"{name}_IH1_carved.stl")
    # coupons around the requested point (default: the spiral centre ~ the middle of the back)
    cx = float(sys.argv[2]) if len(sys.argv) > 2 else OUTER[0] * 0.55
    cy = float(sys.argv[3]) if len(sys.argv) > 3 else OUTER[1] * 0.52
    ix0 = int(round((cx - 20) / GRID)); iy0 = int(round((cy - 20) / GRID)); n = int(round(40 / GRID))
    tile = carve[iy0:iy0 + n, ix0:ix0 + n][::-1, :]          # back view, rows flipped so +y is up, x as seen from behind
    base = S.P["back"] - DEPTH                               # 0.9 mm floor
    A = heightfield_block((base + (DEPTH - tile)).astype(np.float32), -20, -20, GRID, 0.0)
    Bz = np.where(tile > 0.02, tile, -0.05).astype(np.float32)
    Bblock = md.Manifold.cube((40 - 1e-3, 40 - 1e-3, S.P["back"]), False).translate((-20 + 5e-4, -20 + 5e-4, 0))
    Bt = Bblock - heightfield_block(Bz, -20, -20, GRID, -1.0)
    ta, tb = to_tm(A), to_tm(Bt)
    ta.export(OUT / f"{name}_coupon_A_relief_up.stl"); tb.export(OUT / f"{name}_coupon_B_face_down.stl")
    rep = {"name": name, "carved_case": {"watertight": bool(t.is_watertight), "volume_mm3": round(float(t.volume), 1), "triangles": len(t.faces),
                                         "min_back_mm": round(S.P["back"] - float(np.nanmax(carve)), 3), "max_carve_mm": round(float(np.nanmax(carve)), 3)},
           "coupon_centre_backview_mm": [cx, cy],
           "coupon_A": {"watertight": bool(ta.is_watertight), "bounds_mm": [[round(v, 3) for v in r] for r in ta.bounds.tolist()]},
           "coupon_B": {"watertight": bool(tb.is_watertight), "bounds_mm": [[round(v, 3) for v in r] for r in tb.bounds.tolist()]}}
    (OUT / f"{name}_mesh.json").write_text(json.dumps(rep, indent=1))
    print(json.dumps(rep, indent=1))


if __name__ == "__main__":
    main()
