"""自作のフットプリントと XIAO のシンボルを lib/ に書き出す。"""
import os

from hands import ROOT, XIAO, XIAO_GPIO
from sexpr import Q, dump

LIB = os.path.join(ROOT, 'lib')
PRETTY = os.path.join(LIB, 'portable.pretty')


def text(kind, value, x, y, layer, size=1.0, hide=False):
    effects = ['effects', ['font', ['size', size, size], ['thickness', size * 0.15]]]
    if layer.startswith('B.'):
        effects.append(['justify', 'mirror'])
    node = ['property', Q(kind), Q(value), ['at', x, y, 0], ['layer', Q(layer)]]
    if hide:
        node.append(['hide', 'yes'])
    return node + [effects]


def line(a, b, layer, width):
    return ['fp_line', ['start', *a], ['end', *b], ['stroke', ['width', width], ['type', 'solid']], ['layer', Q(layer)]]


def loop(points, layer, width):
    return [line(points[i], points[(i + 1) % len(points)], layer, width) for i in range(len(points))]


def rect(x0, y0, x1, y1, layer, width):
    return loop([(x0, y0), (x1, y0), (x1, y1), (x0, y1)], layer, width)


def pad(number, kind, shape, at, size, layers, drill=None, ratio=None):
    node = ['pad', Q(number), kind, shape, ['at', *at], ['size', *size]]
    if drill:
        node.append(['drill', drill])
    node.append(['layers', *[Q(x) for x in layers]])
    if ratio is not None:
        node.append(['roundrect_rratio', ratio])
    return node


def footprint(name, descr, attr, body, reference_at, reference_layer):
    head = ['footprint', Q(name), ['version', '20240108'], ['generator', Q('portable')], ['layer', Q('F.Cu')],
            ['descr', Q(descr)],
            text('Reference', 'REF**', *reference_at, reference_layer, 0.8),
            text('Value', name, 0, 0, 'F.Fab', 0.8, hide=True)]
    if attr:
        head.append(['attr', *attr])
    path = os.path.join(PRETTY, name + '.kicad_mod')
    with open(path, 'w', encoding='utf-8') as f:
        f.write(dump(head + body) + '\n')


SMD_B = ('B.Cu', 'B.Paste', 'B.Mask')
SMD_F = ('F.Cu', 'F.Paste', 'F.Mask')
HOLE = ('*.Cu', '*.Mask')


def switch():
    """MX スイッチは表から差し、ソケットは裏に付ける。端子の位置は今の基板の CherryMX_Hotswap と同じである。"""
    body = [
        pad('', 'np_thru_hole', 'circle', (0, 0), (4.1, 4.1), HOLE, 4.1),
        pad('', 'np_thru_hole', 'circle', (-5.08, 0), (1.9, 1.9), HOLE, 1.9),
        pad('', 'np_thru_hole', 'circle', (5.08, 0), (1.9, 1.9), HOLE, 1.9),
        pad('', 'np_thru_hole', 'circle', (-3.81, -2.54), (3, 3), HOLE, 3),
        pad('', 'np_thru_hole', 'circle', (2.54, -5.08), (3, 3), HOLE, 3),
        pad('1', 'smd', 'rect', (-7, -2.58), (2.3, 2), SMD_B),
        pad('2', 'smd', 'rect', (5.7, -5.12), (2.3, 2), SMD_B),
    ]
    body += rect(-7, -7, 7, 7, 'F.CrtYd', 0.05) + rect(-7, -7, 7, 7, 'F.Fab', 0.1)
    socket = [(-6, -4.7), (-4, -6.7), (4.7, -6.7), (4.7, -3), (-0.3, -3), (-2.5, -1), (-6, -1)]
    body += loop(socket, 'B.Fab', 0.1)
    body += loop([(-8.4, -3.8), (-6.3, -3.8), (-6.3, -7), (7.1, -7), (7.1, -2.7), (0, -2.7), (-2.3, -0.75), (-6.3, -0.75),
                  (-6.3, -1.3), (-8.4, -1.3)], 'B.CrtYd', 0.05)
    body += [line((0, -2.85), (4.4, -2.85), 'B.SilkS', 0.12)]
    footprint('SW_MX_Hotswap', 'MX スイッチ用の抜き差しできるソケット (Kailh CPG151101S11 と同じ寸法、裏面に実装)', ['smd'], body,
              (0, 6), 'F.SilkS')


