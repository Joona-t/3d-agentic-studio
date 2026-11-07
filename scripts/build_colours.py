#!/usr/bin/env python3
"""Official Bambu Lab filament colours -> data/bambu-colours.json.

Source: the colour list Bambu Studio ships, profiles/BBL/filament/filaments_color_codes.json (Bambu Studio
02.08.02.61 on this Mac). Kept: every PLA line, TPU for AMS (used for the phone cases) and PETG Translucent. Names in English;
multi-colour filaments (gradient, dual, tri) keep all their colours. Nothing is typed by hand.

  python3 scripts/build_colours.py [path/to/filaments_color_codes.json]
"""
from pathlib import Path
import json, sys, collections

ROOT = Path(__file__).resolve().parent.parent
SRC = Path(sys.argv[1]) if len(sys.argv) > 1 else Path("/Applications/BambuStudio.app/Contents/Resources/profiles/BBL/filament/filaments_color_codes.json")
KIND = {"单色": "single", "渐变色": "gradient", "多拼色": "multi"}

raw = json.loads(SRC.read_text())["data"]
LAST = ["PETG Translucent"]   # appended after every older line: share links store colours by their position in this list
keep = [x for x in raw if x["fila_type"].startswith("PLA") or x["fila_type"] == "TPU for AMS" or x["fila_type"] in LAST]
lines = collections.OrderedDict()
order = ["PLA Basic", "PLA Matte", "PLA Silk+", "PLA Silk", "PLA Translucent", "PLA Lite", "PLA Tough+", "PLA Tough",
         "PLA Sparkle", "PLA Metal", "PLA Marble", "PLA Wood", "PLA Glow", "PLA Galaxy", "PLA-CF", "TPU for AMS"]
for t in order + sorted({x["fila_type"] for x in keep} - set(order) - set(LAST)) + LAST:
    items = [x for x in keep if x["fila_type"] == t]
    if not items:
        continue
    lines[t] = [{"name": x["fila_color_name"].get("en") or x["fila_color_name"].get("zh"), "code": x["fila_color_code"],
                 "colors": [c[:7].upper() for c in x["fila_color"]],
                 "alpha": [round(int(c[7:9], 16) / 255, 2) if len(c) == 9 else 1.0 for c in x["fila_color"]],
                 "kind": KIND.get(x["fila_color_type"], "single")} for x in items]
out = {"source": "Bambu Studio 02.08.02.61, profiles/BBL/filament/filaments_color_codes.json (official Bambu Lab colour list)",
       "note": "Screen colours are approximations of real filament; translucent and silk finishes look different in person.",
       "lines": [{"type": t, "colours": v} for t, v in lines.items()]}
(ROOT / "data" / "bambu-colours.json").write_text(json.dumps(out, indent=1, ensure_ascii=False))
print(json.dumps({t: len(v) for t, v in lines.items()}), sum(len(v) for v in lines.values()), "colours")
