"""配線プログラムの結果を基板に書き込み、両面に GND のベタを敷く。KiCad 付属の Python で実行する。"""
import json
import os
import sys

import kicad

APP = kicad.start()

import pcbnew  # noqa: E402

from hands import HANDS, ROOT  # noqa: E402
from make_pcb import RULES, board_shape, vec, write_project, zone  # noqa: E402
from make_small_pcb import small_shape  # noqa: E402
from small import BOARDS  # noqa: E402

MM = pcbnew.FromMM

# 太くする線と基板の縁の間。センサー基板の VCP を 0.6 mm にするため、配線プログラムの 0.4 mm より狭くする。設計ルールの最小値は 0.3 mm である。
WIDE_EDGE = 0.35


def widen(board, nets):
    """指定したネットの線を、他のネットの銅・基板の縁・銅を置かない範囲に近づきすぎない範囲で 0.8 mm まで太くする。"""
    banned = [z for z in board.Zones() if z.GetIsRuleArea()]
    outline = pcbnew.SHAPE_POLY_SET()
    board.GetBoardPolygonOutlines(outline, False)
    chains = [outline.Outline(0)] + [outline.Hole(0, i) for i in range(outline.HoleCount(0))]
    edges = [c.CSegment(i) for c in chains for i in range(c.SegmentCount())]
    # 銅の無い穴からは、設計ルールの min_hole_clearance に合わせて 0.25 mm 離す。
    others = [(p, 0.25 if p.GetAttribute() == pcbnew.PAD_ATTRIB_NPTH else RULES['clearance']) for fp in board.GetFootprints() for p in fp.Pads()]
    others += [(t, RULES['clearance']) for t in board.GetTracks()]
    for t in board.GetTracks():
        if t.GetNetname() not in nets or t.Type() == pcbnew.PCB_VIA_T:
            continue
        for width in (0.8, 0.7, 0.6, 0.5, 0.4, 0.3):
            t.SetWidth(MM(width))
            shape = t.GetEffectiveShape(t.GetLayer())
            near = any(o.IsOnLayer(t.GetLayer()) and o.GetNetCode() != t.GetNetCode() and
                       shape.Collide(o.GetEffectiveShape(t.GetLayer()), MM(gap)) for o, gap in others)
            line = pcbnew.SEG(t.GetStart(), t.GetEnd())
            near = near or any(z.IsOnLayer(t.GetLayer()) and z.Outline().Collide(line, MM(width / 2 + 0.05)) for z in banned)
            if not near and all(line.Distance(e) >= MM(WIDE_EDGE + width / 2) for e in edges):
                break
        else:
            t.SetWidth(MM(RULES['track']))


def drop_loose_vias(board):
    """片面でベタに触れていないビアを取り除く。線の途中にあるビアは残す。"""
    tracks = [t for t in board.GetTracks() if t.Type() != pcbnew.PCB_VIA_T]
    pours = [z for z in board.Zones() if not z.GetIsRuleArea()]
    for v in [t for t in board.GetTracks() if t.Type() == pcbnew.PCB_VIA_T]:
        at = v.GetPosition()
        if any(at in (t.GetStart(), t.GetEnd()) for t in tracks):
            continue
        if not all(any(z.IsOnLayer(layer) and z.HitTestFilledArea(layer, at) for z in pours) for layer in (pcbnew.F_Cu, pcbnew.B_Cu)):
            board.Delete(v)


def main(hand, routed):
    path = os.path.join(ROOT, hand, hand + '.kicad_pcb')
    board = pcbnew.LoadBoard(path)
    for t in list(board.GetTracks()):
        board.Delete(t)
    for z in list(board.Zones()):
        if not z.GetIsRuleArea():
            board.Delete(z)
    data = json.load(open(routed))
    for s in data['segments']:
        t = pcbnew.PCB_TRACK(board)
        t.SetStart(vec(*s['a']))
        t.SetEnd(vec(*s['b']))
        t.SetLayer((pcbnew.F_Cu, pcbnew.B_Cu)[s['layer']])
        t.SetWidth(MM(RULES['track']))
        t.SetNet(board.FindNet(s['net']))
        board.Add(t)
    for v in data['vias'] or []:
        # 配線プログラムは、GND のベタをつなぐビアを必ず加える。GND の無い基板では省く。
        if not board.FindNet(v['net']):
            continue
        t = pcbnew.PCB_VIA(board)
        t.SetPosition(vec(*v['at']))
        t.SetWidth(MM(RULES['via']))
        t.SetDrill(MM(RULES['via_drill']))
        t.SetNet(board.FindNet(v['net']))
        board.Add(t)
    if hand in BOARDS:
        widen(board, BOARDS[hand].get('wide', ()))
    shape = board_shape(HANDS[hand]) if hand in HANDS else small_shape(BOARDS[hand])
    for layer in (pcbnew.F_Cu, pcbnew.B_Cu):
        if board.FindNet('GND'):
            zone(board, shape, (layer,), board.FindNet('GND'), name='GND')
    pcbnew.ZONE_FILLER(board).Fill(board.Zones())
    drop_loose_vias(board)
    pcbnew.ZONE_FILLER(board).Fill(board.Zones())
    pcbnew.SaveBoard(path, board, True)
    write_project(hand, small=hand in BOARDS)


if __name__ == '__main__':
    main(*sys.argv[1:])