def xiao():
    """USB-C の口は +x を向く。電池・リセット・書き込み用の端子はモジュールの裏にあるため、穴を通して基板の裏からはんだ付けする。"""
    body = []
    front = ['D0', 'D1', 'D2', 'D3', 'D4', 'D5', 'D6']
    back = ['D7', 'D8', 'D9', 'D10', '3V3', 'GND', 'VBUS']
    # 穴付きの端子は、モジュールの裏に出ている穴の輪 (中心から半径 0.72 mm) を覆う長さにして、別の配線が輪の下を通らないようにする。
    for i, name in enumerate(front):
        body.append(pad(str(XIAO[name]), 'smd', 'roundrect', (7.62 - 2.54 * i, -8.225), (0.95, 2.65), SMD_F, ratio=0.2))
    for i, name in enumerate(back):
        body.append(pad(str(XIAO[name]), 'smd', 'roundrect', (-7.62 + 2.54 * i, 8.225), (0.95, 2.65), SMD_F, ratio=0.2))
    for i, name in enumerate(['D11', 'D12', 'D13', 'D14', 'D15', 'D16']):
        body.append(pad(str(XIAO[name]), 'smd', 'roundrect', (6.35 - 2.54 * i, -8.8), (0.95, 1.5), SMD_F, ratio=0.2))
    for i, name in enumerate(['D17', 'D18', 'D19']):
        body.append(pad(str(XIAO[name]), 'smd', 'roundrect', (-6.35 + 2.54 * i, 8.8), (0.95, 1.5), SMD_F, ratio=0.2))
    for name, x, y in (('SWDIO', 8.5725, -1.27), ('SWDCLK', 8.5725, 1.27), ('RST', 6.0325, -1.27), ('GND2', 6.0325, 1.27)):
        body.append(pad(str(XIAO[name]), 'thru_hole', 'circle', (x, y), (1.5, 1.5), HOLE, 0.9))
    for name, y in (('BAT+', -1.0), ('BAT-', 1.0)):
        body.append(pad(str(XIAO[name]), 'thru_hole', 'circle', (-5.518, y), (1.6, 1.6), HOLE, 1.0))
    body += rect(-10.5, -8.9, 10.5, 8.9, 'F.Fab', 0.1) + rect(4.4, -4.5, 11.8, 4.5, 'F.Fab', 0.1)
    body += rect(-10.75, -9.8, 11.9, 9.8, 'F.CrtYd', 0.05)
    body += [line((-10.6, -9), (-8.4, -9), 'F.SilkS', 0.12), line((-10.6, -9), (-10.6, 9), 'F.SilkS', 0.12),
             line((-10.6, 9), (-8.4, 9), 'F.SilkS', 0.12)]
    footprint('XIAO_nRF52840_Plus', 'Seeed Studio XIAO nRF52840 Plus を基板の表に手ではんだ付けする', ['smd'], body,
              (-3, 0), 'F.SilkS')


def fpc():
    """端子の寸法は XUNPU の図面 (FPC-05F-NPH20) から取った。ケーブルは +y 側から入る。"""
    body = [pad(str(i + 1), 'smd', 'rect', (-1.75 + 0.5 * i, -2.0), (0.3, 1.25), SMD_F) for i in range(8)]
    body += [pad('MP', 'smd', 'rect', (x, 0.575), (2, 2.5), SMD_F) for x in (-3.44, 3.44)]
    body += rect(-4.2, -1.6, 4.2, 3.52, 'F.Fab', 0.1) + rect(-4.7, -2.9, 4.7, 3.8, 'F.CrtYd', 0.05)
    body += [line((-4.35, 2.1), (-4.35, 3.65), 'F.SilkS', 0.12), line((-4.35, 3.65), (4.35, 3.65), 'F.SilkS', 0.12),
             line((4.35, 3.65), (4.35, 2.1), 'F.SilkS', 0.12), line((-2.3, -2.6), (-2.3, -1.4), 'F.SilkS', 0.12)]
    footprint('FPC_XUNPU_05F-8PH20', '0.5 mm ピッチ 8 極の FFC コネクター、下接点、高さ 2 mm (LCSC C2856797)', ['smd'], body, (0, 4.6), 'F.SilkS')


