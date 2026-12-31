"""プラグ基板 2 枚、口の基板 2 枚、センサー基板 1 枚を、1 枚の板に並べる。JLCPCB に部品の実装を頼むときに使う。KiCad 付属の Python で実行する。

板は枠と桟でつなぎ、それぞれの基板をミシン目の付いた短い橋で支える。
部品の番号は基板どうしで重なるため、基板ごとに 100 ずつずらす (プラグ基板の J1 は J101 と J201、口の基板の J1 は J301 と J401、センサー基板の U1 は U501)。
"""
import json
import math
import os

import pcbnew
from hands import ROOT
from make_pcb import APP, MM, poly, text, vec, write_project  # noqa: F401
from small import ORIGIN, THICKNESS

RAIL = 5
SIZE = (88, 57)  # 板の大きさ
# 名前、部品番号に足す数、板の上での原点、角度、橋の位置 (基板の座標での縁の点と、橋の向き)。
PIECES = [
    ('plug', 100, (16.7, 17.4), 0, [((-8.7, -3.3), (-1, 0)), ((-8.7, 3.3), (-1, 0))]),
    ('plug', 200, (16.7, 39.6), 0, [((-8.7, -3.3), (-1, 0)), ((-8.7, 3.3), (-1, 0))]),
    ('port', 300, (36.7, 30.3), 0, [((5.1, -12.2), (1, 0)), ((5.1, 6), (1, 0))]),
    ('port', 400, (56.3, 26.7), 180, [((5.1, -12.2), (1, 0)), ((5.1, 6), (1, 0))]),
    ('sensor', 500, (72.6, 27.95), 90, [((-18.8, -4), (-1, 0)), ((-18.8, 3), (-1, 0)), ((17.7, -4), (1, 0)), ((17.7, 3), (1, 0))]),
]
# 枠の内側に残す桟 (x0, y0, x1, y1)。両側の橋を切り取っても 1 本につながったまま残る幅にする。
BARS = [(44.8, 1, 48.2, 56)]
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
    shape = pcbnew.SHAPE_POLY_SET()
    source.GetBoardPolygonOutlines(shape, False)
    # センサーを落とし込む四角い穴は、フットプリントの線が描く。ここでは外側の線だけを使う。
    outline = pcbnew.SHAPE_POLY_SET()
    outline.AddOutline(shape.Outline(0))

    def put(item):
        item.Move(shift)
        item.Rotate(pivot, pcbnew.EDA_ANGLE(angle, pcbnew.DEGREES_T))
        panel.Add(item)

    for fp in source.GetFootprints():
        new = pcbnew.FOOTPRINT(fp)
        put(new)
        ref = new.GetReference()
        head = ref.rstrip('0123456789')
        new.SetReference(f'{head}{int(ref[len(head):]) + step}')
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
        if not z.GetIsRuleArea():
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
    # プラグ基板と口の基板の縁のミシン目は、電線の穴とコネクターの占有範囲に掛かる。本体には当たらない。
    settings['rule_severities']['npth_inside_courtyard'] = 'ignore'
    json.dump(data, open(path, 'w'), ensure_ascii=False, indent=2)


def build(target):
    w, h = SIZE
    folder = os.path.join(ROOT, target)
    os.makedirs(folder, exist_ok=True)
    with open(os.path.join(folder, 'fp-lib-table'), 'w') as f:
        f.write('(fp_lib_table\n  (version 7)\n  (lib (name "portable")(type "KiCad")(uri "${KIPRJMOD}/../lib/portable.pretty")(options "")(descr ""))\n)\n')
    write_project(target, small=True)
    panel = pcbnew.BOARD()
    panel.SetFileName(os.path.join(folder, target + '.kicad_pcb'))
    panel.GetDesignSettings().SetBoardThickness(MM(THICKNESS))
    solid = frame(w, h, BARS)
    whole, pieces, bridges = pcbnew.SHAPE_POLY_SET(solid), [], pcbnew.SHAPE_POLY_SET()
    for name, step, at, angle, tabs in PIECES:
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
    text(panel, 'angelina68i portable rev 0.2', w / 2, 2.5, pcbnew.F_SilkS, 1.2)
    pcbnew.SaveBoard(panel.GetFileName(), panel, True)
    write_project(target, small=True)
    relax(target)
    print(f'{target}: 板 {w} x {h} mm、切り抜き {whole.HoleCount(0)} か所、部品 {sum(1 for f in panel.GetFootprints() if f.GetReference())} 個')


if __name__ == '__main__':
    build('panel')
