#!/usr/bin/env python3
"""Extract the coloured parts of a Bambu Studio 3MF as binary STLs (standard library only).

Each part's mesh is read from 3D/*.model, its component transform applied, and grouped by the extruder (filament
slot) that model_settings.config assigns it. Output: one STL per extruder, plus the slot colours from
project_settings.config. Used for the bookmark viewer, so it shows exactly the published files.

  python3 scripts/extract_3mf_parts.py FILE.3mf OUT_PREFIX   -> OUT_PREFIX-e1.stl, OUT_PREFIX-e2.stl, prints JSON
"""
import io, json, re, struct, sys, zipfile
import xml.etree.ElementTree as ET

NS = {"m": "http://schemas.microsoft.com/3dmanufacturing/core/2015/02"}
PATH_ATTR = "{http://schemas.microsoft.com/3dmanufacturing/production/2015/06}path"


def mat(t):
    if not t:
        return None
    v = [float(x) for x in t.split()]  # 3MF: m00 m01 m02 m10 m11 m12 m20 m21 m22 m30 m31 m32 (row vectors)
    return v


def apply(m, p):
    if m is None:
        return p
    x, y, z = p
    return (x * m[0] + y * m[3] + z * m[6] + m[9], x * m[1] + y * m[4] + z * m[7] + m[10], x * m[2] + y * m[5] + z * m[8] + m[11])


def compose(a, b):
    """Transform b then a (both 3MF row-vector affine)."""
    if a is None:
        return b
    if b is None:
        return a
    A = [[a[0], a[1], a[2], 0], [a[3], a[4], a[5], 0], [a[6], a[7], a[8], 0], [a[9], a[10], a[11], 1]]
    B = [[b[0], b[1], b[2], 0], [b[3], b[4], b[5], 0], [b[6], b[7], b[8], 0], [b[9], b[10], b[11], 1]]
    C = [[sum(B[i][k] * A[k][j] for k in range(4)) for j in range(4)] for i in range(4)]
    return [C[0][0], C[0][1], C[0][2], C[1][0], C[1][1], C[1][2], C[2][0], C[2][1], C[2][2], C[3][0], C[3][1], C[3][2]]


def extract(path):
    z = zipfile.ZipFile(path)
    models = {n: ET.fromstring(z.read(n)) for n in z.namelist() if n.startswith("3D/") and n.endswith(".model")}
    objects = {}  # (file, id) -> element
    for fname, root in models.items():
        for o in root.iter("{%s}object" % NS["m"]):
            objects[("/" + fname, o.get("id"))] = o

    # extruder per part (Bambu: <object id><part id=componentObjectId><metadata key="extruder" value=N>)
    extruder, obj_default = {}, {}
    if "Metadata/model_settings.config" in z.namelist():
        cfg = ET.fromstring(z.read("Metadata/model_settings.config"))
        for o in cfg.iter("object"):
            for md in o.findall("metadata"):
                if md.get("key") == "extruder":
                    obj_default[o.get("id")] = int(md.get("value"))
            for p in o.iter("part"):
                for md in p.findall("metadata"):
                    if md.get("key") == "extruder":
                        extruder[p.get("id")] = int(md.get("value"))
    colours = []
    if "Metadata/project_settings.config" in z.namelist():
        try:
            colours = json.loads(z.read("Metadata/project_settings.config")).get("filament_colour", [])
        except json.JSONDecodeError:
            colours = []

    out = {}  # extruder -> list of triangles

    def mesh_tris(o, m):
        mesh = o.find("m:mesh", NS)
        vs = [(float(v.get("x")), float(v.get("y")), float(v.get("z"))) for v in mesh.find("m:vertices", NS)]
        vs = [apply(m, v) for v in vs]
        return [(vs[int(t.get("v1"))], vs[int(t.get("v2"))], vs[int(t.get("v3"))]) for t in mesh.find("m:triangles", NS)]

    build = models["3D/3dmodel.model"].find("m:build", NS)
    for item in build.findall("m:item", NS):
        top = objects[("/3D/3dmodel.model", item.get("objectid"))]
        default = obj_default.get(item.get("objectid"), 1)
        it = mat(item.get("transform"))
        if top.find("m:mesh", NS) is not None:
            out.setdefault(default, []).extend(mesh_tris(top, it))
            continue
        for c in top.find("m:components", NS).findall("m:component", NS):
            f = c.get(PATH_ATTR) or "/3D/3dmodel.model"
            o = objects[(f, c.get("objectid"))]
            e = extruder.get(c.get("objectid"), default)
            out.setdefault(e, []).extend(mesh_tris(o, compose(it, mat(c.get("transform")))))

    # 2. height-based colour changes (Bambu "tool_change" at a layer): faces above the change take the new extruder
    changes = []
    if "Metadata/custom_gcode_per_layer.xml" in z.namelist():
        for l in ET.fromstring(z.read("Metadata/custom_gcode_per_layer.xml")).iter("layer"):
            if l.get("gcode") == "tool_change" or l.get("type") == "2":
                changes.append((float(l.get("top_z")), int(l.get("extruder"))))
    layer_h = 0.0
    try:
        layer_h = float(json.loads(z.read("Metadata/project_settings.config")).get("layer_height", 0))
    except (KeyError, json.JSONDecodeError, ValueError):
        pass
    for top_z, new_e in sorted(changes):
        cut = top_z - layer_h  # the change applies from the layer whose top is top_z, i.e. above top_z - layer height
        moved = {}
        for e, tris in list(out.items()):
            below, above = clip(tris, cut)
            out[e] = below
            moved.setdefault(new_e, []).extend(above)
        for e, tris in moved.items():
            out.setdefault(e, []).extend(tris)
        out = {e: t for e, t in out.items() if t}
    return out, colours, changes