def wire_pads():
    body = [pad(str(i + 1), 'thru_hole', 'roundrect' if i == 0 else 'oval', (0, 2.54 * i), (2, 1.8), HOLE, 1.0,
                0.15 if i == 0 else None) for i in range(2)]
    body += rect(-1.5, -1.4, 1.5, 3.94, 'F.CrtYd', 0.05) + rect(-1.5, -1.4, 1.5, 3.94, 'B.CrtYd', 0.05)
    footprint('WirePads_1x02', '電線を直接はんだ付けする 2 個の穴', ['through_hole', 'exclude_from_pos_files', 'exclude_from_bom'], body, (0, -2.2), 'F.SilkS')


def screw():
    body = [pad('', 'np_thru_hole', 'circle', (0, 0), (2.4, 2.4), HOLE, 2.4)]
    for layer in ('F.CrtYd', 'B.CrtYd'):
        body.append(['fp_circle', ['center', 0, 0], ['end', 2.5, 0], ['stroke', ['width', 0.05], ['type', 'solid']],
                     ['fill', 'no'], ['layer', Q(layer)]])
    footprint('ScrewHole_2.4mm', '基板をケースの柱に留める M2 ねじの穴', ['exclude_from_pos_files', 'exclude_from_bom'], body,
              (0, 0), 'F.Fab')


def pogo(count, right_angle):
    """磁石付き接点 HC-CX-PH254 / FH254。寸法は Hong Cheng の図面から取った。オスとメスで穴は同じである。"""
    half = (count - 1) * 1.27
    width = 29.74 - (8 - count) * 2.54
    body = [pad(str(i + 1), 'thru_hole', 'circle', (-half + 2.54 * i, 0), (1.8, 1.8), HOLE, 1.0) for i in range(count)]
    # 直角の型は、足の列から 1.65 mm 先に本体があり、+y を向く。まっすぐな型は、足の列が本体の中心を通る。
    y0, y1 = (1.65, 5.65) if right_angle else (-2, 2)
    body += rect(-width / 2, y0, width / 2, y1, 'F.Fab', 0.1)
    body += rect(-width / 2 - 0.25, min(y0, -0.9) - 0.25, width / 2 + 0.25, y1 + 0.25, 'F.CrtYd', 0.05)
    kind, model = ('RightAngle', 'PW') if right_angle else ('Straight', 'PZ')
    footprint(f'POGO_HC_1x{count:02d}_{kind}', f'磁石付き接点 HC-CX 1x{count}{model} (Hong Cheng)、2.54 mm ピッチ', ['through_hole'], body,
              (0, -1.9) if right_angle else (0, 3), 'F.SilkS')


def fpc_low():
    """XUNPU の図面 (FPC-05F-NPH15) から取った。ケーブルは +y 側から入り、接点は基板の側にある。"""
    body = [pad(str(i + 1), 'smd', 'rect', (-1.75 + 0.5 * i, -1.35), (0.3, 0.9), SMD_F) for i in range(8)]
    body += [pad('MP', 'smd', 'rect', (x, 1.35), (1.1, 1.8), SMD_F) for x in (-3.9, 3.9)]
    body += rect(-4.05, -1.0, 4.05, 3.4, 'F.Fab', 0.1) + rect(-4.7, -2.05, 4.7, 3.65, 'F.CrtYd', 0.05)
    body += [line((-2.3, -1.8), (-2.3, -1.1), 'F.SilkS', 0.12)]
    footprint('FPC_XUNPU_05F-8PH15', '0.5 mm ピッチ 8 極の FFC コネクター、下接点、高さ 1.5 mm (LCSC C2856815)', ['smd'], body, (0, 4.4), 'F.SilkS')


