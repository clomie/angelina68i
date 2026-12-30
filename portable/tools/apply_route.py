"""配線プログラムの結果を基板に書き込み、両面に GND のベタを敷く。KiCad 付属の Python で実行する。"""
import json
import os
import sys

import wx

APP = wx.App(False)

import pcbnew  # noqa: E402

from hands import HANDS, ROOT  # noqa: E402
from make_pcb import RULES, board_shape, vec, write_project, zone  # noqa: E402

MM = pcbnew.FromMM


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
        t = pcbnew.PCB_VIA(board)
        t.SetPosition(vec(*v['at']))
        t.SetWidth(MM(RULES['via']))
        t.SetDrill(MM(RULES['via_drill']))
        t.SetNet(board.FindNet(v['net']))
        board.Add(t)
    shape = board_shape(HANDS[hand])
    for layer in (pcbnew.F_Cu, pcbnew.B_Cu):
        zone(board, shape, (layer,), board.FindNet('GND'), name='GND')
    pcbnew.ZONE_FILLER(board).Fill(board.Zones())
    pcbnew.SaveBoard(path, board, True)
    write_project(hand)


if __name__ == '__main__':
    main(*sys.argv[1:])
