"""できた基板のキーの位置・スイッチの穴・モジュールの配線を、元のデータと比べる。KiCad 付属の Python で実行する。"""
import math
import os
import sys

import kicad

APP = kicad.start()

import pcbnew  # noqa: E402

from hands import HANDS, LEFT_PINS, RIGHT_PINS, ROOT, XIAO, XIAO_GPIO, XIAO_SHELL, old_keys  # noqa: E402

# MX スイッチの足の位置。上から見て、キーの中心が原点、右が +x、手前が +y である。
MX = {'1': (-3.81, -2.54), '2': (2.54, -5.08)}


# 穴と基板の縁の間に残す材料の最小値。KiCad の設計チェックは、銅の無い穴と縁の距離を調べない。
MIN_WEB = 0.6
# GND のベタが覆う面積の最小の割合。配線がベタを分断すると、KiCad はつながっていない部分を取り除く。
MIN_POUR = 0.6


def edge_distance(board):
    outline = pcbnew.SHAPE_POLY_SET()
    board.GetBoardPolygonOutlines(outline, False)
    chain = outline.Outline(0)
    pts = [(pcbnew.ToMM(chain.CPoint(i).x), pcbnew.ToMM(chain.CPoint(i).y)) for i in range(chain.PointCount())]

    def distance(x, y):
        best = math.inf
        for (ax, ay), (bx, by) in zip(pts, pts[1:] + pts[:1]):
            dx, dy = bx - ax, by - ay
            t = max(0, min(1, ((x - ax) * dx + (y - ay) * dy) / (dx * dx + dy * dy)))
            best = min(best, math.hypot(x - ax - t * dx, y - ay - t * dy))
        return best
    return distance


def under_module(board):
    """モジュールの裏に露出した金属と、その下にある別の配線やビアとの距離が 0.1 mm 未満のものを返す。"""
    module = board.FindFootprintByReference('U1')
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


def main():
    keys = {k['num']: k for k in old_keys()}
    seen, worst, failed = set(), 0, []
    for hand in HANDS:
        board = pcbnew.LoadBoard(os.path.join(ROOT, hand, hand + '.kicad_pcb'))
        nets = {}
        distance = edge_distance(board)
        for fp in board.GetFootprints():
            ref = fp.GetReference()
            for p in fp.Pads():
                drill = pcbnew.ToMM(p.GetDrillSize().x)
                web = distance(pcbnew.ToMM(p.GetPosition().x), pcbnew.ToMM(p.GetPosition().y)) - drill / 2
                if drill and web < MIN_WEB:
                    failed.append(f'{hand} {ref} の穴と縁の間が {web:.2f} mm しか無い')
                if p.GetNumber():
                    nets[(ref, p.GetNumber())] = p.GetNetname()
            if not ref.startswith('SW') or int(ref[2:]) > 100:
                continue
            n = int(ref[2:])
            seen.add(n)
            x, y = pcbnew.ToMM(fp.GetPosition().x), pcbnew.ToMM(fp.GetPosition().y)
            worst = max(worst, math.hypot(x - keys[n]['at'][0], y - keys[n]['at'][1]))
            turn = (fp.GetOrientationDegrees() - keys[n]['rot'] + 180) % 360 - 180
            if abs(turn) > 0.01:
                failed.append(f'{ref} の角度が {turn} 度違う')
            a = math.radians(keys[n]['rot'])
            holes = [(pcbnew.ToMM(p.GetPosition().x), pcbnew.ToMM(p.GetPosition().y)) for p in fp.Pads() if not p.GetNumber()]
            for dx, dy in MX.values():
                hx, hy = x + dx * math.cos(a) + dy * math.sin(a), y - dx * math.sin(a) + dy * math.cos(a)
                if min(math.hypot(hx - u, hy - v) for u, v in holes) > 0.02:
                    failed.append(f'{ref} の足の穴が ({dx}, {dy}) に無い')
        failed += [f'{hand} {m}' for m in under_module(board)]
        outline = pcbnew.SHAPE_POLY_SET()
        board.GetBoardPolygonOutlines(outline, False)
        for z in board.Zones():
            if not z.GetIsRuleArea():
                share = z.GetFilledArea() / outline.Area()
                print(f'{hand} {board.GetLayerName(z.GetFirstLayer())} の GND のベタは、基板の {share:.0%} を覆っている')
                if share < MIN_POUR:
                    failed.append(f'{hand} の GND のベタが分断されている')
        mine = [k for k in keys if (k > 32) == (hand == 'right')]
        if len({(keys[n]['row'], keys[n]['col']) for n in mine}) != len(mine):
            failed.append(f'{hand} に、行と列が同じキーがある')
        for n in mine:
            k = keys[n]
            want = {(f'SW{n}', '2'): f'COL{k["col"]}', (f'D{n}', '1'): f'ROW{k["row"]}'}
            for key, net in want.items():
                if nets[key] != net:
                    failed.append(f'{hand} {key}: {nets[key]} (期待は {net})')
            if nets[(f'SW{n}', '1')] != nets[(f'D{n}', '2')]:
                failed.append(f'SW{n} と D{n} がつながっていない')
        pins = RIGHT_PINS if hand == 'right' else LEFT_PINS
        for name in XIAO_GPIO:
            got = nets.get(('U1', str(XIAO[name])), '')
            if name in pins and got != pins[name] or name not in pins and not got.startswith('unconnected'):
                failed.append(f'{hand} U1 {name}: {got} (期待は {pins.get(name)})')
    if seen != set(keys):
        failed.append(f'キーの過不足: {sorted(seen ^ set(keys))}')
    print(f'キー {len(seen)} 個、位置の差は最大 {worst:.4f} mm、不一致 {len(failed)} 件')
    print('\n'.join(failed))
    sys.exit(bool(failed) or worst > 0.01)


main()