def fpc_both():
    """XUNPU の図面 (FPC-05FB-NPH20) から取った。ケーブルは +y 側から入り、接点は上下の両方にある。"""
    body = [pad(str(i + 1), 'smd', 'rect', (-1.75 + 0.5 * i, -1.625), (0.3, 1.2), SMD_F) for i in range(8)]
    body += [pad('MP', 'smd', 'rect', (x, 1.625), (2, 1.8), SMD_F) for x in (-3.3, 3.3)]
    body += rect(-3.75, -1.425, 3.75, 3.475, 'F.Fab', 0.1) + rect(-4.55, -2.5, 4.55, 3.75, 'F.CrtYd', 0.05)
    body += [line((-2.3, -2.2), (-2.3, -1.6), 'F.SilkS', 0.12)]
    footprint('FPC_XUNPU_05FB-8PH20', '0.5 mm ピッチ 8 極の FFC コネクター、上下接点、高さ 2 mm (LCSC C2856828)', ['smd'], body, (0, 4.4), 'F.SilkS')


def usb_plug():
    """HRO の図面 (TYPE-C-31-G-10) から取った。プラグは +y を向き、先端は y = 10.75、基板の縁は y = 3.45 にある。"""
    names = ['B2', 'A11', 'A10', 'B3', 'B5', 'A7', 'A6', 'A5', 'A4', 'B9', 'B12', 'A1']
    body = [pad(name, 'smd', 'rect', (-2.75 + 0.5 * i, -2.25), (0.3, 1.8), SMD_F) for i, name in enumerate(names)]
    body += [pad('SH', 'smd', 'rect', (x, -2.15), (0.5, 2), SMD_F) for x in (-3.4, 3.4)]
    body += [pad('SH', 'smd', 'rect', (x, y), (1.5, 1.2), SMD_F) for x in (-4.55, 4.55) for y in (-0.35, 2.25)]
    body += [pad('SH', 'smd', 'rect', (x, y), (1.2, 1.2), SMD_F) for x, y in ((-1.8, 2.25), (1.8, 2.25), (-1.5, 0.5), (1.5, 0.5))]
    body += rect(-4.125, -2.43, 4.125, 10.75, 'F.Fab', 0.1) + rect(-5.55, -3.4, 5.55, 11, 'F.CrtYd', 0.05)
    footprint('USB_C_Plug_HRO_TYPE-C-31-G-10', '基板の面に載せる USB-C プラグ (LCSC C5370430)', ['smd'], body, (0, -4), 'F.SilkS')


def sensor():
    """PixArt の仕様書の図 5 から取った。原点は光学中心で、本体を基板の部品面から見た向きである。"""
    body = [pad(str(i + 1), 'thru_hole', 'rect' if i == 0 else 'circle', (3.18 - 1.78 * i, -5.35), (1.15, 1.15), HOLE, 0.75) for i in range(8)]
    body += [pad(str(i + 9), 'thru_hole', 'circle', (-10.17 + 1.78 * i, 5.35), (1.15, 1.15), HOLE, 0.75) for i in range(8)]
    body += rect(-11.2, -4.35, 6.0, 4.35, 'Edge.Cuts', 0.1)
    body += rect(-11.5, -5.05, 4.7, 5.05, 'F.Fab', 0.1) + rect(-11.75, -6.2, 6.25, 6.2, 'F.CrtYd', 0.05)
    body += [line((-0.6, 0), (0.6, 0), 'F.Fab', 0.1), line((0, -0.6), (0, 0.6), 'F.Fab', 0.1)]
    # 反対の面に付くレンズの底の範囲。
    body += rect(-7.65, -4.13, 5.25, 4.13, 'B.Fab', 0.1)
    footprint('PMW3610DM-SUDU', 'PixArt のマウス用センサー。基板の穴に落とし込み、反対の面にレンズ LM18-LSI を付ける', ['through_hole'], body, (8.2, 0), 'F.SilkS')


