"""中央の基板を、電線・左右の基板・ケースと組み合わせたときの信号の対応・部品の位置・穴の周りを調べる。KiCad 付属の Python で実行する。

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
from small import BOARDS, CASE, ORIGIN, THICKNESS, wire_holes  # noqa: E402
from xiao import XIAO  # noqa: E402

MIN_WEB = 0.6
MOUTH = (0, 2.7)  # 中央の後ろの面を向く、モジュールの USB-C の口の先端 (x と y)
# 電線。主基板の穴の列、相手の基板、その穴の列、主基板の側だけネット名に付く文字
WIRES = [('J1', 'sensor', 'J1', ''), ('J2', 'link', 'J2', '_R'), ('J3', 'link', 'J2', '_L'), ('J4', 'click', 'J1', '')]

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


def minus(a, b):
    return tuple(p - q for p, q in zip(a, b))


def cross(a, b):
    return tuple(a[i - 2] * b[i - 1] - a[i - 1] * b[i - 2] for i in range(3))


def joined(board, where, links):
    """抵抗が、決めた 2 つのネットをつないでいるかを調べる。"""
    for ref, ends in links.items():
        check(set(pins(board, ref).values()) == ends, f'{where} の {ref} が {ends} をつないでいない')


def guard(board, where, ref, supply):
    """静電気の保護部品で、信号の線が両側の端子を通り、電源と GND がつながっているかを調べる。"""
    check(pins(board, ref) == {'1': 'SDA', '2': 'GND', '3': 'SCL', '4': 'SCL', '5': supply, '6': 'SDA'}, f'{where} の {ref} の接続が違う')


def leads():
    """電線でつなぐ穴と、中央の主基板の回路を調べる。"""
    centre, link = load('centre'), load('link')
    for ref, name, other, side in WIRES:
        mine, theirs = pins(centre, ref), pins(load(name), other)
        check(mine.keys() == theirs.keys(), f'centre {ref} と {name} {other} で、穴の数が違う')
        for n, net in mine.items():
            check(theirs.get(n) in (net, net.removesuffix(side) if side else net), f'centre {ref} の {n} 番 {net} が、{name} {other} の {theirs.get(n)} につながる')
        check(all(net.endswith(side) for net in mine.values() if net[:4] in ('VOUT', 'INT_')), f'centre {ref} に、反対側の線がある')
        for board, column in (('centre', ref), (name, other)):
            # 電線の道の計算 (pages/boards/cables.py) が使う位置と、できた基板の穴の位置を比べる。
            real = {p.GetNumber(): p.GetPosition() for p in load(board).FindFootprintByReference(column).Pads()}
            for i, (x, y) in enumerate(wire_holes(board, column)):
                at = real[str(i + 1)]
                check(math.dist((x + ORIGIN[0], y + ORIGIN[1]), (pcbnew.ToMM(at.x), pcbnew.ToMM(at.y))) < 0.01, f'{board} {column} の {i + 1} 番の穴の位置が、計算と違う')
        print(f'centre {ref} – {name} {other}: ' + '、'.join(f'{n} {net}' for n, net in mine.items()))
    module = pins(centre, 'U1')
    check((module[str(XIAO['D10'])], module[str(XIAO['D0'])]) == ('SENSE_R', 'SENSE_L'), '割り込みの線が、左右で分かれていない')
    # 左右の電源は、Q3 を通ってだけ出る。ソースが 3.3 V の側に無いと、Q3 の中のダイオードを通って、切っても電源が届く。
    check(pins(centre, 'Q3') == {'1': 'HANDS_OFF', '2': '3V3', '3': '3V3_HANDS'}, '左右の電源が Q3 を通っていないか、Q3 の向きが逆である')
    check(module[str(XIAO['D7'])] == 'HANDS_OFF' and set(pins(centre, 'R3').values()) == {'HANDS_OFF', 'GND'}, 'D7 が Q3 を切れないか、何も出していないときに Q3 が入らない')
    # 外に出るピンの 3.3 V と割り込みの線は、短絡の電流を抑える抵抗を通る。
    for side, feed, pull in (('R', 'R8', 'R9'), ('L', 'R10', 'R11')):
        joined(centre, '主基板', {feed: {'3V3_HANDS', f'VOUT_{side}'}, pull: {f'SENSE_{side}', f'INT_{side}'}})
    joined(centre, '主基板', {'R4': {'SDA', 'PULL_A'}, 'R5': {'PULL_A', '3V3_HANDS'}, 'R6': {'PULL_C', '3V3_HANDS'}, 'R7': {'SCL', 'PULL_C'}})
    guard(link, '接点の基板', 'U1', 'VOUT')

    # 電池は Q1 を通ってだけモジュールに届く。Q1 は、電源スイッチか USB の 5 V で入る。
    # Q1 の中のダイオードは、ドレインからソースへ電流を通す。ソースが電池の側に無いと、切っていても電池が減る。
    check(module[str(XIAO['BAT+'])] == 'BATT' and pins(centre, 'Q1') == {'1': 'PWR_GATE', '2': 'CELL', '3': 'BATT'}, '電池が Q1 を通っていないか、Q1 の向きが逆である')
    check(set(pins(centre, 'SW1').values()) == {'PWR_GATE', 'GND', None}, '電源スイッチが、Q1 のゲートを GND につないでいない')
    check(module[str(XIAO['VBUS'])] == 'VBUS' and pins(centre, 'Q2') == {'1': 'VBUS', '2': 'GND', '3': 'PWR_GATE'}, 'USB につないだときに、Q2 が Q1 を入れない')
    joined(centre, '主基板', {'R1': {'CELL', 'PWR_GATE'}, 'R2': {'VBUS', 'GND'}})


def spots(board, ref, to_case):
    """端子番号ごとの (ケースの座標, ネット) を返す。"""
    return {p.GetNumber(): (to_case(pcbnew.ToMM(p.GetPosition().x), pcbnew.ToMM(p.GetPosition().y)), p.GetNetname().lstrip('/'))
            for p in board.FindFootprintByReference(ref).Pads() if p.GetNumber()}


def faces_down(board, ref, to_case):
    """部品を付けた面が、ケースの中で下を向くか。"""
    origin, u, v = (to_case(*p) for p in (ORIGIN, (ORIGIN[0] + 1, ORIGIN[1]), (ORIGIN[0], ORIGIN[1] + 1)))
    front = -cross(minus(u, origin), minus(v, origin))[2]
    return (front < 0) != board.FindFootprintByReference(ref).IsFlipped()


def joints():
    """左右と中央の接点が向き合うかを調べる。"""
    link = load('link')
    for name, side in (('right', 1), ('left', -1)):
        board, there = load(name), small('link@' + name)
        # 磁石は、両方の足を上に向けたときだけ引き合う。どちらかが裏返ると、反発する。
        check(faces_down(link, 'J1', there) and faces_down(board, 'J1', hand), f'{name} の接点の足が、上を向いていない')
        pin, hole = spots(link, 'J1', there), spots(board, 'J1', hand)
        for n, (at, net) in pin.items():
            other, far = min(((q, m) for q, m in hole.values()), key=lambda h: abs(h[0][1] - at[1]))
            check(abs(other[1] - at[1]) < 0.01 and abs(other[2] - at[2]) < 0.01, f'{name} の接点の {n} 番 ({net}) と、向かいの {far} の位置がずれている')
            check(net == far or (net, far) == ('VOUT', 'VDD'), f'{name} の接点の {n} 番 ({net}) が、{far} に当たる')
        p, h = body(link, 'J1', there), body(board, 'J1', hand)
        near(max(side * v for v in p[:2]), dims.centre_x, f'{name} の中央の接点の面の x')
        near(min(side * v for v in h[:2]), dims.joint_x + dims.port_recess, f'{name} の左右の接点の面の x')
        print(f'{name}: 接点の面どうしの間は {min(side * v for v in h[:2]) - max(side * v for v in p[:2]):.2f} mm')
        guard(board, name, 'U2', 'VDD')
        joined(board, name, {'R1': {'VDD', 'GND'}})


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


def holes():
    """穴と基板の縁 (中の四角い穴も含む) の間に残る材料を調べる。"""
    for name in (*BOARDS, 'right', 'left'):
        thick = pcbnew.ToMM(load(name).GetDesignSettings().GetBoardThickness())
        want = THICKNESS if name in BOARDS else dims.pcb_t
        check(abs(thick - want) < 0.001, f'{name} の厚さが {thick} mm である (期待は {want} mm)')
    for name in BOARDS:
        board = load(name)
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
holes()
print(f'中央の基板と、左右とのつなぎ目の不一致 {len(failed)} 件')
print('\n'.join(failed))
sys.exit(bool(failed))
