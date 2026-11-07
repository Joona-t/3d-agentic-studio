#!/usr/bin/env python3
"""C.C. 7 (signed 195 mm) in four filaments, cut as real parts rather than painted triangles.

  slot 1  PLA Matte Apple Green        plaque body (the base)
  slot 2  PLA Matte Scarlet Red        frame, arch, face, outfit and every other line
  slot 3  PETG Translucent Olive       hair
  slot 4  PETG Translucent Orange      moons, stars and the small circles

96% of the line art is one connected piece, so piece clicking cannot separate hair from frame. Instead the line art's
enclosed gaps are classed by seed points (data/custom/cc7-apple-olive.json): a line is hair when no frame/skin gap lies
within HAIR_CLEAR mm of it; moon, star and circle outlines are the line art within RING mm of those gaps.
Regions are exact 2D polygons (shapely), extruded to the floor's own height (manifold3d), so colour edges are clean.

  .venv/bin/python scripts/custom_cc7_apple_olive.py      (writes custom/cc7-apple-olive/)
"""
from pathlib import Path
import json, subprocess, sys, tempfile
import numpy as np, trimesh, manifold3d
from shapely.geometry import Point, Polygon, box
from shapely.ops import unary_union
from shapely import STRtree
from PIL import Image, ImageDraw

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))
from bambu_templates import cli_project_settings, PLAQUE_OVERRIDES, plaque_src   # noqa: E402

CFG = json.loads((ROOT / "data/custom/cc7-apple-olive.json").read_text())
BODY = ROOT / "assets/wall-prints-195mm/CC_7_plaque_body.stl"
FLOOR = ROOT / "assets/wall-prints-195mm/CC_7_red_floor.stl"
OUT = ROOT / "custom/cc7-apple-olive"   # in the repo: assets/ links to the untouched prototype folder
HAIR_CLEAR, RING, MOON_RING, SPECK = 2.0, 1.4, 2.2, 1.5   # mm, mm, mm (crescent tips are wide wedges), mm²
FILAMENTS = [("Bambu PLA Matte @BBL A1", "#C2E189", "PLA Matte Apple Green"),
             ("Bambu PLA Matte @BBL A1", "#DE4343", "PLA Matte Scarlet Red"),
             ("Bambu PETG Translucent @BBL A1", "#748C45", "PETG Translucent Olive"),
             ("Bambu PETG Translucent @BBL A1", "#FF911A", "PETG Translucent Orange")]


def parts_of(g):
    return [p for p in getattr(g, "geoms", [g]) if p.geom_type == "Polygon" and not p.is_empty]


def regions():
    m = trimesh.load(FLOOR)
    top = m.faces[m.face_normals[:, 2] > 0.9]
    xy = m.vertices[:, :2]
    F = unary_union([Polygon(xy[f]) for f in top]).buffer(0)
    polys = parts_of(F)
    holes = [Polygon(r) for p in polys for r in p.interiors]
    tree = STRtree(holes)

    def hole_at(pt):   # innermost gap containing the seed (the crescents beside the full moon are their own pieces)
        pt = Point(pt)
        c = [j for j in tree.query(pt) if holes[j].contains(pt)]
        if not c:
            raise SystemExit(f"seed {pt} is not inside any gap: the mesh changed, re-pick the seeds")
        return min(c, key=lambda j: holes[j].area)

    moons = [hole_at(p) for p in CFG["moons"]]
    deco = [holes[j] for j in moons + [hole_at(p) for p in CFG["stars"] + CFG["circles"]]]
    clipped = [(hole_at(c["point"]), Point(c["point"]).buffer(c["radius"])) for c in CFG["circles_clipped"]]
    deco += [holes[j].intersection(disc) for j, disc in clipped]   # edge circles whose gap leaks along a thin slit
    non_hair = set(moons) | {hole_at(p) for p in CFG["stars"] + CFG["circles"] + CFG["frame_and_background"] + CFG["skin_and_outfit"]}
    non_hair |= {j for j, _ in clipped}
    non_hair |= {j for j, h in enumerate(holes) if h.centroid.y < -88}            # the signature below the frame
    outside = box(-120, -120, 120, 120).difference(unary_union([Polygon(p.exterior) for p in polys]))
    hair_gaps = unary_union([h for j, h in enumerate(holes) if j not in non_hair])
    blockers = unary_union([holes[j] for j in non_hair] + [outside])

    deco_u = unary_union(deco)
    orange = F.intersection(unary_union([deco_u.buffer(RING), unary_union([holes[j] for j in moons]).buffer(MOON_RING)]))
    orange = unary_union([orange] + [p for p in polys if p.area < 500 and any(
        Polygon(r).intersection(deco_u).area > 0.5 * Polygon(r).area for r in p.interiors)])
    olive = F.intersection(hair_gaps.buffer(HAIR_CLEAR)).difference(blockers.buffer(HAIR_CLEAR)).difference(orange)
    orange = unary_union([p for p in parts_of(orange) if p.area >= 0.4])
    olive = unary_union([p for p in parts_of(olive) if p.area >= 0.4])
    red = F.difference(orange).difference(olive)
    for x in [p for p in parts_of(red) if p.area < SPECK]:   # red specks too small to print join the colour they touch most
        eo, eh = x.buffer(0.05).intersection(orange).area, x.buffer(0.05).intersection(olive).area
        if eo or eh:
            orange, olive = (orange.union(x), olive) if eo >= eh else (orange, olive.union(x))
    red = F.difference(orange).difference(olive)
    z0, z1 = float(m.vertices[:, 2].min()), float(m.vertices[:, 2].max())
    return F, dict(red=red, olive=olive, orange=orange), (z0, z1)