def clip(tris, zc):
    """Split triangles by the plane z = zc into (below, above), triangulating the cut polygons."""
    below, above = [], []
    for t in tris:
        zs = [p[2] - zc for p in t]
        if all(d <= 1e-9 for d in zs):
            below.append(t); continue
        if all(d >= -1e-9 for d in zs):
            above.append(t); continue
        lo, hi = [], []
        for i in range(3):
            a, b = t[i], t[(i + 1) % 3]
            da, db = zs[i], zs[(i + 1) % 3]
            (lo if da <= 0 else hi).append(a)
            if (da < 0 < db) or (db < 0 < da):
                k = da / (da - db)
                q = (a[0] + k * (b[0] - a[0]), a[1] + k * (b[1] - a[1]), zc)
                lo.append(q); hi.append(q)
        for poly, dst in ((lo, below), (hi, above)):
            for j in range(1, len(poly) - 1):
                dst.append((poly[0], poly[j], poly[j + 1]))
    return below, above


def write_stl(tris, path):
    with open(path, "wb") as f:
        f.write(b"3d-agentic-studio extract".ljust(80, b" "))
        f.write(struct.pack("<I", len(tris)))
        for a, b, c in tris:
            f.write(struct.pack("<3f", 0, 0, 0))
            for p in (a, b, c):
                f.write(struct.pack("<3f", *p))
            f.write(b"\0\0")


def main():
    src, prefix = sys.argv[1], sys.argv[2]
    parts, colours, changes = extract(src)
    allp = [p for tris in parts.values() for t in tris for p in t]
    cx = (min(p[0] for p in allp) + max(p[0] for p in allp)) / 2
    cy = (min(p[1] for p in allp) + max(p[1] for p in allp)) / 2
    parts = {e: [tuple((p[0] - cx, p[1] - cy, p[2]) for p in t) for t in tris] for e, tris in parts.items()}
    report = {"source": src, "colours": colours, "colour_changes": changes, "parts": []}
    for e, tris in sorted(parts.items()):
        xs = [p[0] for t in tris for p in t]; ys = [p[1] for t in tris for p in t]; zs = [p[2] for t in tris for p in t]
        write_stl(tris, f"{prefix}-e{e}.stl")
        report["parts"].append({"extruder": e, "colour": colours[e - 1] if e - 1 < len(colours) else None,
                                "triangles": len(tris), "file": f"{prefix}-e{e}.stl",
                                "bbox_mm": [round(max(xs) - min(xs), 3), round(max(ys) - min(ys), 3), round(max(zs) - min(zs), 3)],
                                "z_range": [round(min(zs), 3), round(max(zs), 3)]})
    print(json.dumps(report))


if __name__ == "__main__":
    main()
