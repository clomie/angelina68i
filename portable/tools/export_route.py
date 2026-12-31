"""配線プログラム (route/main.go) に渡す基板の形・端子・禁止範囲を JSON に書き出す。KiCad 付属の Python で実行する。"""
import json
import math
import os
import sys

import kicad

APP = kicad.start()

import pcbnew  # noqa: E402

from hands import HANDS, ROOT, to_board  # noqa: E402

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
    # モジュールの裏には端子があるため、その下には貫通ビアを置かない。
    side = HANDS[hand]['side']
    data['noVia'].append([list(to_board(side * x, y)) for x, y in ((29.6, -36), (50.5, -36), (50.5, -50), (29.6, -50))])


def main(hand, out):
    board = pcbnew.LoadBoard(os.path.join(ROOT, hand, hand + '.kicad_pcb'))
    outline = pcbnew.SHAPE_POLY_SET()
    board.GetBoardPolygonOutlines(outline, False)
    data = {'outline': points(outline)[0], 'pads': [], 'holes': [], 'keepouts': [], 'noVia': [], 'metal': []}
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
    json.dump(data, open(out, 'w'))


if __name__ == '__main__':
    main(*sys.argv[1:])
