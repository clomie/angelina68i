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
    lib = ['kicad_symbol_lib', ['version', '20241209'], ['generator', Q('portable')], sym]
    with open(os.path.join(LIB, 'portable.kicad_sym'), 'w', encoding='utf-8') as f:
        f.write(dump(lib) + '\n')


def main():
    os.makedirs(PRETTY, exist_ok=True)
    for make in (switch, xiao, fpc, wire_pads, screw, symbol):
        make()


if __name__ == '__main__':
    main()