def extrude(g, z0, z1):
    rings = []
    for p in parts_of(g):
        rings.append(np.asarray(p.exterior.coords)[:-1])
        rings += [np.asarray(r.coords)[:-1] for r in p.interiors]
    cs = manifold3d.CrossSection(rings, manifold3d.FillRule.EvenOdd)
    mesh = cs.extrude(z1 - z0).translate((0, 0, z0)).to_mesh()
    return trimesh.Trimesh(np.asarray(mesh.vert_properties)[:, :3], np.asarray(mesh.tri_verts), process=False)


def preview(regs, path, S=5):
    im = Image.new("RGB", (200 * S, 200 * S), FILAMENTS[0][1]); d = ImageDraw.Draw(im)
    P = lambda c: [((x + 100) * S, (100 - y) * S) for x, y in c]
    for name, slot in (("red", 1), ("olive", 2), ("orange", 3)):
        for p in parts_of(regs[name]):
            d.polygon(P(p.exterior.coords), fill=FILAMENTS[slot][1])
            for r in p.interiors:
                d.polygon(P(r.coords), fill=FILAMENTS[0][1])
    im.save(path)


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    F, regs, (z0, z1) = regions()
    total = sum(g.area for g in regs.values())
    assert abs(total - F.area) < 0.01 * F.area, "regions must tile the line art"
    files = {"Base (Apple Green)": BODY}
    for name, label in (("red", "Lines (Scarlet Red)"), ("olive", "Hair (Translucent Olive)"), ("orange", "Moons, stars, circles (Translucent Orange)")):
        t = extrude(regs[name], z0, z1)
        assert t.is_watertight, f"{name} part is not watertight"
        f = OUT / f"CC_7_{name}.stl"; t.export(f); files[label] = f
    preview(regs, OUT / "CC_7_apple_olive_preview.png")
    with tempfile.TemporaryDirectory() as tmp:
        ps = cli_project_settings(tmp, "0.20mm Standard @BBL A1", PLAQUE_OVERRIDES, [(n, c) for n, c, _ in FILAMENTS], plaque_src)
    ps["curr_bed_type"] = "Textured PEI Plate"   # the PLA plaques use the Cool Plate, which Bambu refuses for PETG
    tpl = OUT / "template.json"
    tpl.write_text(json.dumps({"family": "plaque", "note": "PLA Matte slots 1-2, PETG Translucent slots 3-4", "project_settings": ps}))
    rel = lambda f: str(Path(f).relative_to(ROOT))   # repo-relative: no local paths in committed files
    manifest = {"title": "C.C. 7 Apple Green, olive and orange", "template": rel(tpl), "colours": [c for _, c, _ in FILAMENTS],
                "filaments": [n for _, _, n in FILAMENTS], "out": rel(OUT / "CC_7_195mm_apple_olive_orange.3mf"),
                "parts": [{"name": n, "filament": i + 1, "stl": rel(f)} for i, (n, f) in enumerate(files.items())]}
    (OUT / "manifest.json").write_text(json.dumps(manifest, indent=1))
    subprocess.run(["node", str(ROOT / "scripts/build_custom_3mf.mjs"), str(OUT / "manifest.json")], check=True)
    print(json.dumps({k: round(g.area, 1) for k, g in regs.items()} | {"line_art_mm2": round(F.area, 1), "out": manifest["out"]}))


if __name__ == "__main__":
    main()
