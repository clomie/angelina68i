#!/bin/bash
# 回路図と基板を KiCad の設計チェックに掛け、件数と先頭の数件を表示する。
# 指摘が 1 件でもあれば、0 以外の終了コードで終わる。
cd "$(dirname "$0")/.."
out=${OUT:-$(mktemp -d)}
bad=0
for h in right left centre contact plug sensor click panel panel-fine; do
  [ -f $h/$h.kicad_sch ] && { kicad-cli sch erc $h/$h.kicad_sch --format json -o $out/$h-erc.json --severity-all >/dev/null 2>&1 || exit 1; }
  [ -f $h/$h.kicad_pcb ] && kicad-cli pcb drc $h/$h.kicad_pcb --format json -o $out/$h-drc.json --severity-all $([ -f $h/$h.kicad_sch ] && echo --schematic-parity) >/dev/null 2>&1
  python3 - $h $out <<'P' || bad=1
import collections, json, os, sys
hand, out = sys.argv[1:]
found = {}
if os.path.exists(f'{out}/{hand}-erc.json'):
    d = json.load(open(f'{out}/{hand}-erc.json'))
    found['ERC'] = [v for s in d['sheets'] for v in s['violations']]
if os.path.exists(f'{out}/{hand}-drc.json'):
    d = json.load(open(f'{out}/{hand}-drc.json'))
    found.update({'DRC': d['violations'], '未配線': d['unconnected_items'], '回路図との差': d.get('schematic_parity', [])})
for name, items in found.items():
    print(hand, name, len(items), dict(collections.Counter(f"{v['severity']}:{v['type']}" for v in items)))
    for v in items[:int(os.environ.get('SHOW', 3))]:
        print('   ', v['type'], v['description'], [(i['description'], i.get('pos')) for i in v['items']])
sys.exit(any(found.values()))
P
done
kpy=/Applications/KiCad/KiCad.app/Contents/Frameworks/Python.framework/Versions/3.9/bin/python3
[ -x "$kpy" ] || kpy=python3  # KiCad の公式コンテナーでは、標準の Python から pcbnew を使える
$kpy tools/verify.py 2>/dev/null || bad=1
$kpy tools/verify_small.py 2>/dev/null || bad=1
exit $bad
