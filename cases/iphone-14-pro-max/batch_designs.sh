#!/bin/bash
# Sweep relief settings for the other two selected designs and score the old V1 baselines (same 6-control sets).
set -e; cd "$(dirname "$0")"
C=../../archive/iphone-14-pro-max-tpu-concepts/concepts/neon-green-10
export SSL_CERT_FILE=$(../../.venv/bin/python -c "import certifi;print(certifi.where())")
for d in "labyrinth 15-neon-labyrinth Neon_Labyrinth" "scarab 12-cyber-scarab Cyber_Scarab"; do
  set -- $d
  ./sweep.sh $1 $C/$2.png "1.2 15 0.6 1.5 0.5" "1.2 20 0.5 2.0 0.5" "1.2 10 0.7 1.0 0.3" "1.2 15 0.5 2.0 0.8"
  O=$(ls $C/*.png | grep -v $2 | head -6 | tr '\n' ' ')
  ../../.venv/bin/python compare.py build/old_v1_$3_concept.png $C/$2.png $O 2>/dev/null | python3 -c "
import json,sys;r=json.load(sys.stdin);m=min(r['mismatched'].values());r['margin']=round(m-r['lpips'],4);r['variant']='OLD V1';print(json.dumps(r))" | tee -a build/sweep_$1.jsonl
done
