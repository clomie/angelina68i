"""できた基板を調べるときに、左右と中央で共通に使う検査。KiCad 付属の Python で使う。"""
import math

import pcbnew

from hands import XIAO, XIAO_SHELL


def under_module(board, ref):
    """モジュールの裏に露出した金属と、その下にある別の配線やビアとの距離が 0.1 mm 未満のものを返す。"""
    module = board.FindFootprintByReference(ref)
    at, a = module.GetPosition(), math.radians(module.GetOrientationDegrees())
    # 中心の x と y、幅と奥行きの半分、角の丸みの半径、ネット名。
    metal = [(x, y, w / 2, h / 2, 0, '') for x, y, w, h in XIAO_SHELL]
    # 穴付きの端子 (D0 – D10 と電源) の裏の輪は、穴の中心から半径 0.72 mm まである。
    for name, number in XIAO.items():
        if number <= 14:
            x = module.FindPadByNumber(str(number)).GetFPRelativePosition()
            metal.append((pcbnew.ToMM(x.x), math.copysign(7.62, x.y), 0, 0, 0.72, module.FindPadByNumber(str(number)).GetNetname()))
    for t in board.GetTracks():
        via = t.Type() == pcbnew.PCB_VIA_T
        if not via and t.GetLayer() != pcbnew.F_Cu:
            continue
        width = pcbnew.ToMM(t.GetWidth(pcbnew.F_Cu) if via else t.GetWidth())
        ends = []
        for p in (t.GetStart(), t.GetEnd()):
            dx, dy = pcbnew.ToMM(p.x - at.x), pcbnew.ToMM(p.y - at.y)
            ends.append((dx * math.cos(a) - dy * math.sin(a), dx * math.sin(a) + dy * math.cos(a)))
        for x, y, w, h, radius, net in metal:
            if net == t.GetNetname():
                continue
            for i in range(101):
                u, v = (ends[0][k] + (ends[1][k] - ends[0][k]) * i / 100 for k in (0, 1))
                gap = math.hypot(max(abs(u - x) - w, 0), max(abs(v - y) - h, 0)) - radius - width / 2
                if gap < 0.1:
                    yield f'{t.GetNetname()} の{"ビア" if via else "配線"}が、モジュール裏の金属 ({x:.2f}, {y:.2f}) の下にある'
                    break
