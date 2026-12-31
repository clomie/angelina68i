"""中央と接続用の基板を 1 枚の板に並べる。JLCPCB に部品の実装を頼むときに使う。KiCad 付属の Python で実行する。

panel       5 種類を全部並べる。全部の部品の実装を頼むときに使う
panel-fine  端子の間隔が 0.5 mm の部品が載る 3 種類だけを並べる。細かい部品だけの実装を頼むときに使う

板は枠と桟でつなぎ、それぞれの基板をミシン目の付いた短い橋で支える。
部品の番号は基板どうしで重なるため、基板ごとに 100 ずつずらす (主基板の J1 は J101、プラグ基板の J1 は J401)。
"""
import json
import math
import os

import pcbnew
from hands import ROOT
from make_pcb import APP, MM, poly, text, vec, write_project  # noqa: F401
from small import ORIGIN, THICKNESS

RAIL, BAR = 5, 3
CONTACT_RIGHT = 'C56314400'  # 右手側の接点基板に載せる 8 極の接点 (メス)。回路図の番号は中央側 (オス) のものである

# 名前、部品番号に足す数、板の上での原点、角度、橋の位置 (基板の座標での縁の点と、橋の向き)。
ALL = [
    ('click', 600, (44.85, 24.6), 0, [((-24, 7.4), (0, 1)), ((24, 7.4), (0, 1)), ((0, -17.6), (0, -1))]),
    ('centre', 100, (35.7, 40.35), 0, [((-14.7, 0.95), (0, -1)), ((10.4, 7), (1, 0)), ((10.4, 27), (1, 0)), ((-25.2, 30.2), (-1, 0))]),
    ('contact', 200, (67.9, 40.9), 0, [((-9, 5), (0, 1)), ((12.4, 2.6), (0, 1))]),
    ('contact', 300, (67.9, 62.7), 180, [((-9, 5), (0, 1)), ((12.4, 2.6), (0, 1))]),
    ('plug', 400, (60.9, 76), 0, [((-7.8, -3.3), (-1, 0)), ((-7.8, 3.3), (-1, 0))]),
    ('sensor', 500, (28.4, 84.85), 0, [((-9, 7.3), (0, 1)), ((9, 7.3), (0, 1)), ((17.7, -4), (1, 0))]),
]
UP = 32  # panel-fine では、上のクリック基板が無い分だけ全体を上へ詰める
# size は板の大きさ、bars は枠の内側に残す桟 (x0, y0, x1, y1)、note は接点基板の間の桟に書く文字の y である。
PANELS = {
    'panel': {'size': (89.7, 99.15), 'pieces': ALL, 'note': 51.1,
              'bars': [(1, 34, 88.7, 34 + BAR), (48.1, 35, 48.1 + BAR, 98.15), (49, 50.3, 88.7, 50.3 + BAR)]},
    'panel-fine': {'size': (89.7, 60.4), 'pieces': [(name, step, (at[0], at[1] - UP), angle, tabs) for name, step, at, angle, tabs in ALL if name in ('centre', 'contact', 'plug')],
                   'note': 51.1 - UP,
                   # 主基板の下と、プラグ基板の右の空きは、板がたわまないように抜かずに残す。
                   'bars': [(48.1, 1, 48.1 + BAR, 59.4), (49, 50.3 - UP, 88.7, 50.3 - UP + BAR), (1, 43.55, 49, 59.4), (69.9, 34.6, 88.7, 59.4)]},
}
TAB, BITE, PITCH = 4.4, 0.6, 0.9
# 穴の中心を縁から外へずらし、基板の銅との間を 0.25 mm 以上空ける。
BITE_OUT = 0.26


def box(x0, y0, x1, y1):
    return poly([(x0, y0), (x1, y0), (x1, y1), (x0, y1)])


def frame(w, h, bars):
    shape = box(0, 0, w, h)
    shape.BooleanSubtract(box(RAIL, RAIL, w - RAIL, h - RAIL))
    for bar in bars:
        shape.BooleanAdd(box(*bar))
    return shape


