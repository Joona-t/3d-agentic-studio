#!/usr/bin/env python3
"""Make 4-filament Bambu Studio project settings for the paint tool's 3MF download.

For each print family the installed Bambu Studio system profiles are resolved (inherits flattened), the family's
own settings are applied (layer height, prime tower position from its existing files), and the Bambu Studio CLI
writes a real 4-filament project from a tiny test cube. Its Metadata/project_settings.config becomes
data/bambu-templates/<family>.json, so the browser never guesses which settings are per filament. A family's
alt_filaments (PETG Translucent) are run the same way; their per-filament column is stored so the browser can put
that line in any slot.

  python3 scripts/bambu_templates.py
"""
from pathlib import Path
import json, struct, subprocess, tempfile, zipfile

ROOT = Path(__file__).resolve().parent.parent
BBL = Path("/Applications/BambuStudio.app/Contents/Resources/profiles/BBL")
BAMBU = "/Applications/BambuStudio.app/Contents/MacOS/BambuStudio"
OUT = ROOT / "data" / "bambu-templates"
OUT.mkdir(parents=True, exist_ok=True)


def resolve(kind, name):
    p = BBL / kind / (name + ".json")
    if not p.exists():
        p = next((BBL / kind).rglob(name + ".json"))
    d = json.loads(p.read_text())
    r = resolve(kind, d["inherits"]) if d.get("inherits") else {}
    r.update(d)
    r.pop("inherits", None)
    return r


def project_settings(path):
    with zipfile.ZipFile(path) as z:
        return json.loads(z.read("Metadata/project_settings.config"))


def cube_stl(path, s=10.0):
    v = [(0, 0, 0), (s, 0, 0), (s, s, 0), (0, s, 0), (0, 0, s), (s, 0, s), (s, s, s), (0, s, s)]
    f = [(0, 2, 1), (0, 3, 2), (4, 5, 6), (4, 6, 7), (0, 1, 5), (0, 5, 4), (1, 2, 6), (1, 6, 5), (2, 3, 7), (2, 7, 6), (3, 0, 4), (3, 4, 7)]
    with open(path, "wb") as fh:
        fh.write(b"cube".ljust(80, b" ") + struct.pack("<I", len(f)))
        for a, b, c in f:
            fh.write(struct.pack("<3f", 0, 0, 0))
            for i in (a, b, c):
                fh.write(struct.pack("<3f", *v[i]))
            fh.write(b"\0\0")


