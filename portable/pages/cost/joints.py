"""実装を頼む板から、部品ごとの端子の数を数えて joints.json に書く。KiCad 付属の Python で実行する。"""

import json
import pathlib

import pcbnew

ROOT = pathlib.Path(__file__).resolve().parents[2]
OUT = ROOT / 'output/pages/cost'
OUT.mkdir(parents=True, exist_ok=True)
rows = []
for f in pcbnew.LoadBoard(str(ROOT / 'panel/panel.kicad_pcb')).GetFootprints():
    code = f.GetFieldText('LCSC') if f.HasField('LCSC') else ''
    if code and not f.IsDNP():
        rows.append([f.GetReference(), code, sum(1 for p in f.Pads() if p.GetNumber() and (p.IsOnLayer(pcbnew.F_Paste) or p.GetDrillSize().x))])
(OUT / 'joints.json').write_text(json.dumps({'panel': sorted(rows)}))
print(len(rows), sum(r[2] for r in rows))
