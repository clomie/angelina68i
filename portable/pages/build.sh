#!/bin/bash
# 3 つのページを最初から作り直し、output/pages/ に書き出す。使う Python の準備は README.md にある。
# 途中のデータは output/pages/work/ に置く。
set -euo pipefail
cd "$(dirname "$0")"
kpy=/Applications/KiCad/KiCad.app/Contents/Frameworks/Python.framework/Versions/3.9/bin/python3
[ -x "$kpy" ] || kpy=python3  # KiCad の公式コンテナーでは、標準の Python から pcbnew を使える
py=${PY:-../.venv/bin/python}
work=../output/pages/work
mkdir -p $work
log=$work/kicad.log
: > $log

echo '== 組み立て図と部品表'
$kpy ../tools/make_fab.py 2>> $log

echo '== 部品を載せた基板'
$py boards/parts3d.py
$kpy boards/attach.py 2>> $log
for b in right left centre link port sensor click; do
  kicad-cli pcb export glb -f --subst-models --user-origin 0x0mm -o $work/$b.glb $work/$b-full.kicad_pcb >> $log 2>&1
  for side in top bottom; do
    kicad-cli pcb render --side $side -w 4000 -h 4000 --background transparent --quality basic -o $work/$b-$side.png $work/$b-bare.kicad_pcb >> $log 2>&1
  done
done
$py boards/cables.py
$py boards/pack.py

echo '== 手はんだの細かさ'
$kpy solder/joints.py 2>> $log
$py solder/images.py
$py solder/page.py

echo '== 費用'
$kpy cost/joints.py 2>> $log
$kpy cost/drawing.py 2>> $log  # 基板の置き方を boards/ のデータから読むため、先に boards/ を作っておく
$py cost/cost.py
$py cost/preview.py
