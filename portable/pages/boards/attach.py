"""部品に 3D の形を付けた基板 (full) と、部品の形を外した基板 (bare) を、作業用に書き出す。KiCad 付属の Python で実行する。

部品の一覧は parts.json に書く。元の基板は変えない。先に parts3d.py を実行しておく。
"""

import json
import pathlib
import sys

ROOT = pathlib.Path(__file__).resolve().parents[2]
WORK = ROOT / 'output/pages/work'
sys.path.insert(0, str(ROOT / 'tools'))
import kicad  # noqa: E402

APP = kicad.start()

import pcbnew  # noqa: E402

T = pcbnew.ToMM
have = {p.stem for p in (WORK / 'models').glob('*.step')}
out = {}
for b in ('right', 'left', 'centre', 'link', 'port', 'sensor', 'click'):
    d = pcbnew.LoadBoard(str(ROOT / b / f'{b}.kicad_pcb'))
    parts = {}
    miss = []
    for f in d.GetFootprints():
        n = str(f.GetFPID().GetLibItemName())
        if n in have:
            f.Models().clear()
            m = pcbnew.FP_3DMODEL()
            m.m_Filename = str(WORK / 'models' / f'{n}.step')
            m.m_Show = True
            f.Models().append(m)
        elif not f.Models() and not n.startswith('ScrewHole'):
            miss.append(n)
        try:
            lcsc = f.GetFieldText('LCSC')
        except Exception:
            lcsc = ''
        p = f.GetPosition()
        parts[f.GetReference()] = {
            'fp': n,
            'value': f.GetValue(),
            'lcsc': lcsc,
            'x': round(T(p.x), 3),
            'y': round(T(p.y), 3),
            'pads': sum(1 for q in f.Pads() if q.IsOnCopperLayer() and q.GetAttribute() != pcbnew.PAD_ATTRIB_NPTH),
        }
    pcbnew.SaveBoard(str(WORK / f'{b}-full.kicad_pcb'), d)
    for f in d.GetFootprints():
        f.Models().clear()
    pcbnew.SaveBoard(str(WORK / f'{b}-bare.kicad_pcb'), d)
    bb = d.GetBoardEdgesBoundingBox()
    out[b] = {'parts': parts, 'box': [T(bb.GetLeft()), T(bb.GetTop()), T(bb.GetRight()), T(bb.GetBottom())], 't': T(d.GetDesignSettings().GetBoardThickness())}
    print(b, len(parts), '形が無い', miss, out[b]['box'], out[b]['t'])
(WORK / 'parts.json').write_text(json.dumps(out, ensure_ascii=False), encoding='utf-8')