def four_part_3mf(stl, out, template_settings):
    import xml.etree.ElementTree as E
    tris = []
    with open(stl, "rb") as fh:
        fh.read(80); n = struct.unpack("<I", fh.read(4))[0]
        for _ in range(n):
            d = struct.unpack("<12fH", fh.read(50)); tris.append((d[3:6], d[6:9], d[9:12]))
    ns = "http://schemas.microsoft.com/3dmanufacturing/core/2015/02"; E.register_namespace("", ns); T = lambda t: "{%s}%s" % (ns, t)
    root = E.Element(T("model"), {"unit": "millimeter"}); res = E.SubElement(root, T("resources"))
    for k in range(4):
        o = E.SubElement(res, T("object"), {"id": str(k + 1), "type": "model"}); m = E.SubElement(o, T("mesh"))
        vs = E.SubElement(m, T("vertices")); ts = E.SubElement(m, T("triangles")); idx = {}
        for tri in tris:
            ids = []
            for v in tri:
                v = (v[0], v[1] + k * 60.0, v[2])
                if v not in idx:
                    idx[v] = len(idx); E.SubElement(vs, T("vertex"), {"x": f"{v[0]:.5f}", "y": f"{v[1]:.5f}", "z": f"{v[2]:.5f}"})
                ids.append(idx[v])
            E.SubElement(ts, T("triangle"), {"v1": str(ids[0]), "v2": str(ids[1]), "v3": str(ids[2])})
    comp = E.SubElement(res, T("object"), {"id": "5", "type": "model"}); cs = E.SubElement(comp, T("components"))
    for k in range(4):
        E.SubElement(cs, T("component"), {"objectid": str(k + 1)})
    E.SubElement(E.SubElement(root, T("build")), T("item"), {"objectid": "5", "transform": "1 0 0 0 1 0 0 0 1 128 40 0"})
    cfg = E.Element("config"); ob = E.SubElement(cfg, "object", {"id": "5"})
    E.SubElement(ob, "metadata", {"key": "name", "value": "four filament template"}); E.SubElement(ob, "metadata", {"key": "extruder", "value": "1"})
    for k in range(4):
        p = E.SubElement(ob, "part", {"id": str(k + 1), "subtype": "normal_part"})
        for key, val in (("name", f"slot {k+1}"), ("extruder", str(k + 1)), ("matrix", "1 0 0 0 0 1 0 0 0 0 1 0 0 0 0 1")):
            E.SubElement(p, "metadata", {"key": key, "value": val})
    ct = b'<?xml version="1.0" encoding="UTF-8"?><Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types"><Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/><Default Extension="model" ContentType="application/vnd.ms-package.3dmanufacturing-3dmodel+xml"/></Types>'
    rels = b'<?xml version="1.0" encoding="UTF-8"?><Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships"><Relationship Target="/3D/3dmodel.model" Id="rel0" Type="http://schemas.microsoft.com/3dmanufacturing/2013/01/3dmodel"/></Relationships>'
    with zipfile.ZipFile(out, "w", zipfile.ZIP_DEFLATED) as z:
        z.writestr("[Content_Types].xml", ct); z.writestr("_rels/.rels", rels)
        z.writestr("3D/3dmodel.model", E.tostring(root, encoding="utf-8", xml_declaration=True))
        z.writestr("Metadata/model_settings.config", E.tostring(cfg, encoding="utf-8", xml_declaration=True))
        z.writestr("Metadata/project_settings.config", json.dumps(template_settings))


def cli_project_settings(tmp, process, overrides, filaments, base_settings):
    """Ask the Bambu Studio CLI for a real 4-filament project. filaments: [(system profile name, '#RRGGBB')] x 4."""
    import shutil
    tmp = Path(tmp)
    shutil.copy(ROOT / "assets/print-prototypes/Shelf_stand_4mm_slot.stl", tmp / "cube.stl")  # a small STL Bambu is known to load
    (tmp / "machine.json").write_text(json.dumps({**resolve("machine", "Bambu Lab A1 0.4 nozzle"), "instantiation": "true"}))
    proc = resolve("process", process); proc.update(overrides); proc["instantiation"] = "true"
    (tmp / "process.json").write_text(json.dumps(proc))
    files = []
    for k, (name, col) in enumerate(filaments):   # four distinct files (identical paths may be merged)
        fk = resolve("filament", name); fk["instantiation"] = "true"; fk["filament_colour"] = [col]
        fp = tmp / f"filament_{k+1}.json"; fp.write_text(json.dumps(fk)); files.append(str(fp))
    out = tmp / "out.3mf"
    four_part_3mf(tmp / "cube.stl", tmp / "in.3mf", base_settings)
    r = subprocess.run([BAMBU, "--datadir", str(tmp / "data"), "--load-settings", f"{tmp/'machine.json'};{tmp/'process.json'}",
                        "--load-filaments", ";".join(files), "--arrange", "1", "--orient", "0", "--ensure-on-bed", "--export-3mf", str(out), str(tmp / "in.3mf")],
                       capture_output=True, text=True)
    if r.returncode != 0 or not out.exists():
        raise SystemExit(f"CLI failed rc={r.returncode}\n{r.stdout[-800:]}\n{r.stderr[-800:]}")
    ps = project_settings(out)
    assert "/Users/" not in json.dumps(ps) and "/private/" not in json.dumps(ps), "local path leaked into settings"
    return ps


