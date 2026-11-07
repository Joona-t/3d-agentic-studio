#!/usr/bin/env python3
"""Build data/catalog.json from the real prototype files. Nothing in the site is typed by hand
about a design that this script could read from a file instead.

Sources (all under assets/ → ../cc-bookshelf-art):
  cc{n}-artwork.png                         engraving source (reconstructed stencil)
  concepts/*.png                            concept sheets (crops come from media/concept-crops.json)
  print-prototypes/CC_{n}_geometry.json     geometry report written by build_plaque.py
  print-prototypes/CC_{n}_*.stl / *.3mf     meshes and slicer projects
  slice-checks/CC_{n}/result.json           Bambu Studio CLI slice result for the yellow/red 3MF
  QUALITY_REPORT.json                       the batch audit
  signature-prototype/*                     signed 195 mm concept 11
  data/slice-evidence/*.json                CLI slice results taken by this project, bound to a sha256

Run:  python3 scripts/build_catalog.py
"""
from pathlib import Path
import json, hashlib, zipfile, datetime, sys

ROOT = Path(__file__).resolve().parent.parent
A = ROOT / "assets"
OUT = ROOT / "data" / "catalog.json"

# Facts stated by the owner in the brief (not derivable from files). Keep this list short and sourced.
OWNER_FACTS = {
    "lelouch_in": [3, 8],
    "orange_variants": [2, 5, 13, 15, 20, 25],
    "signature": {"artist": "Tyrninoksa", "katakana": "ティルニノクサ", "position": "bottom left"},
}


def rel(p: Path) -> str:
    return str(p.relative_to(ROOT)).replace("\\", "/")