def choc():
    """Kailh の PG1353 とソケット CPG135001S30 の図面から取った。ソケットを付ける面から見た向きで、スイッチは反対の面から差す。"""
    body = [pad('', 'np_thru_hole', 'circle', (0, 0), (5, 5), HOLE, 5), pad('', 'np_thru_hole', 'circle', (5, 5.15), (1.6, 1.6), HOLE, 1.6),
            pad('', 'np_thru_hole', 'circle', (0, -5.9), (3, 3), HOLE, 3), pad('', 'np_thru_hole', 'circle', (-5, -3.8), (3, 3), HOLE, 3),
            pad('1', 'smd', 'rect', (3.275, -5.95), (2.6, 2.6), SMD_F), pad('2', 'smd', 'rect', (-8.275, -3.75), (2.6, 2.6), SMD_F)]
    body += loop([(-7.1, -5.5), (-2.4, -5.5), (-1.9, -7.4), (2.1, -7.4), (2.1, -4.4), (-1.5, -4.0), (-2.7, -2.1), (-7.1, -2.1)], 'F.Fab', 0.1)
    body += rect(-7, -7, 7, 7, 'B.Fab', 0.1) + rect(-7.5, -7.5, 7.5, 7.5, 'B.CrtYd', 0.05)
    body += loop([(-9.8, -5.75), (-2.65, -5.75), (-2.15, -7.55), (4.8, -7.55), (4.8, -4.4), (-1.3, -3.8), (-2.5, -1.85), (-9.8, -1.85)], 'F.CrtYd', 0.05)
    footprint('SW_ChocV2_Hotswap', 'Kailh Choc V2 (PG1353) 用の抜き差しできるソケット CPG135001S30', ['smd'], body, (0, 4), 'F.SilkS')


