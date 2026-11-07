#!/usr/bin/env python3
"""Package STLs as Bambu Lab A1 (0.4 mm) + Bambu TPU for AMS projects and slice-check them with the Bambu Studio CLI.
Profiles in ./profiles are Bambu system profiles (A1 0.4, TPU for AMS, 0.16 mm detail process), no supports.
Orientation is kept as modelled (z = 0 on the bed). Writes exports/NAME_A1_TPU.3mf and evidence/NAME_slice.json.

  ../../.venv/bin/python package.py build/A.stl [build/B.stl ...]
"""
from pathlib import Path
import hashlib, json, subprocess, sys, tempfile, zipfile
HERE = Path(__file__).resolve().parent
BAMBU = "/Applications/BambuStudio.app/Contents/MacOS/BambuStudio"
P = HERE / "profiles"
DATADIR = Path(tempfile.gettempdir()) / "3d-agentic-bambu-data"   # private settings dir: the user's Bambu config is untouched


def run(args, log):
    with open(log, "w") as f:
        return subprocess.run([BAMBU, "--datadir", str(DATADIR)] + args, stdout=f, stderr=subprocess.STDOUT).returncode


for src in map(Path, sys.argv[1:]):
    name = src.stem
    out = HERE / "exports" / f"{name}_A1_TPU.3mf"
    ev = HERE / "evidence"
    rc = run(["--load-settings", f"{P/'machine.json'};{P/'process.json'}", "--load-filaments", str(P / "filament.json"),
              "--arrange", "1", "--orient", "0", "--ensure-on-bed", "--export-3mf", str(out), str(src)], ev / f"{name}_package.log")
    if rc != 0 or not out.exists():
        print(json.dumps({"name": name, "package_rc": rc})); continue
    folder = Path(tempfile.mkdtemp(prefix=f"slice-{name}-"))
    rc2 = run(["--slice", "0", "--outputdir", str(folder), str(out)], ev / f"{name}_slice.log")
    res = json.loads((folder / "result.json").read_text()) if (folder / "result.json").exists() else {}
    pl = (res.get("sliced_plates") or [{}])[0]
    with zipfile.ZipFile(out) as z:
        cfg = json.loads(z.read("Metadata/project_settings.config"))
    rep = {"name": name, "file": f"exports/{out.name}", "sha256": hashlib.sha256(out.read_bytes()).hexdigest(),
           "slicer": "BambuStudio CLI --slice 0", "return_code": res.get("return_code", rc2), "error": (res.get("error_string") or "").strip(),
           "warning": pl.get("warning_message", ""), "hours": round(pl.get("total_predication", 0) / 3600, 2),
           "grams": round(sum(f.get("total_used_g", 0) for f in pl.get("filaments", [])), 2),
           "support_toolpaths": any("Support" in k for k in pl.get("feature_type_times", {})),
           "printer": cfg.get("printer_model"), "filament": cfg.get("filament_settings_id"), "layer_height": cfg.get("layer_height"),
           "supports_enabled": cfg.get("enable_support"), "physical_print": "not printed"}
    rep["ok"] = rep["return_code"] == 0 and not rep["warning"] and not rep["support_toolpaths"]
    (ev / f"{name}_slice.json").write_text(json.dumps(rep, indent=1))
    print(json.dumps(rep))
