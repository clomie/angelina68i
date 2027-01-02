"""小さな基板を、FFC・左右の基板・ケースと組み合わせたときの信号の対応・部品の位置・穴の周りを調べる。KiCad 付属の Python で実行する。

KiCad の設計チェックは基板を 1 枚ずつ調べるため、基板の間の取り違えを見つけられない。
このスクリプトは、できた基板から端子の位置とネット名を読み、ケースの座標に直して比べる。
"""
import math
import os
import sys

import kicad

APP = kicad.start()

import pcbnew  # noqa: E402

import hands  # noqa: E402
from checks import under_module  # noqa: E402
from hands import ROOT, dims  # noqa: E402
from small import BOARDS, CASE, LATCH, ORIGIN, THICKNESS  # noqa: E402
from xiao import XIAO  # noqa: E402

MIN_WEB = 0.6
MOUTH = (0, 2.7)  # 中央の後ろの面を向く、モジュールの USB-C の口の先端 (x と y)
# FFC。主基板のコネクター、相手の基板と、そのコネクター、ケースの中での置き方、長さ。
CABLES = [('J1', 'sensor', 'J1', 'sensor', 76), ('J2', 'link', 'J2', 'link@right', 30), ('J3', 'link', 'J3', 'link@left', 30), ('J4', 'click', 'J1', 'click', 76)]
INSIDE = 3.7  # ケーブルがコネクターに入る深さ (閉じたふたの先から)。図面から読んだ見込みの値である
SLOT = 0.95  # 基板の面から、コネクターの中のケーブルの中心まで

failed = []


def check(ok, message):
    if not ok:
        failed.append(message)


def load(name):
    return pcbnew.LoadBoard(os.path.join(ROOT, name, name + '.kicad_pcb'))


def pins(board, ref):
    """端子番号ごとのネット名を返す。つないでいない端子は None にする。固定用の端子は除く。"""
    named = {p.GetNumber(): p.GetNetname().lstrip('/') for p in board.FindFootprintByReference(ref).Pads()}
    return {n: None if net.startswith('unconnected') else net for n, net in named.items() if n.isdigit()}


def small(name):
    return lambda x, y: CASE[name](x - ORIGIN[0], y - ORIGIN[1])


def hand(x, y):
    return x - hands.ORIGIN[0], hands.ORIGIN[1] - y, dims.pcb_z


def body(board, ref, to_case):
    """部品の本体の範囲を、ケースの座標で (x の最小, x の最大, y の最小, y の最大) と返す。"""
    fp = board.FindFootprintByReference(ref)
    lines = [g for g in fp.GraphicalItems() if g.GetLayer() in (pcbnew.F_Fab, pcbnew.B_Fab) and g.Type() == pcbnew.PCB_SHAPE_T]
    ends = [to_case(pcbnew.ToMM(p.x), pcbnew.ToMM(p.y)) for g in lines for p in (g.GetStart(), g.GetEnd())]
    return min(e[0] for e in ends), max(e[0] for e in ends), min(e[1] for e in ends), max(e[1] for e in ends)


def near(got, want, what):
    check(abs(got - want) < 0.05, f'{what}: {got:.3f} (期待は {want:.3f})')


def named(board, ref):
    """端子の名前ごとのネット名を返す。"""
    return {p.GetNumber(): p.GetNetname().lstrip('/') for p in board.FindFootprintByReference(ref).Pads() if p.GetNumber()}


def minus(a, b):
    return tuple(p - q for p, q in zip(a, b))


def cross(a, b):
    return tuple(a[i - 2] * b[i - 1] - a[i - 1] * b[i - 2] for i in range(3))


