"""回路図の接続とケースの寸法から、部品を置いた基板を作る。KiCad 付属の Python で実行する。

macOS では /Applications/KiCad/KiCad.app/Contents/Frameworks/Python.framework/Versions/3.9/bin/python3 make_pcb.py と打つ。
"""
import json
import math
import os
import subprocess
import sys
import tempfile

import kicad

APP = kicad.start()

import pcbnew  # noqa: E402

import sexpr  # noqa: E402
from hands import HANDS, ROOT, XIAO_SHELL, old_keys, to_board  # noqa: E402

MM = pcbnew.FromMM

RULES = {'clearance': 0.2, 'track': 0.25, 'via': 0.6, 'via_drill': 0.3, 'edge': 0.4}


def vec(x, y):
    return pcbnew.VECTOR2I(MM(x), MM(y))


def netlist(hand):
    out = os.path.join(tempfile.mkdtemp(), 'net')
    subprocess.run(['kicad-cli', 'sch', 'export', 'netlist', os.path.join(ROOT, hand, hand + '.kicad_sch'), '-o', out],
                   check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    tree = sexpr.parse(open(out, encoding='utf-8').read())
    parts, pins = {}, {}
    for c in sexpr.child(tree, 'components')[1:]:
        fields = {str(f[1][1]): str(f[2]) for f in sexpr.child(c, 'fields')[1:] if len(f) > 2} if sexpr.child(c, 'fields') else {}
        parts[str(sexpr.child(c, 'ref')[1])] = {'value': str(sexpr.child(c, 'value')[1]), 'fp': str(sexpr.child(c, 'footprint')[1]),
                                                'path': str(sexpr.child(c, 'tstamps')[1]), 'fields': fields}
    for n in sexpr.child(tree, 'nets')[1:]:
        name = str(sexpr.child(n, 'name')[1])
        for node in sexpr.children(n, 'node'):
            pins[(str(sexpr.child(node, 'ref')[1]), str(sexpr.child(node, 'pin')[1]))] = name
    return parts, pins


def poly(points):
    s = pcbnew.SHAPE_POLY_SET()
    s.NewOutline()
    for x, y in points:
        s.Append(MM(x), MM(y))
    return s


def rounded(outline):
    """角ごとに半径を指定した多角形の頂点を返す。"""
    pts, n = [], len(outline)
    for i in range(n):
        (ax, ay, _), (bx, by, r), (cx, cy, _) = outline[i - 1], outline[i], outline[(i + 1) % n]
        u = (ax - bx, ay - by)
        v = (cx - bx, cy - by)
        lu, lv = math.hypot(*u), math.hypot(*v)
        u, v = (u[0] / lu, u[1] / lu), (v[0] / lv, v[1] / lv)
        half = math.acos(max(-1, min(1, u[0] * v[0] + u[1] * v[1]))) / 2
        d = r / math.tan(half)
        w = (u[0] + v[0], u[1] + v[1])
        lw = math.hypot(*w)
        ox, oy = bx + w[0] / lw * r / math.sin(half), by + w[1] / lw * r / math.sin(half)
        a0 = math.atan2(by + u[1] * d - oy, bx + u[0] * d - ox)
        a1 = math.atan2(by + v[1] * d - oy, bx + v[0] * d - ox)
        da = (a1 - a0 + math.pi) % (2 * math.pi) - math.pi
        for k in range(13):
            pts.append((ox + r * math.cos(a0 + da * k / 12), oy + r * math.sin(a0 + da * k / 12)))
    return pts


def smooth(shape):
    """内側の角を直径 2 mm の刃で削れる丸みにし、細く残る角を落とす。"""
    shape.Inflate(MM(1), pcbnew.CORNER_STRATEGY_ROUND_ALL_CORNERS, MM(0.005))
    shape.Deflate(MM(1), pcbnew.CORNER_STRATEGY_ROUND_ALL_CORNERS, MM(0.005))
    shape.Deflate(MM(0.5), pcbnew.CORNER_STRATEGY_ROUND_ALL_CORNERS, MM(0.005))
    shape.Inflate(MM(0.5), pcbnew.CORNER_STRATEGY_ROUND_ALL_CORNERS, MM(0.005))
    shape.Simplify()
    assert shape.OutlineCount() == 1 and shape.HoleCount(0) == 0, (shape.OutlineCount(), shape.HoleCount(0))
    return shape


def board_shape(spec):
    shape = poly([to_board(x, y) for x, y in rounded(spec['outline'])])
    for w, h, x, y in spec['notches']:
        shape.BooleanSubtract(poly([to_board(x + sx * w / 2, y + sy * h / 2) for sx, sy in ((-1, -1), (1, -1), (1, 1), (-1, 1))]))
    return smooth(shape)


def placements(hand, spec):
    """部品ごとの (x, y, 角度, 裏面か)。座標は基板の座標である。"""
    side = spec['side']
    out = {}
    for k in old_keys():
        if (k['num'] > 32) != (hand == 'right'):
            continue
        x, y, rot = *k['at'], k['rot']
        out[f'SW{k["num"]}'] = (x, y, rot, False)
        # ダイオードは、ソケットの端子 1 のすぐ手前に縦に置く。
        dx, dy = spec.get('diode_at', {}).get(k['num'], (-7.35, 2.0))
        a = math.radians(rot)
        out[f'D{k["num"]}'] = (x + dx * math.cos(a) + dy * math.sin(a), y - dx * math.sin(a) + dy * math.cos(a), rot + 90, True)
    for ref, (x, y, rot, back) in spec['parts'].items():
        out[ref] = (*to_board(side * x, y), rot, back)
    return out


COMMON = {'Q1': (47.6, -7.3, 0, True), 'R1': (51.5, -11.8, 0, True), 'SW101': (52.5, -1.3, 0, True), 'SW102': (57, -8.7, 0, True)}
# J1 の y は、0.5 mm 間隔の端子が配線の格子 (0.25 mm) に乗る値にする。外れると、端子の間から線を出せない。
HANDS['right']['parts'] = {**COMMON, 'U1': (40, -43, 180, False), 'J1': (38.6, -29.265, 90, True), 'J2': (51.3, -5.5, 0, False),
                           # 底板へ差す足の頭が (37.7, -20.5) の奥を通り、そこでは 1.1 mm しか空かないため、次の部品は手前に置く。
                           'U2': (37.75, -37, 270, True), 'U3': (44, -32.5, 270, True), 'U4': (44.5, -26.75, 180, True),
                           'C1': (40.75, -41, 0, True), 'F1': (41.25, -39.25, 0, True)}
HANDS['left']['parts'] = {**COMMON, 'U1': (40, -43, 0, False), 'J2': (53.3, -5.5, 0, False), 'J3': (36.4, -20.2, 0, False),
                          'D101': (44, -29, 90, True)}


def place(board, fp, x, y, rot, back):
    board.Add(fp)
    fp.SetPosition(vec(x, y))
    if back:
        fp.Flip(fp.GetPosition(), pcbnew.FLIP_DIRECTION_LEFT_RIGHT)
    fp.SetOrientationDegrees(rot)


def text(board, value, x, y, layer, size=1.0, rot=0):
    t = pcbnew.PCB_TEXT(board)
    t.SetText(value)
    t.SetLayer(layer)
    t.SetTextSize(pcbnew.VECTOR2I(MM(size), MM(size)))
    t.SetTextThickness(MM(size * 0.15))
    t.SetPosition(vec(x, y))
    t.SetTextAngleDegrees(rot)
    t.SetMirrored(layer in (pcbnew.B_SilkS,))
    board.Add(t)


def zone(board, shape, layers, net=None, keepout=False, name=''):
    z = pcbnew.ZONE(board)
    ls = pcbnew.LSET()
    for layer in layers:
        ls.AddLayer(layer)
    z.SetLayerSet(ls)
    # SetOutline は Python 側の図形の所有権を奪って落ちるため、頂点を 1 つずつ写す。
    z.Outline().NewOutline()
    chain = shape.Outline(0)
    for i in range(chain.PointCount()):
        z.Outline().Append(chain.CPoint(i).x, chain.CPoint(i).y)
    z.SetZoneName(name)
    if keepout:
        z.SetIsRuleArea(True)
        z.SetDoNotAllowZoneFills(True)
        z.SetDoNotAllowTracks(True)
        z.SetDoNotAllowVias(True)
        z.SetDoNotAllowPads(False)
        z.SetDoNotAllowFootprints(False)
    else:
        z.SetNet(net)
        z.SetLocalClearance(MM(0.25))
        z.SetMinThickness(MM(0.25))
        z.SetThermalReliefGap(MM(0.3))
        z.SetThermalReliefSpokeWidth(MM(0.4))
        z.SetIslandRemovalMode(pcbnew.ISLAND_REMOVAL_MODE_ALWAYS)
    board.Add(z)
    return z


def antenna(spec):
    s = spec['side']
    pts = [(46.6, -36.3), (56, -36.3), (56, -49.7), (46.6, -49.7)]
    return poly([to_board(s * x, y) for x, y in pts])


def shell(module):
    """モジュールの裏に露出した USB コネクターの足を、0.3 mm 広げた範囲を返す。"""
    at, a = module.GetPosition(), math.radians(module.GetOrientationDegrees())
    for x, y, w, h in XIAO_SHELL:
        corners = [(x + sx * (w / 2 + 0.3), y + sy * (h / 2 + 0.3)) for sx, sy in ((-1, -1), (1, -1), (1, 1), (-1, 1))]
        yield poly([(pcbnew.ToMM(at.x) + u * math.cos(a) + v * math.sin(a), pcbnew.ToMM(at.y) - u * math.sin(a) + v * math.cos(a)) for u, v in corners])


def write_project(hand, small=False):
    path = os.path.join(ROOT, hand, hand + '.kicad_pro')
    data = json.load(open(path)) if os.path.exists(path) else {}
    data.setdefault('meta', {'filename': hand + '.kicad_pro', 'version': 3})
    ds = data.setdefault('board', {}).setdefault('design_settings', {})
    ds.setdefault('rules', {}).update({
        'min_clearance': 0.15, 'min_track_width': 0.15, 'min_via_diameter': 0.5, 'min_via_annular_width': 0.13,
        'min_through_hole_diameter': 0.3, 'min_hole_to_hole': 0.25, 'min_hole_clearance': 0.25, 'min_copper_edge_clearance': 0.3,
        'min_text_height': 0.7, 'min_text_thickness': 0.1,
        # 線がベタを横切って、端子とベタをつなぐ所が 1 本になることがある。端子は線でもつないでいるため、1 本を許す。
        'min_resolved_spokes': 1})
    if small:
        # 部品の印刷のうち基板の外に出る部分は、製造時に切り落とされるため、警告しない。
        ds.setdefault('rule_severities', {})['silk_edge_clearance'] = 'ignore'
    data['net_settings'] = {'classes': [{'name': 'Default', 'clearance': RULES['clearance'], 'track_width': RULES['track'],
                                         'via_diameter': RULES['via'], 'via_drill': RULES['via_drill'], 'priority': 2147483647,
                                         'pcb_color': 'rgba(0, 0, 0, 0.000)', 'schematic_color': 'rgba(0, 0, 0, 0.000)', 'wire_width': 6, 'bus_width': 12, 'line_style': 0,
                                         'microvia_diameter': 0.3, 'microvia_drill': 0.1, 'diff_pair_gap': 0.25, 'diff_pair_via_gap': 0.25, 'diff_pair_width': 0.2}],
                            'meta': {'version': 4}}
    json.dump(data, open(path, 'w'), ensure_ascii=False, indent=2)


def write_rules(name, ref, gap):
    """部品 ref の端子どうしに限って、銅の間隔を gap mm まで狭くする規則を書き出す。"""
    with open(os.path.join(ROOT, name, name + '.kicad_dru'), 'w', encoding='utf-8') as f:
        f.write(f"""(version 1)
(rule "{ref} の端子どうしの間隔"
\t(condition "A.memberOfFootprint('{ref}') && B.memberOfFootprint('{ref}')")
\t(constraint clearance (min {gap}mm))
)
""")


def assemble(name, where, screws, shape, hide, small=False):
    """回路図の部品を where の位置に置き、ねじ穴と外形を付けた基板を返す。hide は、部品の番号を基板に印刷しない部品を選ぶ関数である。"""
    write_project(name, small)
    parts, pins = netlist(name)
    board = pcbnew.BOARD()
    board.SetFileName(os.path.join(ROOT, name, name + '.kicad_pcb'))
    nets = {}
    for net in sorted(set(pins.values())):
        nets[net] = pcbnew.NETINFO_ITEM(board, net)
        board.Add(nets[net])
    assert set(where) == set(parts), set(where) ^ set(parts)
    for ref, part in parts.items():
        lib, fp_name = part['fp'].split(':')
        folder = os.path.join(ROOT, 'lib', 'portable.pretty') if lib == 'portable' else os.path.join(kicad.FOOTPRINTS, lib + '.pretty')
        fp = pcbnew.FootprintLoad(folder, fp_name)
        fp.SetFPID(pcbnew.LIB_ID(lib, fp_name))
        place(board, fp, *where[ref])
        fp.SetReference(ref)
        fp.SetValue(part['value'])
        fp.SetPath(pcbnew.KIID_PATH('/' + part['path']))
        for key, val in part['fields'].items():
            if key == 'LCSC':
                fp.SetField('LCSC', val)
                fp.GetField('LCSC').SetVisible(False)
        if hide(ref):
            # 基板には印刷せず、手はんだのときに見る組み立て図 (F.Fab と B.Fab) にだけ番号を書く。
            name_text = fp.Reference()
            name_text.SetLayer(pcbnew.B_Fab if where[ref][3] else pcbnew.F_Fab)
            name_text.SetTextSize(pcbnew.VECTOR2I(MM(0.7), MM(0.7)))
            name_text.SetTextThickness(MM(0.1))
            name_text.SetPosition(fp.GetBoundingBox(False).GetCenter())
            name_text.SetKeepUpright(True)
        for p in fp.Pads():
            net = pins.get((ref, p.GetNumber()))
            if net:
                p.SetNet(nets[net])
    for i, (x, y) in enumerate(screws):
        fp = pcbnew.FootprintLoad(os.path.join(ROOT, 'lib', 'portable.pretty'), 'ScrewHole_2.4mm')
        fp.SetFPID(pcbnew.LIB_ID('portable', 'ScrewHole_2.4mm'))
        place(board, fp, x, y, 0, False)
        fp.SetReference(f'H{i + 1}')
        fp.SetAttributes(fp.GetAttributes() | pcbnew.FP_BOARD_ONLY)
    chain = shape.Outline(0)
    corners = [pcbnew.VECTOR2I(chain.CPoint(i)) for i in range(chain.PointCount())]
    # 丸めの計算で残る 0.002 mm 未満の辺は、KiCad が外形の異常として扱うため省く。
    corners = [p for i, p in enumerate(corners) if (p - corners[i - 1]).EuclideanNorm() > MM(0.002)]
    for i, corner in enumerate(corners):
        s = pcbnew.PCB_SHAPE(board, pcbnew.SHAPE_T_SEGMENT)
        s.SetStart(corners[i - 1])
        s.SetEnd(corner)
        s.SetLayer(pcbnew.Edge_Cuts)
        s.SetWidth(MM(0.1))
        board.Add(s)
    return board


def build(hand):
    spec = HANDS[hand]
    board = assemble(hand, placements(hand, spec), [to_board(x, y) for x, y in spec['screws']], board_shape(spec),
                     lambda ref: ref[0] == 'D' or ref in ('C1', 'F1', 'J1', 'J2', 'Q1', 'R1', 'SW101', 'U2', 'U3', 'U4'))
    zone(board, antenna(spec), (pcbnew.F_Cu, pcbnew.B_Cu), keepout=True, name='antenna')
    for area in shell(board.FindFootprintByReference('U1')):
        zone(board, area, (pcbnew.F_Cu,), keepout=True, name='usb-shell')
    side = spec['side']
    text(board, f'angelina68i portable {spec["mark"]} rev 0.1', *to_board(side * 47.5, -69), pcbnew.F_SilkS, 1.2, 90)
    text(board, 'BATTERY 20x30x4 mm max', *to_board(side * 36, -69), pcbnew.F_SilkS, 1.2, 90)
    battery = board.FindFootprintByReference('J2')
    box = battery.GetCourtyard(pcbnew.F_CrtYd).BBox()
    for number, mark in (('1', '+'), ('2', '-')):
        x = pcbnew.ToMM(battery.FindPadByNumber(number).GetPosition().x)
        text(board, mark, x, pcbnew.ToMM(box.GetBottom()) + 0.9, pcbnew.F_SilkS, 1.2)
    pcbnew.SaveBoard(board.GetFileName(), board, True)
    write_project(hand)
    return board


if __name__ == '__main__':
    for hand in sys.argv[1:] or HANDS:
        build(hand)