def turn(x, y, at, angle):
    a = math.radians(angle)
    return at[0] + x * math.cos(a) + y * math.sin(a), at[1] - x * math.sin(a) + y * math.cos(a)


def bridge(solid, start, way):
    """縁の点から枠か桟に届くまでの橋を返す。"""
    length = 0.5
    while not solid.Contains(vec(start[0] + way[0] * length, start[1] + way[1] * length)):
        length += 0.1
        assert length < 9, (start, way)
    side = (-way[1] * TAB / 2, way[0] * TAB / 2)
    near, far = -0.3, length + 0.5
    return poly([(start[0] + way[0] * d + side[0] * s, start[1] + way[1] * d + side[1] * s) for d, s in ((near, -1), (far, -1), (far, 1), (near, 1))])


def bites(board, start, way):
    fp = pcbnew.FOOTPRINT(board)
    fp.SetAttributes(pcbnew.FP_EXCLUDE_FROM_BOM | pcbnew.FP_EXCLUDE_FROM_POS_FILES | pcbnew.FP_BOARD_ONLY)
    fp.SetReference('')
    fp.SetPosition(vec(*start))
    board.Add(fp)
    for i in range(-2, 3):
        hole(fp, start[0] + way[0] * BITE_OUT - way[1] * PITCH * i, start[1] + way[1] * BITE_OUT + way[0] * PITCH * i, BITE)


def hole(fp, x, y, d):
    p = pcbnew.PAD(fp)
    p.SetAttribute(pcbnew.PAD_ATTRIB_NPTH)
    p.SetShape(pcbnew.PAD_SHAPE_CIRCLE)
    p.SetSize(pcbnew.VECTOR2I(MM(d), MM(d)))
    p.SetDrillSize(pcbnew.VECTOR2I(MM(d), MM(d)))
    p.SetLayerSet(pcbnew.PAD.UnplatedHoleMask())
    p.SetPosition(vec(x, y))
    fp.Add(p)


def marks(board, w, h):
    """実装機が板の位置を合わせるための穴と丸い銅を、枠に付ける。"""
    fp = pcbnew.FOOTPRINT(board)
    fp.SetAttributes(pcbnew.FP_EXCLUDE_FROM_BOM | pcbnew.FP_EXCLUDE_FROM_POS_FILES | pcbnew.FP_BOARD_ONLY)
    fp.SetReference('')
    board.Add(fp)
    for x, y in ((2.5, 2.5), (w - 2.5, 2.5), (2.5, h - 2.5), (w - 2.5, h - 2.5)):
        hole(fp, x, y, 2)
    for x, y in ((3.85, 12), (w - 3.85, 12), (3.85, h - 12)):
        p = pcbnew.PAD(fp)
        p.SetAttribute(pcbnew.PAD_ATTRIB_SMD)
        p.SetShape(pcbnew.PAD_SHAPE_CIRCLE)
        p.SetSize(pcbnew.VECTOR2I(MM(1), MM(1)))
        layers = pcbnew.LSET()
        for layer in (pcbnew.F_Cu, pcbnew.F_Mask):
            layers.AddLayer(layer)
        p.SetLayerSet(layers)
        p.SetLocalSolderMaskMargin(MM(0.5))
        p.SetPosition(vec(x, y))
        fp.Add(p)


