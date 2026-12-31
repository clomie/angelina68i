"""左右の回路図を書き出す。接続はすべてラベルで示す。"""
import math
import os
import uuid

import kicad
import sexpr
from hands import HANDS, ROOT, XIAO, XIAO_GPIO, old_keys
from sexpr import Q

NS = uuid.UUID('6f0b3c52-5d0e-4f7c-9a53-68a1b2c3d4e5')
G = 1.27


def uid(*parts):
    return str(uuid.uuid5(NS, '/'.join(str(p) for p in parts)))


class Library:
    def __init__(self):
        self.files, self.used = {}, {}

    def get(self, lib_id):
        if lib_id not in self.used:
            lib, name = lib_id.split(':')
            path = os.path.join(ROOT, 'lib', 'portable.kicad_sym') if lib == 'portable' else os.path.join(kicad.SYMBOLS, lib + '.kicad_sym')
            if lib not in self.files:
                self.files[lib] = sexpr.parse(open(path, encoding='utf-8').read())
            sym = [s for s in sexpr.children(self.files[lib], 'symbol') if s[1] == name][0]
            assert not sexpr.child(sym, 'extends'), lib_id
            sym = list(sym)
            sym[1] = Q(lib_id)
            self.used[lib_id] = sym
        return self.used[lib_id]

    def pins(self, lib_id):
        out = {}
        for unit in sexpr.children(self.get(lib_id), 'symbol'):
            for pin in sexpr.children(unit, 'pin'):
                at = sexpr.child(pin, 'at')
                out[str(sexpr.child(pin, 'number')[1])] = (float(at[1]), float(at[2]), float(at[3]))
        return out


class Sheet:
    def __init__(self, hand, title):
        self.hand, self.lib, self.items, self.power = hand, Library(), [], 0
        self.root = uid(hand, 'root')
        self.title = title
        self.parts = []

    def add(self, lib_id, ref, value, at, rot=0, footprint='', nets=None, fields=None, bom=True, board=True, text_at=None):
        """部品を置き、nets で指定した端子にラベルを付ける。None の端子は未接続の印を付ける。"""
        x, y = at
        pins = self.lib.pins(lib_id)
        hidden = ref.startswith('#')
        tx, ty = text_at or (x + 2.54, y - 2.54)

        def prop(key, val, px, py, hide):
            eff = ['effects', ['font', ['size', 1.27, 1.27]], ['justify', 'left']]
            if hide:
                eff.append(['hide', 'yes'])
            return ['property', Q(key), Q(val), ['at', px, py, 0], eff]

        node = ['symbol', ['lib_id', Q(lib_id)], ['at', x, y, rot], ['unit', 1], ['exclude_from_sim', 'no'],
                ['in_bom', 'yes' if bom else 'no'], ['on_board', 'yes' if board else 'no'], ['dnp', 'no'],
                ['uuid', Q(uid(self.hand, ref))],
                prop('Reference', ref, tx, ty, hidden), prop('Value', value, tx, ty + 2.0, hidden and value != 'GND'),
                prop('Footprint', footprint, x, y, True), prop('Datasheet', '~', x, y, True)]
        for key, val in (fields or {}).items():
            node.append(prop(key, val, x, y, True))
        for number in pins:
            node.append(['pin', Q(number), ['uuid', Q(uid(self.hand, ref, number))]])
        node.append(['instances', ['project', Q(self.hand), ['path', Q('/' + self.root), ['reference', Q(ref)], ['unit', 1]]]])
        self.items.append(node)
        for number, (px, py, pa) in pins.items():
            a = math.radians(rot)
            wx = x + px * math.cos(a) - py * math.sin(a)
            wy = y - (px * math.sin(a) + py * math.cos(a))
            if nets is not None and number in nets:
                net = nets[number]
                if net is None:
                    self.items.append(['no_connect', ['at', round(wx, 4), round(wy, 4)], ['uuid', Q(uid(self.hand, ref, number, 'nc'))]])
                else:
                    # ラベルは端子から部品の外側へ伸ばす。
                    out = (pa + 180 + rot) % 360
                    self.label(net, wx, wy, out, (ref, number))
        if board and not hidden:
            self.parts.append(ref)

    def label(self, net, x, y, angle, key):
        just = 'right' if angle in (180, 270) else 'left'
        x, y = round(x, 4), round(y, 4)
        if net.startswith('/'):
            self.items.append(['label', Q(net[1:]), ['at', x, y, angle], ['effects', ['font', ['size', 1, 1]], ['justify', just, 'bottom']],
                               ['uuid', Q(uid(self.hand, *key, 'l'))]])
        else:
            self.items.append(['global_label', Q(net), ['shape', 'bidirectional'], ['at', x, y, angle],
                               ['effects', ['font', ['size', 1.1, 1.1]], ['justify', just]], ['uuid', Q(uid(self.hand, *key, 'g'))]])

    def flag(self, net, at):
        self.power += 1
        self.add('power:PWR_FLAG', f'#FLG{self.power:02d}', 'PWR_FLAG', at, nets={'1': net}, bom=False, board=False)

    def note(self, value, at, size=1.8):
        self.items.append(['text', Q(value), ['exclude_from_sim', 'no'], ['at', *at, 0],
                           ['effects', ['font', ['size', size, size]], ['justify', 'left', 'top']], ['uuid', Q(uid(self.hand, 'text', *at))]])

    def write(self, path):
        head = ['kicad_sch', ['version', '20250114'], ['generator', Q('portable')], ['generator_version', Q('9.0')],
                ['uuid', Q(self.root)], ['paper', Q('A3')],
                ['title_block', ['title', Q(self.title)], ['rev', Q('0.1')], ['company', Q('angelina68i portable')]],
                ['lib_symbols', *self.lib.used.values()]]
        tail = [['sheet_instances', ['path', Q('/'), ['page', Q('1')]]], ['embedded_fonts', 'no']]
        with open(path, 'w', encoding='utf-8') as f:
            f.write(sexpr.dump(head + self.items + tail) + '\n')