def socket(board, ref, case):
    """FFC のコネクターの、端子の (ケースの座標, ネット) を x の順に並べた物と、ケーブルが出る点・出る向き・接点が当たる面の向きを返す。"""
    fp = board.FindFootprintByReference(ref)
    # 主基板では部品が裏に付くので、裏の面の高さに直す。
    drop = (0, 0, -THICKNESS) if fp.IsFlipped() else (0, 0, 0)

    def put(x, y):
        return tuple(p + q for p, q in zip(small(case)(x, y), drop))
    at = {p.GetNumber(): put(pcbnew.ToMM(p.GetPosition().x), pcbnew.ToMM(p.GetPosition().y)) for p in fp.Pads() if p.GetNumber() != 'MP'}
    nets = named(board, ref)
    origin, u, v = put(*ORIGIN), put(ORIGIN[0] + 1, ORIGIN[1]), put(ORIGIN[0], ORIGIN[1] + 1)
    # 基板の上から見て、右 x 下 の外積は、ケースの座標では基板の中へ向く。裏に付けた部品の外側は、その逆になる。
    inward = cross(minus(u, origin), minus(v, origin))
    if fp.IsFlipped():
        front = inward
    else:
        front = tuple(-c for c in inward)
    # フットプリントの原点から、端子と反対の向きにふたがある。
    o = put(pcbnew.ToMM(fp.GetPosition().x), pcbnew.ToMM(fp.GetPosition().y))
    row = tuple(sum(c) / 6 for c in zip(*at.values()))
    way = minus(o, row)
    size = math.hypot(*way)
    way = tuple(c / size for c in way)
    mouth = tuple(c + w * LATCH + f * SLOT for c, w, f in zip(o, way, front))
    return sorted((at[n], nets[n]) for n in at), mouth, way, tuple(-c for c in front)


def cables(centre, link):
    """FFC の両端で、心線の並び・接点の面・長さが合うかを、端子の位置から調べる。ケーブルは折り返さず、横にも曲げない。"""
    for ref, name, other, case, length in CABLES:
        mine, mouth, way, touch = socket(centre, ref, 'centre')
        theirs, mouth2, way2, touch2 = socket(link if name == 'link' else load(name), other, case)
        side = {'link@right': '_R', 'link@left': '_L'}.get(case, '')
        for (a, net), (b, net2) in zip(mine, theirs):
            check(abs(a[0] - b[0]) < 0.01, f'centre {ref} と {name} {other} の心線が、横に {a[0] - b[0]:.2f} mm ずれている')
            check(net == net2 or side and net == net2 + side, f'centre {ref} の {net} が、{name} {other} の {net2} につながる')
        # 進む向きと接点の面の外積は、ケーブルを前後と上下にだけ曲げる間は変わらない。両端で同じなら、接点が同じ面にあるケーブル (A タイプ) で合う。
        a, b = cross(way, touch), cross(tuple(-c for c in way2), touch2)
        check(sum(p * q for p, q in zip(a, b)) > 0.99, f'centre {ref} と {name} {other} で、接点の面が逆である')
        spare = length - 2 * INSIDE - math.dist(mouth, mouth2)
        check(1.5 < spare < 9, f'{name} の FFC の余りが {spare:.1f} mm である')
        print(f'centre {ref} – {name} {other}: 長さ {length} mm、直線より {spare:.1f} mm 長い、' + '、'.join(net for _, net in mine))