def copy(panel, name, step, at, angle):
    """基板の部品・線・ベタ・文字を板へ写し、外形を返す。ネットの名前には、基板ごとの番号を付ける。"""
    source = pcbnew.LoadBoard(os.path.join(ROOT, name, name + '.kicad_pcb'))
    nets = {}
    for net in source.GetNetInfo().NetsByName().values():
        if net.GetNetname():
            nets[net.GetNetname()] = pcbnew.NETINFO_ITEM(panel, f'{step}:{net.GetNetname()}')
            panel.Add(nets[net.GetNetname()])
    shift, pivot = vec(at[0] - ORIGIN[0], at[1] - ORIGIN[1]), vec(*at)
    outline = pcbnew.SHAPE_POLY_SET()
    source.GetBoardPolygonOutlines(outline, False)

    def put(item):
        item.Move(shift)
        item.Rotate(pivot, pcbnew.EDA_ANGLE(angle, pcbnew.DEGREES_T))
        panel.Add(item)

    for fp in source.GetFootprints():
        new = pcbnew.FOOTPRINT(fp)
        put(new)
        # センサーの部品には基板の穴の輪郭が入っている。外形としてまとめて描くため、ここでは取り除く。
        for g in [g for g in new.GraphicalItems() if g.GetLayer() == pcbnew.Edge_Cuts]:
            new.Remove(g)
        ref = new.GetReference()
        head = ref.rstrip('0123456789')
        new.SetReference(f'{head}{int(ref[len(head):]) + step}')
        if name == 'contact' and step == 300 and ref == 'J1':
            new.SetField('LCSC', CONTACT_RIGHT)
            new.GetField('LCSC').SetVisible(False)
        for p in new.Pads():
            if p.GetNetname():
                p.SetNet(nets[p.GetNetname()])
    for t in source.GetTracks():
        if t.Type() == pcbnew.PCB_VIA_T:
            new = pcbnew.PCB_VIA(t)
        else:
            new = pcbnew.PCB_TRACK(panel)
            new.SetStart(t.GetStart())
            new.SetEnd(t.GetEnd())
            new.SetWidth(t.GetWidth())
            new.SetLayer(t.GetLayer())
        put(new)
        new.SetNet(nets[t.GetNetname()])
    for z in source.Zones():
        # 塗り直すと、橋の所で銅が縁まで広がる。元の基板で塗った形のまま写す。
        new = pcbnew.ZONE(z)
        put(new)
        new.SetNet(nets[z.GetNetname()])
    for d in source.GetDrawings():
        if d.Type() == pcbnew.PCB_TEXT_T:
            put(pcbnew.PCB_TEXT(d))
    outline.Move(shift)
    outline.Rotate(pcbnew.EDA_ANGLE(angle, pcbnew.DEGREES_T), pivot)
    return outline


def relax(target):
    """板にまとめたときだけ当てはまらない設計ルールを緩める。"""
    path = os.path.join(ROOT, target, target + '.kicad_pro')
    data = json.load(open(path))
    settings = data['board']['design_settings']
    # 橋の付け根を丸める計算の誤差で、元の基板で 0.3 mm あった銅と縁の間が 0.001 mm ほど縮む。
    settings['rules']['min_copper_edge_clearance'] = 0.29
    # プラグ基板の縁のミシン目は、コネクターの占有範囲に掛かる。本体には当たらない。
    settings['rule_severities']['npth_inside_courtyard'] = 'ignore'
    # センサーの部品から穴の輪郭を取り除いたため、ライブラリの形とは一致しない。
    settings['rule_severities']['lib_footprint_mismatch'] = 'ignore'
    json.dump(data, open(path, 'w'), ensure_ascii=False, indent=2)


