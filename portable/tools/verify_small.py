"""小さな基板を、左右の基板やケースと組み合わせたときの信号の対応・部品の位置・穴の周りを調べる。KiCad 付属の Python で実行する。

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
from small import BOARDS, CASE, ORIGIN, THICKNESS  # noqa: E402
from xiao import XIAO  # noqa: E402

MIN_WEB = 0.6
MOUTH = (0, 2.7)  # 中央の後ろの面を向く、モジュールの USB-C の口の先端 (x と y)
# プラグを口に差したときに向き合う接点。口は表裏が無いので、裏返した組み合わせも調べる。
FACES = [{n: n for n in ('A1', 'A4', 'A5', 'A6', 'A7', 'B5', 'B9', 'B12')},
         {'A1': 'B1', 'A4': 'B4', 'A5': 'B5', 'A6': 'B6', 'A7': 'B7', 'B5': 'A5', 'B9': 'A9', 'B12': 'A12'}]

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
    return x - hands.ORIGIN[0], hands.ORIGIN[1] - y, dims.pcb_top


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


def leads():
    """電線とプラグでつなぐ端子の、番号ごとのネットを比べる。"""
    centre, plug, port = load('centre'), load('plug'), load('port')
    for ref, name, other in (('J1', 'sensor', 'J1'), ('J2', 'plug', 'J2'), ('J3', 'plug', 'J2'), ('J4', 'click', 'J1')):
        a, b = pins(centre, ref), pins(load(name), other)
        # 割り込みの線と左右の電源は、中央の側だけ名前が違う。
        plain = {n: {'INT_L': 'INT', 'INT_R': 'INT', '3V3_HANDS': '3V3'}.get(net, net) for n, net in a.items()}
        check(plain == b, f'centre {ref} は {a}、{name} {other} は {b}')
        print(f'centre {ref} – {name} {other}: ' + '、'.join(f'{n} {net}' for n, net in sorted(a.items()) if net))
    check((pins(centre, 'J2')['3'], pins(centre, 'J3')['3']) == ('INT_R', 'INT_L'), '割り込みの線が、左右で分かれていない')
    # 左右の電源は、Q3 を通ってだけ出る。ソースが 3.3 V の側に無いと、Q3 の中のダイオードを通って、切っても電源が届く。
    check([pins(centre, j)['2'] for j in ('J2', 'J3')] == ['3V3_HANDS'] * 2 and pins(centre, 'Q3') == {'1': 'HANDS_OFF', '2': '3V3', '3': '3V3_HANDS'}, '左右の電源が Q3 を通っていないか、Q3 の向きが逆である')
    check(pins(centre, 'U1')[str(XIAO['D7'])] == 'HANDS_OFF' and set(pins(centre, 'R3').values()) == {'HANDS_OFF', 'GND'}, 'D7 が Q3 を切れないか、何も出していないときに Q3 が入らない')

    # プラグと口。電源だけは、プラグの側と口の側でネットの名前が違う。
    tip, mouth = named(plug, 'J1'), named(port, 'J1')
    for face in FACES:
        pairs = {n: (tip[n], mouth[m]) for n, m in face.items()}
        for n, (a, b) in pairs.items():
            same = {a, b} == {'VPLUG', 'VDD'} or {a, b} <= {'CC1', 'CC2'} or a == b
            check(same, f'プラグの {n} ({a}) が、口の {face[n]} ({b}) に当たる')
    # プラグの 3.3 V は、逆流を止めるダイオードと、短絡の電流を抑える抵抗を順に通ってだけ出る。ダイオードは端子 2 から 1 へ流れる。
    check(pins(plug, 'D1') == {'1': 'FEED', '2': '3V3'}, 'プラグ基板の D1 の向きが違う')
    for board, ref, ends in ((plug, 'R1', {'FEED', 'VPLUG'}), (plug, 'R2', {'SDA', '3V3'}), (plug, 'R3', {'SCL', '3V3'}), (plug, 'R4', {'INT', 'CC1'}), (plug, 'R5', {'INT', 'CC2'}),
                             (port, 'R1', {'INT', 'CC1'}), (port, 'R2', {'INT', 'CC2'}), (port, 'R3', {'VDD', 'GND'})):
        check(set(pins(board, ref).values()) == ends, f'{board.GetFileName()} の {ref} が {ends} をつないでいない')
    # 口の CC は、割り込みの抵抗のほかにつながない。5.1 kΩ で GND へつなぐと、充電器や PC が 5 V を出す。
    ends = [(fp.GetReference(), p.GetNumber()) for fp in port.GetFootprints() for p in fp.Pads() if p.GetNetname().lstrip('/') in ('CC1', 'CC2')]
    check(sorted(ends) == [('J1', 'A5'), ('J1', 'B5'), ('R1', '2'), ('R2', '2')], f'口の CC に、ほかの部品がつながっている: {ends}')
    # 電池は Q1 を通ってだけモジュールに届く。Q1 は、電源スイッチか USB の 5 V で入る。
    module = pins(centre, 'U1')
    # Q1 の中のダイオードは、ドレインからソースへ電流を通す。ソースが電池の側に無いと、切っていても電池が減る。
    check(module[str(XIAO['BAT+'])] == 'BATT' and pins(centre, 'Q1') == {'1': 'PWR_GATE', '2': 'CELL', '3': 'BATT'}, '電池が Q1 を通っていないか、Q1 の向きが逆である')
    check(set(pins(centre, 'SW1').values()) == {'PWR_GATE', 'GND', None}, '電源スイッチが、Q1 のゲートを GND につないでいない')
    check(module[str(XIAO['VBUS'])] == 'VBUS' and pins(centre, 'Q2') == {'1': 'VBUS', '2': 'GND', '3': 'PWR_GATE'}, 'USB につないだときに、Q2 が Q1 を入れない')
    check(set(pins(centre, 'R1').values()) == {'CELL', 'PWR_GATE'} and set(pins(centre, 'R2').values()) == {'VBUS', 'GND'}, 'ゲートの抵抗の接続が違う')


def stacked():
    """口の基板と左右の基板を重ねたときに、ピンヘッダーを通す穴の位置とネットが合うかを調べる。"""
    port = load('port')
    refs = dict(zip(('J2', 'J3', 'J4'), hands.LINKS))
    for name in ('right', 'left'):
        board, worst = load(name), 0
        for mine, other in refs.items():
            a = {p.GetNumber(): p for p in port.FindFootprintByReference(mine).Pads()}
            b = {p.GetNumber(): p for p in board.FindFootprintByReference(other).Pads()}
            for n, p in a.items():
                x, y, _ = small('port@' + name)(pcbnew.ToMM(p.GetPosition().x), pcbnew.ToMM(p.GetPosition().y))
                u, v, _ = hand(pcbnew.ToMM(b[n].GetPosition().x), pcbnew.ToMM(b[n].GetPosition().y))
                worst = max(worst, math.hypot(x - u, y - v))
                check(p.GetNetname().lstrip('/') == b[n].GetNetname().lstrip('/'), f'{name} の {other} {n} と、口の基板の {mine} {n} のネットが違う')
        check(worst < 0.01, f'{name} の基板と口の基板の穴が {worst:.3f} mm ずれている')
        print(f'{name}: 口の基板との穴の位置の差は最大 {worst:.4f} mm')


def fits():
    """差し込み口・プラグ・つまみ・ボタンの位置を、ケースの穴に合わせて決めた値と比べる。"""
    centre, plug, port = load('centre'), load('plug'), load('port')
    x0, x1, _, y1 = body(centre, 'U1', small('centre'))
    near((x0 + x1) / 2, MOUTH[0], '後ろの USB-C の口の中心の x')
    near(y1, MOUTH[1], '後ろの USB-C の口の先端の y')
    for name, side in (('right', 1), ('left', -1)):
        x0, x1, y0, y1 = body(port, 'J1', small('port@' + name))
        ends = [side * v for v in (x0, x1)]
        p = body(plug, 'J1', small('plug@' + name))
        tip = max(side * v for v in p[:2])
        near((p[2] + p[3]) / 2, (y0 + y1) / 2, f'{name} のプラグと口の中心の y')
        near(min(ends), dims.joint_x + 0.326, f'{name} の口の先端の x')
        check(5.5 < tip - min(ends) < 6.5, f'{name} のプラグが口に {tip - min(ends):.2f} mm 入る')
        print(f'{name}: プラグは口に {tip - min(ends):.2f} mm 入る')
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
stacked()
fits()
lands()
holes()
print(f'小さな基板の不一致 {len(failed)} 件')
print('\n'.join(failed))
sys.exit(bool(failed))