def leads():
    """ケーブルでつなぐ端子と、中央の主基板の回路を調べる。"""
    centre, link = load('centre'), load('link')
    cables(centre, link)
    module = pins(centre, 'U1')
    check((module[str(XIAO['D10'])], module[str(XIAO['D0'])]) == ('SENSE_R', 'SENSE_L'), '割り込みの線が、左右で分かれていない')
    # 左右の電源は、Q3 を通ってだけ出る。ソースが 3.3 V の側に無いと、Q3 の中のダイオードを通って、切っても電源が届く。
    check(pins(centre, 'Q3') == {'1': 'HANDS_OFF', '2': '3V3', '3': '3V3_HANDS'}, '左右の電源が Q3 を通っていないか、Q3 の向きが逆である')
    check(module[str(XIAO['D7'])] == 'HANDS_OFF' and set(pins(centre, 'R3').values()) == {'HANDS_OFF', 'GND'}, 'D7 が Q3 を切れないか、何も出していないときに Q3 が入らない')
    # 外に出るピンの 3.3 V と割り込みの線は、短絡の電流を抑える抵抗を通る。
    for side, feed, pull in (('R', 'R6', 'R7'), ('L', 'R8', 'R9')):
        for ref, ends in ((feed, {'3V3_HANDS', f'VOUT_{side}'}), (pull, {f'SENSE_{side}', f'INT_{side}'})):
            check(set(pins(centre, ref).values()) == ends, f'主基板の {ref} が {ends} をつないでいない')
    for ref, ends in (('R4', {'SDA', '3V3_HANDS'}), ('R5', {'SCL', '3V3_HANDS'})):
        check(set(pins(centre, ref).values()) == ends, f'主基板の {ref} が {ends} をつないでいない')

    # 電池は Q1 を通ってだけモジュールに届く。Q1 は、電源スイッチか USB の 5 V で入る。
    # Q1 の中のダイオードは、ドレインからソースへ電流を通す。ソースが電池の側に無いと、切っていても電池が減る。
    check(module[str(XIAO['BAT+'])] == 'BATT' and pins(centre, 'Q1') == {'1': 'PWR_GATE', '2': 'CELL', '3': 'BATT'}, '電池が Q1 を通っていないか、Q1 の向きが逆である')
    check(set(pins(centre, 'SW1').values()) == {'PWR_GATE', 'GND', None}, '電源スイッチが、Q1 のゲートを GND につないでいない')
    check(module[str(XIAO['VBUS'])] == 'VBUS' and pins(centre, 'Q2') == {'1': 'VBUS', '2': 'GND', '3': 'PWR_GATE'}, 'USB につないだときに、Q2 が Q1 を入れない')
    check(set(pins(centre, 'R1').values()) == {'CELL', 'PWR_GATE'} and set(pins(centre, 'R2').values()) == {'VBUS', 'GND'}, 'ゲートの抵抗の接続が違う')


def spots(board, ref, to_case):
    """端子番号ごとの (ケースの座標, ネット) を返す。"""
    return {p.GetNumber(): (to_case(pcbnew.ToMM(p.GetPosition().x), pcbnew.ToMM(p.GetPosition().y)), p.GetNetname().lstrip('/'))
            for p in board.FindFootprintByReference(ref).Pads() if p.GetNumber()}


def faces_down(board, ref, case):
    """部品を付けた面が、ケースの中で下を向くか。"""
    origin, u, v = (small(case)(*p) for p in (ORIGIN, (ORIGIN[0] + 1, ORIGIN[1]), (ORIGIN[0], ORIGIN[1] + 1)))
    front = -cross(minus(u, origin), minus(v, origin))[2]
    return (front < 0) != board.FindFootprintByReference(ref).IsFlipped()


def outline(board, to_case):
    """基板の外形を、ケースの座標の多角形で返す。"""
    shape, out = pcbnew.SHAPE_POLY_SET(), pcbnew.SHAPE_POLY_SET()
    board.GetBoardPolygonOutlines(shape, False)
    out.NewOutline()
    chain = shape.Outline(0)
    for i in range(chain.PointCount()):
        x, y = to_case(pcbnew.ToMM(chain.CPoint(i).x), pcbnew.ToMM(chain.CPoint(i).y))[:2]
        out.Append(pcbnew.FromMM(x), pcbnew.FromMM(y))
    return out


