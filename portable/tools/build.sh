#!/bin/bash
# 左右の回路図・基板・配線を最初から作り直す。KiCad で手を入れた基板は上書きされる。
set -euo pipefail
cd "$(dirname "$0")"
kpy=/Applications/KiCad/KiCad.app/Contents/Frameworks/Python.framework/Versions/3.9/bin/python3
tmp=$(mktemp -d)
python3 make_lib.py
python3 make_sch.py
(cd route && go build -o "$tmp/route" .)
for hand in right left; do
  $kpy make_pcb.py $hand 2>/dev/null
  $kpy export_route.py $hand "$tmp/$hand-in.json" 2>/dev/null
  "$tmp/route" -in "$tmp/$hand-in.json" -out "$tmp/$hand-out.json"
  $kpy apply_route.py $hand "$tmp/$hand-out.json" 2>/dev/null
done
