"""小さな基板を、左右の基板やケースと組み合わせたときの信号の対応・ケーブルの向き・穴の周りを調べる。KiCad 付属の Python で実行する。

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
from hands import ROOT  # noqa: E402
from small import BOARDS, CASE, CONTACT, LINK, ORIGIN, THICKNESS  # noqa: E402

MIN_WEB = 0.6
# 0.5 mm 間隔の FFC は、両端のコネクターが幅の方向にずれると斜めに入る。ずれの上限を 1 mm とする。
MAX_SHIFT = 1.0
RIGHT_TOP = 6.4  # 右手の基板の上面の高さ
MOUTH = (0, 2.7)  # 中央の USB-C の口の先端 (x と y)

failed = []


def check(ok, message):
    if not ok:
        failed.append(message)


def load(name):
    return pcbnew.LoadBoard(os.path.join(ROOT, name, name + '.kicad_pcb'))


def pads(board, ref, to_case):
    """端子番号ごとの (ケースの座標, ネット名) と、固定用の端子の座標を返す。"""
    signal, fixed = {}, []
    for p in board.FindFootprintByReference(ref).Pads():
        if not p.GetNumber():  # はんだペーストだけの範囲
            continue
        at = to_case(pcbnew.ToMM(p.GetPosition().x), pcbnew.ToMM(p.GetPosition().y))
        if p.GetNumber() == 'MP':
            fixed.append(at)
        else:
            signal[int(p.GetNumber())] = (at, p.GetNetname().lstrip('/'))
    return signal, fixed


def small(name):
    return lambda x, y: CASE[name](x - ORIGIN[0], y - ORIGIN[1])


def right(x, y):
    return x - hands.ORIGIN[0], hands.ORIGIN[1] - y, RIGHT_TOP - 1.6


def minus(a, b):
    return tuple(u - v for u, v in zip(a, b))


def unit(v):
    n = math.sqrt(sum(u * u for u in v))
    return tuple(u / n for u in v)


def cross(a, b):
    return a[1] * b[2] - a[2] * b[1], a[2] * b[0] - a[0] * b[2], a[0] * b[1] - a[1] * b[0]


def dot(a, b):
    return sum(u * v for u, v in zip(a, b))


def mean(points):
    return tuple(sum(p[i] for p in points) / len(points) for i in range(3))


def by_y(signal):
    return sorted(signal, key=lambda n: signal[n][0][1])


class Ffc:
    """FFC コネクター。face は部品面の向き、contacts は接点の位置 (lower は基板の側、both は両方) である。"""

    def __init__(self, name, board, ref, to_case, face, contacts):
        self.name = name
        self.signal, fixed = pads(board, ref, to_case)
        middle = mean([at for at, _ in self.signal.values()])
        self.leaves = unit(minus(mean(fixed), middle))  # ケーブルがコネクターから出ていく向き
        self.y = middle[1]
        self.bare = {'lower': [tuple(-v for v in face)], 'both': [face, tuple(-v for v in face)]}[contacts]


def cable(a, b):
    """幅の向き (y) を保って折り曲げたケーブルの、端子の対応と、導体が出る面が両端で同じかを返す。"""
    check(abs(a.leaves[1]) < 0.01 and abs(b.leaves[1]) < 0.01, f'{a.name} と {b.name}: ケーブルが幅の方向に出ている')
    check(abs(a.y - b.y) <= MAX_SHIFT, f'{a.name} と {b.name}: 幅の方向に {abs(a.y - b.y):.2f} mm ずれている')
    arrives = tuple(-v for v in b.leaves)
    axis = (0, 1, 0)
    c, s = dot(a.leaves, arrives), dot(cross(a.leaves, arrives), axis)

    def turn(v):
        w, k = cross(axis, v), dot(axis, v)
        return tuple(c * v[i] + s * w[i] + (1 - c) * k * axis[i] for i in range(3))

    kinds = {'同面' if dot(turn(p), q) > 0 else '反対面' for p in a.bare for q in b.bare}
    print(f'{a.name} – {b.name}: {" か ".join(sorted(kinds))}の FFC、幅の方向のずれ {abs(a.y - b.y):.2f} mm')
    return dict(zip(by_y(a.signal), by_y(b.signal))), kinds


def chain():
    """右手の J1 から、2 枚の接点基板を通って中央の J3 まで、8 本の信号をたどる。"""
    contact, centre, hand = load('contact'), load('centre'), load('right')
    at_right = Ffc('右手の J1', hand, 'J1', right, (0, 0, -1), 'lower')
    fem = Ffc('右手側の接点基板', contact, 'J2', small('contact@right'), (-1, 0, 0), 'lower')
    mal = Ffc('中央側の接点基板', contact, 'J2', small('contact@centre'), (1, 0, 0), 'lower')
    at_centre = Ffc('中央の J3', centre, 'J3', small('centre'), (0, 0, 1), 'both')
    first, kind1 = cable(at_right, fem)
    last, kind2 = cable(mal, at_centre)
    check('同面' in kind1 and '同面' in kind2, '2 本の FFC を同じ種類 (同面) でそろえられない')
    pins_r, _ = pads(contact, 'J1', small('contact@right'))
    pins_c, _ = pads(contact, 'J1', small('contact@centre'))
    seen = []
    for start, (_, net) in at_right.signal.items():
        wire = fem.signal[first[start]][1]
        pin = [n for n, (_, w) in pins_r.items() if w == wire][0]
        touch = min(pins_c, key=lambda n: math.dist(pins_c[n][0][1:], pins_r[pin][0][1:]))
        gap = math.dist(pins_c[touch][0][1:], pins_r[pin][0][1:])
        check(gap < 0.01, f'接点 {pin} と {touch} が {gap:.2f} mm ずれている')
        end = last[[n for n, (_, w) in mal.signal.items() if w == pins_c[touch][1]][0]]
        got = at_centre.signal[end][1]
        check(got == net, f'右手の {net} が、中央の {got} につながっている')
        seen.append(net)
        print(f'  {net:8} 右手 J1-{start} → 右手側の接点 {pin} → 中央側の接点 {touch} → 中央 J3-{end} {got}')
    check(sorted(seen) == sorted(LINK), f'信号の過不足: {seen}')


def leads():
    """市販の 1 対 1 のケーブルでつなぐコネクターの、端子番号ごとのネットを比べる。"""
    centre = load('centre')
    for ref, other, name in (('J4', 'J1', 'sensor'), ('J5', 'J1', 'click'), ('J6', 'J2', 'plug')):
        a, _ = pads(centre, ref, small('centre'))
        b, _ = pads(load(name), other, small('centre'))
        check(set(a) == set(b), f'centre {ref} と {name} {other} の極数が違う')
        for n in a:
            p, q = (net if not net.startswith('unconnected') else None for net in (a[n][1], b[n][1]))
            check(p == q, f'centre {ref}-{n} は {p}、{name} {other}-{n} は {q}')


def mouth():
    """中央の USB-C の口の位置を、ケースの窓に合わせて決めた値と比べる。"""
    fp = load('centre').FindFootprintByReference('J1')
    fab = [g for g in fp.GraphicalItems() if g.GetLayer() == pcbnew.F_Fab and g.Type() == pcbnew.PCB_SHAPE_T]
    ends = [small('centre')(pcbnew.ToMM(p.x), pcbnew.ToMM(p.y)) for g in fab for p in (g.GetStart(), g.GetEnd())]
    x, y = (min(e[0] for e in ends) + max(e[0] for e in ends)) / 2, max(e[1] for e in ends)
    print(f'中央の USB-C の口: 中心の x {x:.3f}、先端の y {y:.3f}')
    check(abs(x - MOUTH[0]) < 0.05 and abs(y - MOUTH[1]) < 0.05, 'USB-C の口が、ケースの窓からずれている')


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
        for z in board.Zones():
            print(f'{name} {board.GetLayerName(z.GetFirstLayer())} の GND のベタは、基板の {z.GetFilledArea() / outline.Area():.0%} を覆っている')


chain()
leads()
mouth()
lands()
holes()
print(f'小さな基板の不一致 {len(failed)} 件')
print('\n'.join(failed))
sys.exit(bool(failed))