def joints():
    """左右と中央の接点が向き合うか、口の基板が左右の基板と重なるかを調べる。"""
    link, port = load('link'), load('port')
    for name, side in (('right', 1), ('left', -1)):
        here, there = 'link@' + name, 'port@' + name
        # 接点。磁石は、両方の足を上に向けたときだけ引き合う。どちらかが裏返ると、反発する。
        check(faces_down(link, 'J1', here) and faces_down(port, 'J1', there), f'{name} の接点の足が、上を向いていない')
        pin, hole = spots(link, 'J1', small(here)), spots(port, 'J1', small(there))
        for n, (at, net) in pin.items():
            other, far = min(((q, m) for q, m in hole.values()), key=lambda h: abs(h[0][1] - at[1]))
            check(abs(other[1] - at[1]) < 0.01 and abs(other[2] - at[2]) < 0.01, f'{name} の接点の {n} 番 ({net}) と、向かいの {far} の位置がずれている')
            check(net == far or (net, far) == ('VOUT', 'VDD'), f'{name} の接点の {n} 番 ({net}) が、{far} に当たる')
        p, h = body(link, 'J1', small(here)), body(port, 'J1', small(there))
        near(max(side * v for v in p[:2]), dims.centre_x, f'{name} の中央の接点の面の x')
        near(min(side * v for v in h[:2]), dims.joint_x + dims.port_recess, f'{name} の左右の接点の面の x')
        # 口の基板と左右の基板は、同じ名前のピンヘッダーでつなぐ。
        board = load(name)
        for ref in hands.LINKS:
            a, b = spots(board, ref, hand), spots(port, ref, small(there))
            for n in a:
                check(math.dist(a[n][0][:2], b[n][0][:2]) < 0.01 and a[n][1] == b[n][1], f'{name} の {ref} の {n} 番 {a[n]} が、口の基板の {b[n]} と合わない')
        # 接点の足とはんだは、左右の基板の切り欠きに入る。
        edge, plate = outline(board, hand), outline(port, small(there))
        for n, (at, _) in hole.items():
            spot = pcbnew.VECTOR2I(pcbnew.FromMM(at[0]), pcbnew.FromMM(at[1]))
            check(not edge.Contains(spot) and edge.Outline(0).Distance(spot) > pcbnew.FromMM(1.15), f'{name} の接点の足 {n} 番が、左右の基板に近い')
        # 口の基板の下になる所に、裏に付ける部品や、足の出る穴が無い。
        for fp in board.GetFootprints():
            if fp.GetReference() in hands.LINKS:
                continue
            marks = [g.GetBoundingBox() for g in fp.GraphicalItems() if g.GetLayer() == pcbnew.B_CrtYd] + [p.GetBoundingBox() for p in fp.Pads() if p.IsOnLayer(pcbnew.B_Cu)]
            for box in marks:
                ends = [hand(pcbnew.ToMM(x), pcbnew.ToMM(y)) for x in (box.GetLeft(), box.GetRight()) for y in (box.GetTop(), box.GetBottom())]
                xs, ys = sorted(e[0] for e in ends), sorted(e[1] for e in ends)
                part = pcbnew.SHAPE_POLY_SET()
                part.NewOutline()
                for x, y in ((xs[0], ys[0]), (xs[-1], ys[0]), (xs[-1], ys[-1]), (xs[0], ys[-1])):
                    part.Append(pcbnew.FromMM(x), pcbnew.FromMM(y))
                part.BooleanIntersection(plate)
                check(part.Area() == 0, f'{name} の {fp.GetReference()} が、口の基板に当たる')
        print(f'{name}: 接点の面どうしの間は {min(side * v for v in h[:2]) - max(side * v for v in p[:2]):.2f} mm')
    check(set(pins(port, 'R1').values()) == {'VDD', 'GND'}, '口の基板の R1 が、残った電気を抜かない')


