"""部品ごとに、はんだ付けする端子の数と間隔を表示し、端子の形を shapes.json に、基板ごとの数を joints.json に書く。KiCad 付属の Python で実行する。

表示した数は、page.html に手で書く箇所の数を確かめるために使う。
"""

import collections
import json
import pathlib
import sys

ROOT = pathlib.Path(__file__).resolve().parents[2]
WORK = ROOT / 'output/pages/work'
WORK.mkdir(parents=True, exist_ok=True)
sys.path.insert(0, str(ROOT / 'tools'))
import kicad  # noqa: E402

APP = kicad.start()

import pcbnew  # noqa: E402

mm = pcbnew.ToMM
shapes, totals = {}, {}
for n in ('right', 'left', 'centre', 'link', 'sensor', 'click'):
    b = pcbnew.LoadBoard(str(ROOT / n / f'{n}.kicad_pcb'))
    g = collections.OrderedDict()
    for fp in b.GetFootprints():
        r = fp.GetReference()
        if r[0] == 'H':
            continue
        name = str(fp.GetFPID().GetLibItemName())
        P = [p for p in fp.Pads() if p.GetAttribute() != pcbnew.PAD_ATTRIB_NPTH and (p.IsOnLayer(pcbnew.F_Cu) or p.IsOnLayer(pcbnew.B_Cu)) and p.GetNumber()]
        g.setdefault(name, [[], P])
        g[name][0].append(r)
        if name not in shapes:
            q = []
            for p in P:
                a = p.GetFPRelativePosition()
                s = p.GetSize()
                rot = p.GetFPRelativeOrientation().AsDegrees()
                w, h = mm(s.x), mm(s.y)
                q.append(
                    [
                        p.GetNumber(),
                        round(mm(a.x), 3),
                        round(-mm(a.y) if fp.IsFlipped() else mm(a.y), 3),
                        round(w, 3),
                        round(h, 3),
                        round(rot),
                        round(mm(p.GetDrillSize().x), 2),
                        int(p.GetShape()),
                    ]
                )
            shapes[name] = q
    print('==', n)
    tot = 0
    for name, (refs, P) in g.items():
        best = (99, 99)
        for i, p in enumerate(P):
            for q in P[:i]:
                d = mm((p.GetPosition() - q.GetPosition()).EuclideanNorm())
                if d < best[0]:
                    best = (d, min(mm(p.GetSize().x), mm(p.GetSize().y), mm(q.GetSize().x), mm(q.GetSize().y)))
        th = sum(p.GetDrillSize().x > 0 for p in P)
        tot += len(P) * len(refs)
        print(
            f'{len(refs):3d} 個 x {len(P):2d} 箇所 (穴 {th})  最小の間隔 {best[0]:.2f}  端子の短い辺 {best[1]:.2f}  {name}  {" ".join(refs[:6])}{"…" if len(refs) > 6 else ""}'
        )
    print('  合計', tot)
    totals[n] = tot
(WORK / 'shapes.json').write_text(json.dumps(shapes))
(WORK / 'joints.json').write_text(json.dumps(totals))
