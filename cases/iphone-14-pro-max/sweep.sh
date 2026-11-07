#!/bin/bash
# Usage: ./sweep.sh NAME CONCEPT "DEPTH BASE EQ SHARP" ... -> build/sweep_NAME.jsonl (one LPIPS row per variant)
set -e; cd "$(dirname "$0")"
export HF_HOME="$PWD/../../models-cache" SSL_CERT_FILE=$(../../.venv/bin/python -c "import certifi;print(certifi.where())")
name=$1; concept=$2; shift 2
C=../../archive/iphone-14-pro-max-tpu-concepts/concepts/neon-green-10
others=$(ls $C/*.png | grep -v "$(basename $concept)" | head -6 | tr '\n' ' ')
for v in "$@"; do
  read d b e s c <<< "$v"; c=${c:-0}; tag="${name}_d${d}_b${b}_e${e}_s${s}_c${c}"
  RELIEF_DEPTH=$d RELIEF_BASE_MM=$b RELIEF_EQ=$e RELIEF_SHARP=$s RELIEF_CREASE=$c ../../.venv/bin/python relief.py $concept $name > /dev/null 2>&1
  ../../.venv/bin/python mesh.py $name > /dev/null 2>&1
  blender -b -P render.py -- build/$tag.png concept build/${name}_IH1_carved.stl:#E8E8E8 > /dev/null 2>&1
  ../../.venv/bin/python compare.py build/$tag.png $concept $others 2>/dev/null | python3 -c "
import json,sys;r=json.load(sys.stdin);m=min(r['mismatched'].values());r['margin']=round(m-r['lpips'],4);r['variant']='$v';print(json.dumps(r))" | tee -a build/sweep_$name.jsonl
done