def box_symbol(name, reference, descr, left, right):
    """四角い枠の左右に端子を並べたシンボルを作る。端子は (番号, 名前) で書き、None は間を空ける。"""
    font = ['effects', ['font', ['size', 1.27, 1.27]]]

    def prop(key, value, x, y, hide=False):
        effects = ['effects', ['font', ['size', 1.27, 1.27]]]
        if hide:
            effects.append(['hide', 'yes'])
        return ['property', Q(key), Q(value), ['at', x, y, 0], effects]

    rows = max(len(left), len(right))
    top = 2.54 * (rows // 2)
    pins = [['pin', 'passive', 'line', ['at', x, top - 2.54 * i, angle], ['length', 2.54], ['name', Q(p[1]), font], ['number', Q(p[0]), font]]
            for side, x, angle in ((left, -12.7, 0), (right, 12.7, 180)) for i, p in enumerate(side) if p]
    box = ['rectangle', ['start', -10.16, top + 2.54], ['end', 10.16, top - 2.54 * rows], ['stroke', ['width', 0.254], ['type', 'default']], ['fill', ['type', 'background']]]
    return ['symbol', Q(name), ['exclude_from_sim', 'no'], ['in_bom', 'yes'], ['on_board', 'yes'],
            prop('Reference', reference, -10.16, top + 3.81), prop('Value', name, 0, top + 3.81), prop('Footprint', '', 0, 0, True), prop('Datasheet', '~', 0, 0, True),
            prop('Description', descr, 0, 0, True), ['symbol', Q(name + '_0_1'), box], ['symbol', Q(name + '_1_1'), *pins]]


def small_symbols():
    return [
        box_symbol('USBLC6-2SC6', 'U', 'USB の静電気保護', [('1', 'IO1'), ('2', 'GND'), ('3', 'IO2')], [('6', 'IO1'), ('5', 'VBUS'), ('4', 'IO2')]),
        box_symbol('XC6206P182MR', 'U', '1.8 V の電源', [('3', 'VIN')], [('2', 'VOUT'), ('1', 'GND')]),
        box_symbol('USB_C_Plug_12P', 'J', 'USB-C プラグ (12 端子)', [('A4', 'VBUS'), ('B9', 'VBUS'), ('A6', 'D+'), ('A7', 'D-'), ('A5', 'CC'), ('B5', 'VCONN')],
                   [('A1', 'GND'), ('B12', 'GND'), ('SH', 'SHIELD'), ('A10', 'RX2-'), ('A11', 'RX2+'), ('B2', 'TX2+'), ('B3', 'TX2-')]),
        box_symbol('PMW3610DM-SUDU', 'U', 'マウス用センサー', [(str(i + 1), n) for i, n in enumerate(['+VCSEL', 'SDIO', 'SCLK', 'NC', 'NCS', 'VDDIO', 'NRESET', 'MOTION'])],
                   [(str(16 - i), n) for i, n in enumerate(['-VCSEL', 'XYLASER', 'VDD', 'CN', 'CP', 'GND', 'PASS_T', 'VCP'])]),
    ]


def symbol():
    def prop(key, value, x, y, hide=False):
        effects = ['effects', ['font', ['size', 1.27, 1.27]]]
        node = ['property', Q(key), Q(value), ['at', x, y, 0]]
        if hide:
            effects.append(['hide', 'yes'])
        return node + [effects]

    kind = {'3V3': 'power_out', 'GND': 'power_in', 'GND2': 'power_in', 'BAT-': 'power_in', 'VBUS': 'passive',
            'BAT+': 'passive', 'RST': 'input', 'SWDIO': 'bidirectional', 'SWDCLK': 'input'}
    left = ['D0', 'D1', 'D2', 'D3', 'D4', 'D5', 'D6', 'D11', 'D12', 'D13', 'D14', 'D15', 'D16']
    right = ['VBUS', '3V3', 'BAT+', 'D7', 'D8', 'D9', 'D10', 'D17', 'D18', 'D19', 'RST', 'SWDIO', 'SWDCLK']
    bottom = ['GND', 'GND2', 'BAT-']
    pins = []

    def pin(name, x, y, angle):
        label = f'{name}/{XIAO_GPIO[name]}' if name in XIAO_GPIO else name
        font = ['effects', ['font', ['size', 1.27, 1.27]]]
        pins.append(['pin', kind.get(name, 'bidirectional'), 'line', ['at', x, y, angle], ['length', 2.54],
                     ['name', Q(label), font], ['number', Q(str(XIAO[name])), font]])

    for i, name in enumerate(left):
        pin(name, -17.78, 15.24 - 2.54 * i, 0)
    for i, name in enumerate(right):
        pin(name, 17.78, 15.24 - 2.54 * i, 180)
    for i, name in enumerate(bottom):
        pin(name, -2.54 + 2.54 * i, -20.32, 90)
    box = ['rectangle', ['start', -15.24, 17.78], ['end', 15.24, -17.78], ['stroke', ['width', 0.254], ['type', 'default']],
           ['fill', ['type', 'background']]]
    name = 'XIAO_nRF52840_Plus'
    sym = ['symbol', Q(name), ['exclude_from_sim', 'no'], ['in_bom', 'yes'], ['on_board', 'yes'],
           prop('Reference', 'U', -15.24, 19.05), prop('Value', name, 0, 19.05),
           prop('Footprint', 'portable:XIAO_nRF52840_Plus', 0, 0, True),
           prop('Datasheet', 'https://wiki.seeedstudio.com/XIAO_BLE/', 0, 0, True), prop('Description', 'Seeed Studio XIAO nRF52840 Plus', 0, 0, True),
           ['symbol', Q(name + '_0_1'), box], ['symbol', Q(name + '_1_1'), *pins]]
    lib = ['kicad_symbol_lib', ['version', '20241209'], ['generator', Q('portable')], sym, *small_symbols()]
    with open(os.path.join(LIB, 'portable.kicad_sym'), 'w', encoding='utf-8') as f:
        f.write(dump(lib) + '\n')


def main():
    os.makedirs(PRETTY, exist_ok=True)
    for make in (switch, xiao, fpc, wire_pads, screw, fpc_low, fpc_both, usb_plug, sensor, choc, symbol):
        make()
    pogo(3, True)
    pogo(8, False)


if __name__ == '__main__':
    main()
