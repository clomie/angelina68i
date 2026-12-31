#!/bin/bash
# 回路図・基板・配線を最初から作り直す。KiCad で手を入れた基板は上書きされる。
# 引数に基板の名前 (right left centre contact plug sensor click) を渡すと、その基板だけを作り直す。
# 最後に、小さな基板を 1 枚の板に並べ直す。
set -euo pipefail
cd "$(dirname "$0")"
kpy=/Applications/KiCad/KiCad.app/Contents/Frameworks/Python.framework/Versions/3.9/bin/python3
[ -x "$kpy" ] || kpy=python3  # KiCad の公式コンテナーでは、標準の Python から pcbnew を使える
tmp=$(mktemp -d)
python3 make_lib.py
python3 make_sch.py
python3 make_small_sch.py
(cd route && go build -o "$tmp/route" .)
for b in "${@:-right left centre contact plug sensor click}"; do
  for name in $b; do
    case $name in
      right | left) $kpy make_pcb.py "$name" 2>/dev/null ;;
      *) $kpy make_small_pcb.py "$name" 2>/dev/null ;;
    esac
    $kpy export_route.py "$name" "$tmp/$name-in.json" 2>/dev/null
    echo "== $name"
    "$tmp/route" -tries 60 -in "$tmp/$name-in.json" -out "$tmp/$name-out.json" 2>&1 | tail -1
    $kpy apply_route.py "$name" "$tmp/$name-out.json" 2>/dev/null
  done
done
$kpy make_panel.py 2>/dev/null
