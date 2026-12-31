"""中央の基板を、左右の基板やケースと組み合わせたときの信号の対応・部品の位置・穴の周りを調べる。KiCad 付属の Python で実行する。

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

MIN_WEB = 0.6
MOUTH = (0, 2.7)  # 中央の後ろの USB-C の口の先端 (x と y)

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


def leads():
    """電線とケーブルでつなぐ端子の、番号ごとのネットを比べる。"""
    centre = load('centre')
    for ref, name, other, dropped in (('J3', 'sensor', 'J1', ()), ('J4', 'plug', 'J2', ()), ('J5', 'plug', 'J2', ('USB_DM', 'USB_DP')), ('J6', 'click', 'J1', ())):
        a, b = pins(centre, ref), pins(load(name), other)
        # 左手へは電気だけを送るため、USB の信号の端子は中央の側で開けておく。
        want = {n: None if net in dropped else net for n, net in b.items()}
        check(a == want, f'centre {ref} は {a}、{name} {other} は {b}')
        print(f'centre {ref} – {name} {other}: ' + '、'.join(f'{n} {net}' for n, net in sorted(a.items()) if net))
    plug, port = load('plug'), {}
    for p in plug.FindFootprintByReference('J1').Pads():
        port[p.GetNumber()] = p.GetNetname().lstrip('/')
    want = {'A1': 'GND', 'B12': 'GND', 'A4': 'VBUS_PLUG', 'B9': 'VBUS_PLUG', 'A5': 'CC', 'A6': 'USB_DP', 'A7': 'USB_DM'}
    check({n: port[n] for n in want} == want, f'プラグの端子が違う: {port}')
    # プラグの 5 V は、Q1 を通してだけ出る。端子 1 がゲート、2 がソース、3 がドレインである。
    check(pins(plug, 'Q1') == {'1': 'CC', '2': 'VBUS', '3': 'VBUS_PLUG'}, 'プラグの 5 V を止める Q1 の向きが違う')
    for ref, ends in (('R1', {'VBUS', 'CC'}), ('C1', {'VBUS', 'CC'}), ('R2', {'VBUS_PLUG', 'GND'})):
        check(set(pins(plug, ref).values()) == ends, f'プラグの {ref} が {ends} をつないでいない')
    # 中央のモジュールの 5 V は、ダイオードを通してだけ入る。
    module = pins(centre, 'U2')
    check(module['14'] == 'VBUS_MODULE' and pins(centre, 'D1') == {'1': 'VBUS_MODULE', '2': 'VBUS'}, '中央のモジュールの 5 V が、ダイオードを通っていない')


def fits():
    """差し込み口・プラグ・つまみ・ボタンの位置を、ケースの穴に合わせて決めた値と比べる。"""
    centre = load('centre')
    x0, x1, _, y1 = body(centre, 'J1', small('centre'))
    near((x0 + x1) / 2, MOUTH[0], '後ろの USB-C の口の中心の x')
    near(y1, MOUTH[1], '後ろの USB-C の口の先端の y')
    x0, _, y0, y1 = body(centre, 'U2', small('centre'))
    near((y0 + y1) / 2, dims.module_y, '中央のモジュールの口の中心の y')
    check(-dims.centre_x + 0.5 < x0 < -dims.centre_x + 1.5, f'中央のモジュールの口の先端が、左の面から {x0 + dims.centre_x:.2f} mm の所にある')
    for name, side in (('right', 1), ('left', -1)):
        board = load(name)
        ends = [side * v for v in body(board, 'U1', hand)[:2]]
        _, _, y0, y1 = body(board, 'U1', hand)
        tip = max(side * v for v in body(load('plug'), 'J1', small('plug@' + name))[:2])
        _, _, p0, p1 = body(load('plug'), 'J1', small('plug@' + name))
        near((p0 + p1) / 2, (y0 + y1) / 2, f'{name} のプラグと口の中心の y')
        check(5.5 < tip - min(ends) < 6.5, f'{name} のプラグが口に {tip - min(ends):.2f} mm 入る')
        print(f'{name}: プラグは口に {tip - min(ends):.2f} mm 入る')
    for name, to_case, power, button, power_y, button_y in (('centre', small('centre'), 'SW1', 'SW2', dims.switch_y, dims.main_reset_y),
                                                            ('right', hand, 'SW101', 'SW102', dims.switch_y, dims.reset_y), ('left', hand, 'SW101', 'SW102', dims.switch_y, dims.reset_y)):
        board = load(name)
        near(body(board, power, to_case)[3], power_y + 5.15, f'{name} の電源のつまみの先端の y')
        near(body(board, button, to_case)[3], button_y + 3.15, f'{name} のリセットボタンの先端の y')
        # 中央と右手は右、左手は左へつまみを寄せると、電源が入る。
        fp = board.FindFootprintByReference(power)
        ground = [p.GetPosition().x for p in fp.Pads() if p.GetNetname().lstrip('/') == 'GND']
        check(len(ground) == 1 and (ground[0] > fp.GetPosition().x) == (name != 'left'), f'{name} の電源スイッチの向きが逆である')
    failed.extend(f'centre {m}' for m in under_module(centre, 'U2'))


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
fits()
lands()
holes()
print(f'小さな基板の不一致 {len(failed)} 件')
print('\n'.join(failed))
sys.exit(bool(failed))