def sha256(p: Path) -> str:
    h = hashlib.sha256()
    with open(p, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def file_entry(p: Path, label: str, kind: str, **extra):
    if not p.exists():
        return {"label": label, "kind": kind, "path": rel(p), "exists": False, **extra}
    e = {"label": label, "kind": kind, "path": rel(p), "exists": True, "bytes": p.stat().st_size,
         "modified": datetime.datetime.fromtimestamp(p.stat().st_mtime).isoformat(timespec="minutes"), **extra}
    if kind == "3mf":
        e["sha256"] = sha256(p)
        e.update(read_3mf(p))
    return e


def read_3mf(p: Path):
    """Filament and plate settings as stored in the project file (what the slicer will read)."""
    try:
        with zipfile.ZipFile(p) as z:
            cfg = json.loads(z.read("Metadata/project_settings.config"))
            names = z.namelist()
    except (zipfile.BadZipFile, KeyError, json.JSONDecodeError) as e:
        return {"settings": None, "settings_error": str(e)}
    one = lambda k: (cfg.get(k) or [None])[0] if isinstance(cfg.get(k), list) else cfg.get(k)
    return {"settings": {
        "filament_colour": cfg.get("filament_colour"),
        "filament_settings_id": cfg.get("filament_settings_id"),
        "filament_type": cfg.get("filament_type"),
        "printer": cfg.get("printer_settings_id"),
        "print_profile": cfg.get("print_settings_id"),
        "layer_height_mm": float(cfg.get("layer_height", 0) or 0),
        "nozzle_mm": float(one("nozzle_diameter") or 0),
        "prime_tower": {"enabled": cfg.get("enable_prime_tower") == "1", "x": float(one("wipe_tower_x") or 0),
                        "y": float(one("wipe_tower_y") or 0), "width_mm": float(cfg.get("prime_tower_width", 0) or 0),
                        "brim_mm": float(cfg.get("prime_tower_brim_width", 0) or 0)},
        "support": cfg.get("enable_support") == "1",
        "bed_mm": 256 if "256x256" in (cfg.get("printable_area") or []) else None,
        "saved_by_bambu_studio_gui": "Metadata/plate_1.png" in names,
    }}


def read_slice(result_path: Path):
    """Summarise a Bambu Studio CLI result.json. Returns None when there is no file."""
    if not result_path.exists():
        return None
    try:
        x = json.loads(result_path.read_text())
    except json.JSONDecodeError as e:
        return {"ok": False, "error": f"unreadable result.json: {e}"}
    plates = x.get("sliced_plates") or []
    pl = plates[0] if plates else {}
    fil = pl.get("filaments") or []
    objs = pl.get("objects") or []
    bb = objs[0].get("bbox") if objs else None
    return {
        "ok": x.get("return_code") == 0 and len(fil) == 2 and not pl.get("warning_message"),
        "return_code": x.get("return_code"),
        "error": (x.get("error_string") or "").strip(),
        "warning": pl.get("warning_message") or "",
        "layer_height_mm": round(x.get("layer_height", 0), 2) if x.get("layer_height") else None,
        "hours": round(pl.get("total_predication", 0) / 3600, 2) if pl else None,
        "grams_total": round(sum(f.get("total_used_g", 0) for f in fil), 1) if fil else None,
        "grams_per_filament": [round(f.get("total_used_g", 0), 2) for f in fil],
        "filament_ids": [f.get("filament_id") for f in fil],
        "filament_changes": pl.get("filament_change_times"),
        "bbox_mm": bb,
        "triangles": objs[0].get("triangle_count") if objs else None,
    }


def geometry(n: int, folder: Path):
    p = folder / f"CC_{n}_geometry.json"
    if not p.exists():
        return None
    g = json.loads(p.read_text())
    return {
        "plaque_size_mm": g["plaque_size_mm"], "recess_depth_mm": g["recess_depth_mm"],
        "accent_thickness_mm": g["accent_thickness_mm"], "nozzle_assumed_mm": g.get("nozzle_assumed_mm"),
        "body": {k: g["plaque_body"][k] for k in ("vertices", "faces", "watertight", "components")},
        "accent": {k: g["accent"][k] for k in ("vertices", "faces", "watertight", "components")},
        "accent_bounds_mm": g["accent"]["bounds"],
        "caveat": g.get("caveat"),
    }


def evidence_for(path: Path):
    """A slice result this project took itself, valid only while the file hash still matches."""
    out = []
    for side in sorted((ROOT / "data" / "slice-evidence").glob("*.json")):
        s = json.loads(side.read_text())
        if Path(s["file"]).parts[-2:] != path.parts[-2:]:
            continue
        current = sha256(path) if path.exists() else None
        out.append({"evidence_file": rel(side), "sliced_at": s["sliced_at"], "slicer": s["slicer"],
                    "sha256_at_slice": s["sha256"], "matches_current_file": current == s["sha256"],
                    "result": read_slice_obj(s["result"])})
    return out


def read_slice_obj(x):
    tmp = ROOT / "data" / "_tmp_result.json"
    tmp.write_text(json.dumps(x))
    try:
        return read_slice(tmp)
    finally:
        tmp.unlink()


def load_prints():
    """Owner-recorded physical test prints (data/prints.json). The only source for the Physical print badge."""
    p = ROOT / "data" / "prints.json"
    if not p.exists():
        return {}
    by = {}
    for e in json.loads(p.read_text()).get("prints", []):
        if e.get("result") not in ("success", "issues", "failed", "printed") or not (e.get("version") or e.get("project")):
            raise SystemExit(f"data/prints.json: bad entry {e} (needs project or version, and result success|issues|failed|printed)")
        for ph in e.get("photos", []) + ([e["photo"]] if e.get("photo") else []):
            if not (ROOT / ph).exists():
                raise SystemExit(f"data/prints.json: photo not found: {ph}")
        if e.get("version"):
            by.setdefault(e["version"], []).append(e)
    for v in by.values():
        v.sort(key=lambda e: e.get("date", ""))
    return by


def physical(prints, vid):
    entries = prints.get(vid, [])
    if not entries:
        return {"status": "none", "entries": [], "note": "No physical print of this version is recorded yet."}
    return {"status": entries[-1]["result"], "entries": entries,
            "note": f"{len(entries)} test print(s) recorded; latest {entries[-1].get('date', 'undated')}: {entries[-1]['result']}."}


VIEWER = json.loads((ROOT / "data" / "viewer-meshes.json").read_text()) if (ROOT / "data" / "viewer-meshes.json").exists() else {}


def viewer_meshes(meshes):
    """Point the viewer at media/viewer/*.stl.gz (scripts/viewer_meshes.py) when it exists; keep the raw path as *_source."""
    for part in ("body", "floor", "stars"):
        src = meshes.get(part)
        if src and src in VIEWER:
            meshes[f"{part}_source"] = src
            meshes[part] = VIEWER[src]["gz"]
            meshes[f"{part}_gz_bytes"] = VIEWER[src]["bytes"]
            meshes[f"{part}_viewer_triangles"] = VIEWER[src]["triangles_after"]
    return meshes


def meshes_of(folder, body, floor, stars=None):
    """Mesh paths plus existence and size, the way the viewer and the download table read them."""
    out = {"body": rel(folder / body), "floor": rel(folder / floor)}
    for part, name in (("body", body), ("floor", floor)):
        f = folder / name
        out[f"{part}_exists"] = f.exists()
        out[f"{part}_bytes"] = f.stat().st_size if f.exists() else None
    if stars:
        out["stars"] = rel(folder / stars)
        out["stars_exists"] = (folder / stars).exists()
    return out


def main():
    prints = load_prints()
    quality = {q["design"]: q for q in json.loads((A / "QUALITY_REPORT.json").read_text())}
    rp = ROOT / "data" / "plaque-ratings.json"   # Joona's 1-5 ratings: how close each printable stencil is to its concept
    rated = {r["concept"]: r for r in json.loads(rp.read_text()).get("ratings", [])} if rp.exists() else {}
    for r in rated.values():
        if not (1 <= int(r["score"]) <= 5):
            raise SystemExit(f"data/plaque-ratings.json: score must be 1-5: {r}")
    crops = json.loads((ROOT / "media" / "concept-crops.json").read_text())["concepts"]
    pp = A / "print-prototypes"
    designs = []
    for n in range(1, 26):
        art = A / f"cc{n}-artwork.png"
        sheet = crops.get(str(n), {}).get("sheet")
        d = {
            "id": f"cc{n}", "number": n, "title": f"Concept {n}",
            "characters": ["C.C.", "Lelouch"] if n in OWNER_FACTS["lelouch_in"] else ["C.C."],
            "concept": {"sheet": rel(A / "concepts" / sheet) if sheet else None,
                        "crop": f"media/concepts/cc{n}.webp" if (ROOT / "media/concepts" / f"cc{n}.webp").exists() else None,
                        "review_sheet": rel(A / "concepts" / ("stencil-review-1-10.jpg" if n <= 10 else "stencil-review-11-25.jpg"))},
            "source": {"path": rel(art), "exists": art.exists(), "thumb": f"media/thumbs/cc{n}.webp",
                       "previous_version": rel(A / "previous-reconstructions" / f"cc{n}-artwork.png")
                       if (A / "previous-reconstructions" / f"cc{n}-artwork.png").exists() else None},
            "versions": [],
            "rating": rated.get(n),
        }
        v = {
            "id": f"cc{n}-225", "label": "Original 225 mm", "size_mm": [225, 225, 4], "signed": False,
            "meshes": {"body": rel(pp / f"CC_{n}_plaque_body.stl"), "floor": rel(pp / f"CC_{n}_red_floor.stl"),
                       "body_exists": (pp / f"CC_{n}_plaque_body.stl").exists(),
                       "floor_exists": (pp / f"CC_{n}_red_floor.stl").exists(),
                       "body_bytes": (pp / f"CC_{n}_plaque_body.stl").stat().st_size if (pp / f"CC_{n}_plaque_body.stl").exists() else None,
                       "floor_bytes": (pp / f"CC_{n}_red_floor.stl").stat().st_size if (pp / f"CC_{n}_red_floor.stl").exists() else None},
            "geometry": geometry(n, pp),
            "files": [],
            "slice": {"yellow_red": read_slice(A / "slice-checks" / f"CC_{n}" / "result.json"),
                      "yellow_red_source": rel(A / "slice-checks" / f"CC_{n}" / "result.json")},
            "quality_report": {k: quality[n][k] for k in ("passed_geometry_and_slice", "red_g", "total_g", "hours", "warnings")} if n in quality else None,
            "physical_print": physical(prints, f"cc{n}-225"),
        }
        yr = pp / f"CC_{n}_yellow_red_PROTOTYPE.3mf"
        fe = file_entry(yr, "Yellow / red two-colour 3MF", "3mf", colorway="yellow_red", status="prototype")
        fe["evidence"] = evidence_for(yr)
        v["files"].append(fe)
        if n in OWNER_FACTS["orange_variants"]:
            oy = pp / f"CC_{n}_orange_yellow_VERIFY_FILAMENT.3mf"
            v["files"].append(file_entry(oy, "Orange / yellow two-colour 3MF", "3mf", colorway="orange_yellow",
                                         status="verify_filament",
                                         note="Same geometry as the yellow/red file with the colours swapped in the project settings. "
                                              "Both filament slots still carry Bambu PLA Matte placeholder profiles; the translucent "
                                              "orange spool's profile has not been verified."))
        v["files"].append(file_entry(pp / f"CC_{n}_plaque_body.stl", "Plaque body STL", "stl", part="body"))
        v["files"].append(file_entry(pp / f"CC_{n}_red_floor.stl", "Recessed floor STL", "stl", part="floor"))
        d["versions"].append(v)

        # Signed 195 mm versions for every concept except 11 (whose signed version is the signature prototype below):
        # wall-prints-195mm/build_signed.py rebuilt each plaque with the C.C. 11 construction and sliced it (check-n/).
        wp = A / "wall-prints-195mm"
        if n != 11 and (wp / f"CC_{n}_plaque_body.stl").exists():
            signed3 = wp / f"CC_{n}_195mm_signed.3mf"
            fe = file_entry(signed3, "Signed 195 mm two-colour 3MF", "3mf", status="prototype_signed")
            fe["evidence"] = evidence_for(signed3)
            sig = OWNER_FACTS["signature"] | {"image": rel(A / "signature-prototype" / "signature.png"), "builder": rel(wp / "build_signed.py")}
            sv = {
                "id": f"cc{n}-195-signed", "label": "Signed 195 mm", "size_mm": [195, 195, 4], "signed": True, "signature": sig,
                "meshes": meshes_of(wp, f"CC_{n}_plaque_body.stl", f"CC_{n}_red_floor.stl"),
                "geometry": {"caveat": "Signed 195 mm meshes generated using the successful C.C. 11 construction."},
                "files": [fe, file_entry(wp / f"CC_{n}_plaque_body.stl", "Signed plaque body STL", "stl", part="body"),
                          file_entry(wp / f"CC_{n}_red_floor.stl", "Signed recessed floor STL", "stl", part="floor")],
                "slice": {"yellow_red": read_slice(wp / f"check-{n}" / "result.json"), "yellow_red_source": rel(wp / f"check-{n}" / "result.json")},
                "quality_report": None, "physical_print": physical(prints, f"cc{n}-195-signed"),
            }
            d["versions"].insert(0, sv)
            if n == 13:   # Joona's orange-star experiments (2026-10-29): a third mesh in orange
                f3 = wp / "CC_13_195mm_signed_orange_stars_VERIFY_FILAMENT.3mf"
                fm = wp / "CC_13_195mm_signed_orange_moons_border_VERIFY_FILAMENT.3mf"
                d["versions"].insert(1, {
                    "id": "cc13-195-orange-stars", "label": "Signed 195 mm · orange stars", "size_mm": [195, 195, 4], "signed": True, "signature": sig,
                    "meshes": meshes_of(wp, "CC_13_3color_body.stl", "CC_13_red_floor.stl", "CC_13_3color_orange_stars.stl"),
                    "geometry": {"caveat": "Three-colour variant: the stars are a separate mesh on a third filament slot (make_cc13_stars.py)."},
                    "files": [file_entry(f3, "Three-colour orange stars 3MF", "3mf", status="verify_filament")],
                    "slice": {"yellow_red": read_slice(wp / "check-13-3color" / "result.json"), "yellow_red_source": rel(wp / "check-13-3color" / "result.json")},
                    "quality_report": None, "physical_print": physical(prints, "cc13-195-orange-stars"),
                })
                d["versions"].insert(2, {
                    "id": "cc13-orange-moons-border", "label": "Orange stars, crescents & border", "size_mm": [195, 195, 4], "signed": True, "signature": sig,
                    "meshes": meshes_of(wp, "CC_13_moons_body.stl", "CC_13_moons_floor.stl", "CC_13_moons_orange_stars.stl"),
                    "geometry": {"caveat": "Draft: orange crescents and border as a third mesh (make_cc13_orange_accents.py); not sliced."},
                    "files": [file_entry(fm, "Orange stars, crescents and border 3MF (draft)", "3mf", status="verify_filament")],
                    "slice": {"yellow_red": None, "yellow_red_source": None},
                    "quality_report": None, "physical_print": physical(prints, "cc13-orange-moons-border"),
                })

        if n == 11:
            sp = A / "signature-prototype"
            final = sp / "CC11_artist_195_FINAL.3mf"
            fe = file_entry(final, "Signed 195 mm two-colour 3MF (FINAL)", "3mf", colorway="file_colours", status="prototype_signed")
            fe["evidence"] = evidence_for(final)
            sv = {
                "id": "cc11-195-signed", "label": "Signed 195 mm", "size_mm": [195, 195, 4], "signed": True,
                "signature": OWNER_FACTS["signature"] | {"image": rel(sp / "signature.png"),
                                                           "builder": rel(sp / "build_signature.py")},
                "meshes": {"body": rel(sp / "CC_11_plaque_body.stl"), "floor": rel(sp / "CC_11_red_floor.stl"),
                           "body_exists": (sp / "CC_11_plaque_body.stl").exists(),
                           "floor_exists": (sp / "CC_11_red_floor.stl").exists(),
                           "body_bytes": (sp / "CC_11_plaque_body.stl").stat().st_size,
                           "floor_bytes": (sp / "CC_11_red_floor.stl").stat().st_size},
                "geometry": {"plaque_size_mm": [195, 195, 4], "recess_depth_mm": 1, "accent_thickness_mm": 0.24,
                             "nozzle_assumed_mm": 0.4, "body": None, "accent": None, "accent_bounds_mm": None,
                             "caveat": "Built by signature-prototype/build_signature.py; no geometry.json was written for this version."},
                "files": [fe,
                          file_entry(sp / "CC11_signed_195mm.3mf", "Signed 195 mm 3MF (earlier save)", "3mf", colorway="yellow_red", status="superseded"),
                          file_entry(sp / "CC_11_plaque_body.stl", "Signed plaque body STL", "stl", part="body"),
                          file_entry(sp / "CC_11_red_floor.stl", "Signed recessed floor STL", "stl", part="floor")],
                "slice": {"yellow_red": read_slice(sp / "finalcheck" / "result.json"),
                          "yellow_red_source": rel(sp / "finalcheck" / "result.json"),
                          "note": "finalcheck/result.json was written at 16:54 on 2026-10-28; the FINAL 3MF was saved at 19:06. "
                                  "See the hash-bound evidence on the FINAL file for a slice of the exact current bytes."},
                "quality_report": None,
                "physical_print": physical(prints, "cc11-195-signed"),
                "plate_thumbnail": "media/plates/cc11-signed-195.png",
            }
            d["versions"].insert(0, sv)
            # the restored, unmodified 225 mm file (from the project zip) for the original version
            restored = ROOT / "restored" / "CC_11_yellow_red_PROTOTYPE.3mf"
            if restored.exists():
                r = file_entry(restored, "Yellow / red 3MF, unmodified copy from the project zip", "3mf", colorway="yellow_red",
                               status="prototype", restored_from=rel(A / "CC_Bookshelf_Art_25_Prototypes.zip"))
                r["evidence"] = evidence_for(restored)
                v["files"].insert(1, r)
            v["plate_thumbnail"] = "media/plates/cc11-resaved-225.png"
        designs.append(d)

    stand = A / "print-prototypes" / "Shelf_stand_4mm_slot.stl"
    extras = {
        "stand": file_entry(stand, "Shelf stand STL (4.5 mm slot for a 4 mm plaque)", "stl",
                            size_mm=[140, 55, 15], slot_mm=[124, 4.5, 10.5], status="prototype_untested",
                            note="A physical fit test is still needed (SHOWCASE.md).", mesh=rel(stand)),
        "zip": file_entry(A / "CC_Bookshelf_Art_25_Prototypes.zip", "All 25 prototypes, zipped", "zip"),
        "size_experiments": [
            {"label": "240 mm (concepts 2 and 5)", "folder": rel(A / "print-prototypes-240mm"),
             "outcome": "Collided with the two-colour purge tower in the initial Bambu A1 slice (SHOWCASE.md). Not recommended."},
            {"label": "227 mm (concept 5)", "folder": rel(A / "size-test-227"),
             "slice": read_slice(A / "slice-checks" / "size-test-227" / "result.json")},
            {"label": "230 mm (concept 5)", "folder": rel(A / "size-test-230"),
             "slice": read_slice(A / "slice-checks" / "size-test-230" / "result.json")},
        ],
        "scripts": {k: rel(A / k) for k in ("build_plaque.py", "package_plaque.py", "batch_build.py", "batch_slice.py", "colour_variants.py")},
        "docs": {"showcase": rel(A / "SHOWCASE.md"), "quality_report": rel(A / "QUALITY_REPORT.json")},
    }
    # fleet-wide numbers from the real slice results
    ok = [v for d in designs for v in d["versions"][:1] if v["slice"]["yellow_red"] and v["slice"]["yellow_red"]["ok"]]
    hours = [v["slice"]["yellow_red"]["hours"] for v in ok]
    grams = [v["slice"]["yellow_red"]["grams_total"] for v in ok]
    printed = sorted({v["id"] for d in designs for v in d["versions"] if v["physical_print"]["status"] in ("success", "printed")})
    summary = {"designs": len(designs), "sliced_ok": len(ok), "printed_ok": len(printed), "prints_recorded": sum(len(x) for x in prints.values()), "hours_range": [min(hours), max(hours)] if hours else None,
               "grams_range": [min(grams), max(grams)] if grams else None,
               "orange_variants": OWNER_FACTS["orange_variants"], "lelouch_in": OWNER_FACTS["lelouch_in"],
               "generated": datetime.datetime.now().isoformat(timespec="minutes")}
    for _d in designs:
        for _v in _d["versions"]:
            viewer_meshes(_v["meshes"])
    if extras["stand"].get("mesh") in VIEWER:
        extras["stand"]["mesh_source"], extras["stand"]["mesh"] = extras["stand"]["mesh"], VIEWER[extras["stand"]["mesh"]]["gz"]
    OUT.write_text(json.dumps({"summary": summary, "designs": designs, "extras": extras,
                               "colorways": [
                                   {"id": "yellow_red", "label": "Yellow / red", "body": "#f7d959", "floor": "#de4343",
                                    "kind": "file", "note": "Matches the generated yellow/red 3MF project colours (#F7D959 / #DE4343)."},
                                   {"id": "orange_yellow", "label": "Orange / yellow", "body": "#ff8b16", "floor": "#f7d959",
                                    "kind": "file_some", "note": "A downloadable 3MF exists for six concepts; the orange is drawn opaque. "
                                                                 "It does not simulate a translucent filament."},
                                   {"id": "pink_red", "label": "Pink / red", "body": "#ff79b0", "floor": "#d9142b",
                                    "kind": "preview", "note": "Visual preview only. No file ships with these colours."},
                               ]}, indent=1))
    print(json.dumps(summary))
    missing = [(d["number"], f["path"]) for d in designs for v in d["versions"] for f in v["files"] if not f["exists"]]
    print("missing files:", missing or "none")


if __name__ == "__main__":
    main()
