#!/usr/bin/env python3
"""Two-part IH1 case: a frame (shell with a back window and ledge, prints back-down) and a relief plate (the sculpted
back, prints relief-up). Both print flat with no supports. Assembled back thickness = shell back (2.0 mm).

  ../../.venv/bin/python twopart.py NAME     (needs build/NAME_carve_mm.npy from relief.py)
"""
from pathlib import Path
import json, sys
import numpy as np
from scipy import ndimage as ndi
from shapely.geometry import Polygon, Point
from shapely import contains_xy
import shell as S
from mesh import heightfield_block, backview_to_model, to_tm
from relief import GRID, OUTER

HERE = Path(__file__).resolve().parent
OUT = HERE / "build"
WINDOW_INSET = 4.0    # window edge, mm inside the phone outline
LEDGE_Z = 1.2         # window depth; the plate's base rests on the ledge above it (0.8 mm base + 1.2 mm relief = 2.0)
POCKET_INSET = 0.87   # plate base outline, mm inside the phone outline (cavity floor edge is at 0.67)
FIT = 0.15            # plate-to-frame clearance per side
FEATHER = 1.5         # relief blends flush at the window edge


def poly(pts):
    return Polygon(pts).buffer(0)


def biggest(g):
    return max(g.geoms, key=lambda p: p.area) if g.geom_type == "MultiPolygon" else g


def main():
    name = sys.argv[1]
    B = S.P["back"]
    case, _, _, cam = S.build()
    cam_poly = poly(cam)
    window = biggest(poly(S.ring(WINDOW_INSET)).difference(cam_poly.buffer(3.0)))
    pocket = biggest(poly(S.ring(POCKET_INSET)).difference(cam_poly.buffer(1.8)))
    # carve grid in model coordinates, feathered to 0 at the window edge
    gm = backview_to_model(np.load(OUT / f"{name}_carve_mm.npy"))
    ny, nx = gm.shape
    x0, y0 = -OUTER[0] / 2 + GRID / 2, -OUTER[1] / 2 + GRID / 2
    X, Y = np.meshgrid(x0 + np.arange(nx) * GRID, y0 + np.arange(ny) * GRID)
    inside = contains_xy(window.buffer(-FIT), X, Y)
    k = np.clip(ndi.distance_transform_edt(inside) * GRID / FEATHER, 0, 1)
    carve = gm * k
    zc = np.where(carve > 0.02, carve, -0.05).astype(np.float32)
    cut = heightfield_block(zc, x0, y0, GRID, -1.0)
    # frame: shell minus window (through the back up to the ledge) minus pocket (ledge up to the cavity)
    win = S.prism(np.array(window.exterior.coords[:-1]), -1, LEDGE_Z)
    pk = S.prism(np.array(pocket.exterior.coords[:-1]), LEDGE_Z, B + 0.3)
    frame = case - win - pk
    # plate in assembled (model) coordinates, then turned over for printing relief-up
    w2 = S.prism(np.array(window.buffer(-FIT).exterior.coords[:-1]), 0, B)
    p2 = S.prism(np.array(pocket.buffer(-FIT).exterior.coords[:-1]), LEDGE_Z, B)
    plate_model = (w2 + p2) - cut          # one solid minus the carve: no thin overlapping slabs
    plate_print = plate_model.rotate((180, 0, 0)).translate((0, 0, B))
    body = S.phone(B)
    rep = {"name": name, "window_inset_mm": WINDOW_INSET, "ledge_z_mm": LEDGE_Z, "clearance_mm": FIT,
           "frame_plate_overlap_mm3": round(float((frame ^ plate_model).volume()), 4),
           "phone_overlap_frame_mm3": round(float((frame ^ body).volume()), 6),
           "phone_overlap_plate_mm3": round(float((plate_model ^ body).volume()), 6),
           "assembled_back_mm": B, "apple_back_limit_mm": 2.1, "ledge_width_mm": round(WINDOW_INSET - POCKET_INSET - FIT, 2)}
    for nm, m in (("frame", frame), ("plate", plate_print), ("plate_assembled", plate_model), ("assembled", frame + plate_model)):
        t = to_tm(m)
        t.export(OUT / f"IH1_{name}_{nm}.stl")
        rep[nm] = {"watertight": bool(t.is_watertight), "components": len(t.split(only_watertight=False)),
                   "bounds_mm": [[round(v, 2) for v in r] for r in t.bounds.tolist()], "volume_mm3": round(float(t.volume), 1)}
    (OUT / f"IH1_{name}_twopart.json").write_text(json.dumps(rep, indent=1))
    print(json.dumps(rep, indent=1))
    assert rep["frame_plate_overlap_mm3"] < 1e-3 and rep["phone_overlap_frame_mm3"] < 1e-3 and rep["phone_overlap_plate_mm3"] < 1e-3


if __name__ == "__main__":
    main()