def fits():
    """差し込み口・つまみ・ボタンの位置を、ケースの穴に合わせて決めた値と比べる。"""
    centre = load('centre')
    x0, x1, _, y1 = body(centre, 'U1', small('centre'))
    near((x0 + x1) / 2, MOUTH[0], '後ろの USB-C の口の中心の x')
    near(y1, MOUTH[1], '後ろの USB-C の口の先端の y')
    near(body(centre, 'SW1', small('centre'))[3], dims.switch_y + 5.15, '電源のつまみの先端の y')
    near(body(centre, 'SW2', small('centre'))[3], dims.main_reset_y + 3.15, 'リセットボタンの先端の y')
    # つまみを右へ寄せると、電源が入る。
    fp = centre.FindFootprintByReference('SW1')
    live = [p.GetPosition().x for p in fp.Pads() if p.GetNetname().lstrip('/') == 'GND']
    check(len(live) == 1 and live[0] > fp.GetPosition().x, '電源スイッチの向きが逆である')
    failed.extend(f'centre {m}' for m in under_module(centre, 'U1'))


def lands():
    """手はんだのために伸ばした端子が、はんだペーストを塗る範囲を残らず覆っていることを調べる。"""
    for name in list(BOARDS) + ['right', 'left']:
        for fp in load(name).GetFootprints():
            for copper, paste in ((pcbnew.F_Cu, pcbnew.F_Paste), (pcbnew.B_Cu, pcbnew.B_Paste)):
                metal = pcbnew.SHAPE_POLY_SET()
                for p in fp.Pads():
                    if p.IsOnLayer(copper):
                        p.TransformShapeToPolygon(metal, copper, 0, pcbnew.FromMM(0.002), pcbnew.ERROR_OUTSIDE)
                for p in fp.Pads():
                    if p.IsOnLayer(paste) and not p.IsOnLayer(copper):
                        left = pcbnew.SHAPE_POLY_SET()
                        p.TransformShapeToPolygon(left, paste, 0, pcbnew.FromMM(0.002), pcbnew.ERROR_INSIDE)
                        left.BooleanSubtract(metal)
                        check(left.Area() / 1e12 < 0.002, f'{name} {fp.GetReference()} で、ペーストが端子の外に {left.Area() / 1e12:.3f} mm2 出ている')


def holes():
    """穴と基板の縁 (中の四角い穴も含む) の間に残る材料を調べる。"""
    for name in BOARDS:
        board = load(name)
        check(abs(pcbnew.ToMM(board.GetDesignSettings().GetBoardThickness()) - THICKNESS) < 0.001, f'{name} の厚さが {THICKNESS} mm ではない')
        outline = pcbnew.SHAPE_POLY_SET()
        board.GetBoardPolygonOutlines(outline, False)
        chains = [outline.Outline(0)] + [outline.Hole(0, i) for i in range(outline.HoleCount(0))]
        edges = [c.CSegment(i) for c in chains for i in range(c.SegmentCount())]
        least = (math.inf, '')
        for fp in board.GetFootprints():
            for p in fp.Pads():
                if p.GetDrillSize().x:
                    # 長穴は、中心を通る線分に半径を足した形として扱う。
                    slot, r = p.GetEffectiveHoleShape().GetSeg(), min(p.GetDrillSize().x, p.GetDrillSize().y) / 2
                    least = min(least, (pcbnew.ToMM(min(slot.Distance(e) for e in edges) - r), f'{fp.GetReference()} {p.GetNumber()}'))
        if least[1]:
            print(f'{name}: 穴と縁の間は最小 {least[0]:.2f} mm ({least[1]})')
            check(least[0] >= MIN_WEB, f'{name} {least[1]} の穴と縁の間が {least[0]:.2f} mm しか無い')
        for z in [z for z in board.Zones() if not z.GetIsRuleArea()]:
            print(f'{name} {board.GetLayerName(z.GetFirstLayer())} の GND のベタは、基板の {z.GetFilledArea() / outline.Area():.0%} を覆っている')


leads()
joints()
fits()
lands()
holes()
print(f'小さな基板の不一致 {len(failed)} 件')
print('\n'.join(failed))
sys.exit(bool(failed))