plaque_src = project_settings(ROOT / "assets/print-prototypes/CC_2_yellow_red_PROTOTYPE.3mf")
PLAQUE_OVERRIDES = {k: plaque_src[k] for k in ("layer_height", "initial_layer_print_height", "wipe_tower_x", "wipe_tower_y",
                                               "prime_tower_width", "prime_tower_brim_width", "enable_support", "sparse_infill_density")}
PETG = {"PETG Translucent": "Bambu PETG Translucent @BBL A1"}
ALT_BED = "Textured PEI Plate"   # the Cool Plate the PLA prints use refuses PETG (Bambu CLI, 2026-10-29)
FAMILIES = {
    "plaque": dict(process="0.20mm Standard @BBL A1", filament="Bambu PLA Matte @BBL A1", overrides=PLAQUE_OVERRIDES, alt_filaments=PETG,
                   note="Matches the plaque 3MFs: PLA Matte, 0.2 mm layers, 20 mm prime tower at (2, 200)."),
    "bookmark": dict(process="0.16mm Optimal @BBL A1", filament="Bambu PLA Matte @BBL A1", alt_filaments=PETG,
                     overrides={"layer_height": "0.16", "initial_layer_print_height": "0.16", "enable_support": "0"},
                     note="Matches the published bookmarks: 0.16 mm layers, PLA Matte."),
    "case": dict(process="0.16mm Optimal @BBL A1", filament="Bambu TPU for AMS @BBL A1",
                 overrides={"layer_height": "0.16", "initial_layer_print_height": "0.2", "enable_support": "0", "enable_prime_tower": "1",
                            "wall_loops": "3", "sparse_infill_density": "20%", "sparse_infill_pattern": "gyroid"},
                 note="Matches the IH1 TPU projects: 0.16 mm layers, TPU for AMS; prime tower on for more than one colour."),
}

if __name__ == "__main__":
    report = {}
    for fam, cfg in FAMILIES.items():
        with tempfile.TemporaryDirectory() as tmp:
            ps = cli_project_settings(tmp, cfg["process"], cfg["overrides"],
                                      [(cfg["filament"], c) for c in ("#F7D959", "#DE4343", "#FFFFFF", "#000000")], plaque_src)
        nfil = len(ps.get("filament_colour", []))
        per = sorted(k for k, v in ps.items() if isinstance(v, list) and len(v) == nfil)
        alt = {}
        for line, profile in cfg.get("alt_filaments", {}).items():   # another filament line for any slot: its own column of settings
            with tempfile.TemporaryDirectory() as tmp:
                pa = cli_project_settings(tmp, cfg["process"], cfg["overrides"], [(profile, c) for c in ("#F7D959", "#DE4343", "#FFFFFF", "#000000")], plaque_src)
            assert sorted(k for k, v in pa.items() if isinstance(v, list) and len(v) == nfil) == per, f"{line}: per-filament keys differ"
            # keys that vary by slot (colour, slot index, bed corners) must match the base; the rest is one column per line
            varying = [k for k in per if len(set(pa[k])) > 1]
            assert all(pa[k] == ps[k] for k in varying if k != "filament_colour"), f"{line}: slot-varying keys differ"
            vals = {k: pa[k][0] for k in per if k not in varying and pa[k] != ps[k]}
            alt[line] = {"profile": profile, "bed": ALT_BED, "values": vals}
        (OUT / f"{fam}.json").write_text(json.dumps({"family": fam, "note": cfg["note"], "filament_count": nfil,
                                                     "process": cfg["process"], "filament_profile": cfg["filament"],
                                                     "per_filament_keys": len(per), "alt_filaments": alt, "project_settings": ps}, indent=0))
        report[fam] = {"filaments": nfil, "per_filament_keys": len(per), "layer_height": ps.get("layer_height"),
                       "tower": [ps.get("wipe_tower_x"), ps.get("wipe_tower_y"), ps.get("prime_tower_width")], "prime_tower": ps.get("enable_prime_tower")}
    print(json.dumps(report, indent=1))
