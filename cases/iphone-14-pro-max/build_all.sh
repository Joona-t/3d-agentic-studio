#!/bin/bash
# Rebuild every design from settings.json: relief -> two-part case -> printer projects -> renders -> scores.
set -e; cd "$(dirname "$0")"
export HF_HOME="$PWD/../../models-cache" SSL_CERT_FILE=$(../../.venv/bin/python -c "import certifi;print(certifi.where())")
C=../../archive/iphone-14-pro-max-tpu-concepts/concepts
../../.venv/bin/python shell.py > /dev/null
for name in $(python3 -c "import json;print(' '.join(json.load(open('settings.json'))))"); do
  read concept d b e s c title <<< $(python3 -c "import json;x=json.load(open('settings.json'))['$name'];print(x['concept'],x['depth'],x['base_mm'],x['eq'],x['sharp'],x['crease'],x['title'].replace(' ','_'))")
  RELIEF_DEPTH=$d RELIEF_BASE_MM=$b RELIEF_EQ=$e RELIEF_SHARP=$s RELIEF_CREASE=$c ../../.venv/bin/python relief.py $C/$concept $name > /dev/null 2>&1
  ../../.venv/bin/python twopart.py $name > /dev/null
  cp build/IH1_${name}_plate.stl build/IH1_${title}_plate.stl
  blender -b -P render.py -- build/IH1_${name}_assembled_green.png concept build/IH1_${name}_assembled.stl:#9BF22E > /dev/null 2>&1
  blender -b -P render.py -- build/IH1_${name}_assembled_grey.png concept build/IH1_${name}_assembled.stl:#E8E8E8 > /dev/null 2>&1
  blender -b -P render.py -- build/IH1_${name}_plate_top.png top build/IH1_${title}_plate.stl:#9BF22E > /dev/null 2>&1
  O=$(ls $C/neon-green-10/*.png | grep -v $(basename $concept) | head -6 | tr '\n' ' ')
  ../../.venv/bin/python compare.py build/IH1_${name}_assembled_grey.png $C/$concept $O 2>/dev/null > evidence/${name}_score.json
  python3 -c "import json;r=json.load(open('evidence/${name}_score.json'));r['margin']=round(min(r['mismatched'].values())-r['lpips'],4);json.dump(r,open('evidence/${name}_score.json','w'),indent=1);print('$name','lpips',r['lpips'],'margin',r['margin'],'control',r['control_passed'])"
done
cp build/IH1_frame.stl build/IH1_frame.stl 2>/dev/null || true
../../.venv/bin/python twopart.py fibonacci > /dev/null && cp build/IH1_fibonacci_frame.stl build/IH1_frame.stl
../../.venv/bin/python package.py build/IH1_frame.stl build/IH1_Fibonacci_Blossom_plate.stl build/IH1_Neon_Labyrinth_plate.stl build/IH1_Cyber_Scarab_plate.stl
