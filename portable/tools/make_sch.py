"""左右の回路図を書き出す。接続はすべてラベルで示す。"""
import math
import os
import uuid

import kicad
import sexpr
from hands import EXPANDER, HANDS, LINKS, ROOT, old_keys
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

    # キーの行列。行を 1 本ずつ L にすると、押したキーの列が、スイッチとダイオードを通って L になる。
    x0, y0, dx, dy = 25.4, 30.48, 45.72, 17.78
    s.note('キーの行列: 電流は 列 → スイッチ → ダイオード → 行 と流れる。行を L にして、列をプルアップで読む', (x0 - 10, y0 - 13))
    for k in keys:
        x = x0 + dx * cols.index(k['col'])
        y = y0 + dy * k['row']
        mid = f'/K{k["num"]}'
        part(f'SW{k["num"]}', 'Switch:SW_Push', f'MX {k["unit"]}', 'portable:SW_MX_Hotswap', (x, y), {'2': f'COL{k["col"]}', '1': mid},
             rot=180, text_at=(x - 5, y - 5.5))
        part(f'D{k["num"]}', 'Device:D', '1N4148W', 'portable:D_SOD-123_Long', (x + 16.51, y), {'2': mid, '1': f'ROW{k["row"]}'},
             rot=180, text_at=(x + 14, y - 5.5))

    # キーを読む IC。中央の MCU が、I2C で読み書きする。
    ux, uy = 60.96, 160.02
    nets = {str(n): spec['pins'].get(name) for name, n in EXPANDER.items()}
    nets.update({str(EXPANDER[n]): net for n, net in (('VDD', 'VDD'), ('RESET', 'VDD'), ('VSS', 'GND'), ('A1', 'GND'), ('A2', 'GND'), ('SCL', 'SCL'), ('SDA', 'SDA'),
                                                     ('INTA', 'INT'), ('INTB', None), ('A0', spec['address']))})
    nets.update({'11': None, '14': None})
    part('U1', 'portable:MCP23017', 'MCP23017-E/SP', 'Package_DIP:DIP-28_W7.62mm', (ux, uy), nets, text_at=(ux - 10, uy - 17))
    s.note('A0 で I2C の住所を変える。左手は GND で 0x20、右手は VDD で 0x21 になる。\nGPA7 と GPB7 は出力専用なので、読む側の列をつながない。\nINTA だけを使う。両方の側の変化が INTA に出るように、ファームウェアで IOCON の MIRROR を 1 にする。', (ux - 40, uy + 30), 1.5)
    bx, by = 144.78, 139.7
    part('C1', 'Device:C', '100nF', 'Capacitor_THT:C_Disc_D3.0mm_W1.6mm_P2.50mm', (bx, by), {'1': 'VDD', '2': 'GND'}, text_at=(bx + 2.54, by - 1))

    # 外したときや中央が電源を切ったときに、コンデンサーに残った電気を約 2 秒で抜く。残っていると、IC が正しく初期化されないことがある。
    part('R1', 'Device:R', '510k', 'Resistor_THT:R_Axial_DIN0204_L3.6mm_D1.6mm_P7.62mm_Horizontal', (bx, by + 22.86), {'1': 'VDD', '2': 'GND'}, text_at=(bx + 2.54, by + 21.86))

    # 中央とつなぐ口は、重ねて付ける口の基板にある。
    for i, (ref, (link, _)) in enumerate(LINKS.items()):
        part(ref, 'Connector_Generic:Conn_01x02', 'TO PORT', 'portable:PinPair_P2.54mm', (bx + 38.1 + 30.48 * i, by),
             {str(n + 1): net for n, net in enumerate(link)}, text_at=(bx + 36 + 30.48 * i, by - 5))
    s.note('口の基板を重ね、ピンヘッダーの足を両方の基板に通してはんだ付けする。', (bx - 12, by + 19), 1.5)

    s.flag('VDD', (bx + 25.4, by + 45.72))
    s.flag('GND', (bx, by + 45.72))
    os.makedirs(os.path.join(ROOT, hand), exist_ok=True)
    s.write(os.path.join(ROOT, hand, hand + '.kicad_sch'))


if __name__ == '__main__':
    for name in HANDS:
        build(name)
