"""配線プログラム (route/main.go) に渡す基板の形・端子・禁止範囲を JSON に書き出す。KiCad 付属の Python で実行する。"""
import json
import math
import os
import sys

import kicad

APP = kicad.start()

import pcbnew  # noqa: E402

from hands import HANDS, ROOT, to_board  # noqa: E402
from small import BOARDS  # noqa: E402

MM = pcbnew.FromMM


def points(shape):
    out = []
    for i in range(shape.OutlineCount()):
        c = shape.Outline(i)
        out.append([[pcbnew.ToMM(c.CPoint(k).x), pcbnew.ToMM(c.CPoint(k).y)] for k in range(c.PointCount())])
    return out


def module(board, hand, data):
    """モジュールの裏にある金属を、配線とビアの障害物に加える。"""
    # モジュールの裏に出ている穴の輪。同じネットの配線だけが下を通れる。
    fp = board.FindFootprintByReference('U1')
    for number in range(1, 15):
        p = fp.FindPadByNumber(str(number))
        x, y = pcbnew.ToMM(p.GetPosition().x), pcbnew.ToMM(p.GetPosition().y)
        y += math.copysign(abs(pcbnew.ToMM(p.GetFPRelativePosition().y)) - 7.62, pcbnew.ToMM(fp.GetPosition().y) - y)
        ring = [[x + 0.72 * math.cos(k * math.pi / 12), y + 0.72 * math.sin(k * math.pi / 12)] for k in range(24)]
        data['metal'].append({'ref': 'U1', 'num': str(number), 'net': p.GetNetname(), 'layers': [0], 'poly': ring})
    # モジュールの裏にある金属の下には、貫通ビアを置かない。金属は、両側の端子、USB の側の端子と殻の足、電池の端子にある。
    # 中央には金属が無く、レジストで覆われている (Seeed の裏面の図 XIAO_nRF52840_Plus_back_pinout.png で確かめた)。
    side = HANDS[hand]['side']
    for x0, x1, y0, y1 in ((29.6, 36, -36, -50), (44.3, 50.5, -36, -50), (36, 44.3, -36, -36.3), (36, 44.3, -49.7, -50)):
        data['noVia'].append([list(to_board(side * x, y)) for x, y in ((x0, y0), (x1, y0), (x1, y1), (x0, y1))])


def main(hand, out):
    board = pcbnew.LoadBoard(os.path.join(ROOT, hand, hand + '.kicad_pcb'))
    outline = pcbnew.SHAPE_POLY_SET()
    board.GetBoardPolygonOutlines(outline, False)
    spec = HANDS.get(hand) or BOARDS[hand]
    data = {'chains': spec.get('chains', {}), 'short': spec.get('short', []), 'drops': spec.get('drops', []), 'seed': spec.get('seed', 0),
            'outline': points(outline)[0], 'pads': [], 'holes': [], 'keepouts': [], 'noVia': [], 'metal': []}
    # 基板の中の四角い穴は、縁から離す距離 (route/main.go の edgeGap) だけ広げて、配線を通さない範囲にする。
    for i in range(outline.HoleCount(0)):
        hole = pcbnew.SHAPE_POLY_SET()
        hole.AddOutline(outline.Hole(0, i))
        hole.Inflate(MM(0.4), pcbnew.CORNER_STRATEGY_ROUND_ALL_CORNERS, MM(0.005))
        data['keepouts'].append({'poly': points(hole)[0], 'layers': [0, 1]})
    for fp in board.GetFootprints():
        for p in fp.Pads():
            hole = p.GetDrillSize().x > 0
            if p.GetAttribute() == pcbnew.PAD_ATTRIB_NPTH:
                data['holes'].append({'x': pcbnew.ToMM(p.GetPosition().x), 'y': pcbnew.ToMM(p.GetPosition().y), 'd': pcbnew.ToMM(p.GetDrillSize().x),
                                      'screw': fp.GetFPIDAsString().endswith('ScrewHole_2.4mm')})
                continue
            layers = [i for i, l in enumerate((pcbnew.F_Cu, pcbnew.B_Cu)) if p.IsOnLayer(l)]
            if not layers:  # はんだペーストやレジストだけの範囲
                continue
            poly = pcbnew.SHAPE_POLY_SET()
            p.TransformShapeToPolygon(poly, (pcbnew.F_Cu, pcbnew.B_Cu)[layers[0]], 0, MM(0.005), pcbnew.ERROR_OUTSIDE)
            data['pads'].append({'ref': fp.GetReference(), 'num': p.GetNumber(), 'net': p.GetNetname(), 'layers': layers,
                                 'poly': points(poly)[0], 'through': hole})
    for z in board.Zones():
        if z.GetIsRuleArea():
            layers = [i for i, l in enumerate((pcbnew.F_Cu, pcbnew.B_Cu)) if z.IsOnLayer(l)]
            data['keepouts'].append({'poly': points(z.Outline())[0], 'layers': layers})
    if hand in HANDS:
        module(board, hand, data)
    # 基板を作り直すと部品の並ぶ順番が変わる。順番で配線が変わらないように並べ替える。
    for items in (data['pads'], data['holes'], data['keepouts']):
        items.sort(key=str)
    json.dump(data, open(out, 'w'))


if __name__ == '__main__':
    main(*sys.argv[1:])