def build(target, spec):
    w, h = spec['size']
    folder = os.path.join(ROOT, target)
    os.makedirs(folder, exist_ok=True)
    with open(os.path.join(folder, 'fp-lib-table'), 'w') as f:
        f.write('(fp_lib_table\n  (version 7)\n  (lib (name "portable")(type "KiCad")(uri "${KIPRJMOD}/../lib/portable.pretty")(options "")(descr ""))\n)\n')
    write_project(target, small=True)
    panel = pcbnew.BOARD()
    panel.SetFileName(os.path.join(folder, target + '.kicad_pcb'))
    panel.GetDesignSettings().SetBoardThickness(MM(THICKNESS))
    solid = frame(w, h, spec['bars'])
    whole, pieces, bridges = pcbnew.SHAPE_POLY_SET(solid), [], pcbnew.SHAPE_POLY_SET()
    for name, step, at, angle, tabs in spec['pieces']:
        outline = copy(panel, name, step, at, angle)
        pieces.append((name, outline))
        whole.BooleanAdd(outline)
        for edge, way in tabs:
            start, tip = turn(*edge, at, angle), turn(edge[0] + way[0], edge[1] + way[1], at, angle)
            way = (round(tip[0] - start[0]), round(tip[1] - start[1]))
            link = bridge(solid, start, way)
            whole.BooleanAdd(link)
            bridges.BooleanAdd(link)
            bites(panel, start, way)
    # 橋の付け根を、直径 2 mm の刃で削れる丸みにする。
    whole.Inflate(MM(0.95), pcbnew.CORNER_STRATEGY_ROUND_ALL_CORNERS, MM(0.005))
    whole.Deflate(MM(0.95), pcbnew.CORNER_STRATEGY_ROUND_ALL_CORNERS, MM(0.005))
    whole.Simplify()
    assert whole.OutlineCount() == 1, whole.OutlineCount()
    # 橋を付け根の丸みごと取り除いたときに、基板が枠からも他の基板からも離れることを確かめる。
    bridges.Inflate(MM(1), pcbnew.CORNER_STRATEGY_ALLOW_ACUTE_CORNERS, MM(0.005))
    apart = pcbnew.SHAPE_POLY_SET(whole)
    apart.BooleanSubtract(bridges)
    for i in range(apart.OutlineCount()):
        touching = []
        for name, outline in pieces + [('frame', solid)]:
            shared = pcbnew.SHAPE_POLY_SET()
            shared.AddOutline(apart.Outline(i))
            for k in range(apart.HoleCount(i)):
                shared.AddHole(apart.Hole(i, k))
            shared.BooleanIntersection(outline)
            if shared.Area() / 1e12 > 1:
                touching.append(name)
        assert len(touching) == 1, touching
    for name, outline in pieces:
        rest = pcbnew.SHAPE_POLY_SET(outline)
        rest.BooleanSubtract(whole)
        assert rest.Area() / 1e12 < 0.01, (name, rest.Area() / 1e12)
    for chain in [whole.Outline(0)] + [whole.Hole(0, i) for i in range(whole.HoleCount(0))]:
        corners = [pcbnew.VECTOR2I(chain.CPoint(i)) for i in range(chain.PointCount())]
        corners = [p for i, p in enumerate(corners) if (p - corners[i - 1]).EuclideanNorm() > MM(0.002)]
        for i, corner in enumerate(corners):
            s = pcbnew.PCB_SHAPE(panel, pcbnew.SHAPE_T_SEGMENT)
            s.SetStart(corners[i - 1])
            s.SetEnd(corner)
            s.SetLayer(pcbnew.Edge_Cuts)
            s.SetWidth(MM(0.1))
            panel.Add(s)
    marks(panel, w, h)
    text(panel, 'angelina68i portable rev 0.1', w / 2, 2.5, pcbnew.F_SilkS, 1.2)
    text(panel, 'UP: centre side (male)', 67.9, spec['note'], pcbnew.F_SilkS, 0.8)
    text(panel, 'DOWN: right side (female)', 67.9, spec['note'] + 1.4, pcbnew.F_SilkS, 0.8)
    pcbnew.SaveBoard(panel.GetFileName(), panel, True)
    write_project(target, small=True)
    relax(target)
    with open(os.path.join(ROOT, 'centre', 'centre.kicad_dru'), encoding='utf-8') as f, open(os.path.join(folder, target + '.kicad_dru'), 'w', encoding='utf-8') as g:
        g.write(f.read().replace('J1', 'J101'))
    print(f'{target}: 板 {w} x {h} mm、切り抜き {whole.HoleCount(0)} か所、部品 {sum(1 for f in panel.GetFootprints() if f.GetReference())} 個')


def main():
    for target, spec in PANELS.items():
        build(target, spec)


if __name__ == '__main__':
    main()