def build(hand):
    spec = HANDS[hand]
    right = hand == 'right'
    s = Sheet(hand, f'angelina68i portable {spec["title"]}')
    keys = [k for k in old_keys() if (k['num'] > 32) == right]
    cols = sorted({k['col'] for k in keys}, reverse=right)

    def part(ref, lib_id, value, footprint, at, nets, rot=0, text_at=None):
        s.add(lib_id, ref, value, at, rot, footprint, nets, text_at=text_at)

    # キーの行列。電流は列からスイッチとダイオードを通って行へ流れる (RMK の既定の col2row)。
    x0, y0, dx, dy = 25.4, 30.48, 45.72, 17.78
    s.note('キーの行列: 列 → スイッチ → ダイオード → 行 (RMK の col2row)', (x0 - 10, y0 - 13))
    for k in keys:
        x = x0 + dx * cols.index(k['col'])
        y = y0 + dy * k['row']
        mid = f'/K{k["num"]}'
        part(f'SW{k["num"]}', 'Switch:SW_Push', f'MX {k["unit"]}', 'portable:SW_MX_Hotswap', (x, y), {'2': f'COL{k["col"]}', '1': mid},
             rot=180, text_at=(x - 5, y - 5.5))
        part(f'D{k["num"]}', 'Device:D', '1N4148W', 'portable:D_SOD-123_Long', (x + 16.51, y), {'2': mid, '1': f'ROW{k["row"]}'},
             rot=180, text_at=(x + 14, y - 5.5))

    # 無線モジュール。
    ux, uy = 60.96, 160.02
    nets = {str(XIAO[n]): spec['pins'].get(n) for n in XIAO_GPIO}
    nets.update({str(XIAO['3V3']): None, str(XIAO['GND']): 'GND', str(XIAO['GND2']): 'GND', str(XIAO['BAT-']): 'GND',
                 str(XIAO['VBUS']): None, str(XIAO['BAT+']): 'VBAT', str(XIAO['RST']): 'RST',
                 str(XIAO['SWDIO']): None, str(XIAO['SWDCLK']): None})
    part('U1', 'portable:XIAO_nRF52840_Plus', 'XIAO nRF52840 Plus', 'portable:XIAO_nRF52840_Plus', (ux, uy), nets, text_at=(ux - 15, uy - 21))
    s.note('D16 はモジュールの中で電池電圧の測定に使うため、つながない。\nD14 と D15 は NFC の端子で、ファームウェアの nfc-pins-as-gpio で普通の端子に切り替える。', (ux - 40, uy + 30), 1.5)

    # 電池と電源スイッチ。
    bx, by = 144.78, 139.7
    part('J2', 'Connector_Generic:Conn_01x02', 'BATTERY', 'Connector_JST:JST_PH_B2B-PH-K_1x02_P2.00mm_Vertical', (bx, by),
         {'1': 'BATT', '2': 'GND'}, rot=180, text_at=(bx - 4, by - 7))
    # 電池の電流は Q1 が通す。スイッチは Q1 のゲートを GND へつなぐだけで、数 uA しか流れない。
    part('Q1', 'Transistor_FET:Q_PMOS_GSD', 'IRLML6402', 'portable:SOT-23_Long', (bx + 38.1, by), {'1': 'PWR_ON', '2': 'BATT', '3': 'VBAT'},
         text_at=(bx + 43.18, by - 1))
    part('R1', 'Device:R', '1M', 'portable:R_0603_1608Metric_Long', (bx + 58.42, by), {'1': 'BATT', '2': 'PWR_ON'}, text_at=(bx + 60.96, by - 1))
    # つまみを外側へ寄せると、電源が入る。左右で足の並びが逆になる。
    part('SW101', 'Switch:SW_SPDT', 'POWER', 'portable:SW_Slide_SK-12D11VG3', (bx + 83.82, by), {'2': 'PWR_ON', '1': 'GND' if right else None, '3': None if right else 'GND'},
         text_at=(bx + 78, by - 8))
    part('SW102', 'Switch:SW_Push', 'RESET', 'portable:SW_Tact_THBP07-043', (bx + 119.38, by), {'1': 'RST', '2': 'GND'}, text_at=(bx + 114, by - 6))
    s.note('電池の極性はメーカーごとに違う。つなぐ前に、基板の + と - の表示に合うかを確かめる。\n電源スイッチを切ったまま USB-C につなぐと、Q1 の中のダイオードを通って充電される。\nその分だけ電圧が下がるため、満充電にするには電源スイッチを入れる。', (bx - 12, by + 19), 1.5)

    s.flag('GND', (bx, by + 45.72))
    os.makedirs(os.path.join(ROOT, hand), exist_ok=True)
    s.write(os.path.join(ROOT, hand, hand + '.kicad_sch'))


if __name__ == '__main__':
    for name in HANDS:
        build(name)
