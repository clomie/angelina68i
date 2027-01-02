"""左右の基板の部品・接続・位置を定義する。

左右には MCU が無く、MCP23017 がキーを読んで、中央の MCU へ I2C で伝える。
座標はケースの 3D モデルと同じで、原点は左右の中央、最上段キーの奥の縁である。
x は右が正、y は奥が正 (手前は負)、単位は mm とする。
"""
import os
import sys

import sexpr

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.append(os.path.join(ROOT, 'case'))
import dims  # noqa: E402  接点の位置は、ケースの寸法に合わせる
OLD_BOARD = os.path.join(ROOT, '..', 'pcb', 'angelina_integrated.kicad_pcb')
# 今の基板 (angelina_integrated.kicad_pcb) と同じ原点を使い、キーの座標をそのまま写す。
ORIGIN = (208.3592, 71.735)

MATRIX_ROWS = 5


def to_board(x, y):
    return ORIGIN[0] + x, ORIGIN[1] - y


def old_keys():
    """今の基板からキーの番号・幅・座標・角度・行・列を読む。"""
    tree = sexpr.parse(open(OLD_BOARD, encoding='utf-8').read())
    keys, diode_row = [], {}
    for module in sexpr.children(tree, 'module'):
        name = module[1].split(':')[-1]
        ref = [t[2] for t in sexpr.children(module, 'fp_text') if t[1] == 'reference'][0]
        nets = [sexpr.child(p, 'net')[2] for p in sexpr.children(module, 'pad') if sexpr.child(p, 'net')]
        if name.startswith('CherryMX_Hotswap'):
            at = [float(v) for v in sexpr.child(module, 'at')[1:]] + [0.0]
            keys.append({'ref': str(ref), 'unit': name.split('_')[-1], 'at': (at[0], at[1]), 'rot': at[2] % 360,
                         'col': int([n for n in nets if n.startswith('col')][0][3:]),
                         'mid': [n for n in nets if n.startswith('Net-')][0]})
        elif str(ref).startswith('D') and any(n.startswith('row') for n in nets):
            diode_row[[n for n in nets if n.startswith('Net-')][0]] = int([n for n in nets if n.startswith('row')][0][3:])
    for key in keys:
        key['row'] = diode_row[key['mid']]
        key['num'] = int(key['ref'][2:])
    return sorted(keys, key=lambda k: k['num'])


# キーを読む IC (MCP23017) の端子番号。DIP と SOIC で同じである。
EXPANDER = {**{f'GPB{i}': 1 + i for i in range(8)}, 'VDD': 9, 'VSS': 10, 'SCL': 12, 'SDA': 13, 'A0': 15, 'A1': 16, 'A2': 17, 'RESET': 18,
            'INTB': 19, 'INTA': 20, **{f'GPA{i}': 21 + i for i in range(8)}}
# データシートの 1 ページ目に、GPA7 と GPB7 は出力専用と書いてある。
OUTPUT_ONLY = ('GPA7', 'GPB7')
# 行を順番に L にして、列を IC の中のプルアップで読む。電流が列から行へ流れるように、ダイオードを入れてある。
# 列は入力なので、GPA7 と GPB7 には割り当てない。
RIGHT_PINS = {
    'GPA0': 'COL0', 'GPA1': 'COL1', 'GPA2': 'COL2', 'GPA3': 'COL3', 'GPA4': 'COL4', 'GPA5': 'COL5', 'GPA6': 'COL6', 'GPB0': 'COL7',
    'GPA7': 'ROW0', 'GPB1': 'ROW1', 'GPB2': 'ROW2', 'GPB3': 'ROW3', 'GPB4': 'ROW4',
}
LEFT_PINS = {
    'GPA0': 'COL1', 'GPA1': 'COL2', 'GPA2': 'COL3', 'GPA3': 'COL4', 'GPA4': 'COL5', 'GPA5': 'COL6', 'GPA6': 'COL7',
    'GPA7': 'ROW0', 'GPB0': 'ROW1', 'GPB1': 'ROW2', 'GPB2': 'ROW3', 'GPB3': 'ROW4',
}


def numbered(nets, **extra):
    return {**{str(i + 1): net for i, net in enumerate(nets)}, **extra}


# 左右と中央をつなぐ、6 極の磁石付きの接点。中央がピン側、左右が受け側である。合わさる相手とは、番号が逆の順になる。
# 外したときに触れやすい両端は GND にする。HAND_PINS は、中央の側の 1 番からのネットである。
PIN_SIDE = ('Connector_Generic:Conn_01x06', 'portable:Contact_HC-CX_PH254_1x06')
HOLE_SIDE = ('Connector_Generic:Conn_01x06', 'portable:Contact_HC-CX_FH254_1x06')
HAND_PINS = ['GND', 'VOUT', 'INT', 'SDA', 'SCL', 'GND']
USBLC6 = ('portable:USBLC6-2SC6', 'USBLC6-2SC6', 'portable:SOT-23-6_Long')
# 接点の足の列の x。接点と、その横の部品の位置は、足の列の真ん中を原点にして (外側へ x、奥へ y) で測る。左手では全体を 180 度回す。
CONTACT_X = dims.joint_x + dims.port_recess + dims.contact_legs


def by_contact(side, x, y):
    """接点の足の列から測った位置を、ケースの座標に直す。side は右手が 1、左手が -1。"""
    return side * (CONTACT_X + x), dims.port_y + side * y


# 左右の基板で、キーのスイッチとダイオードのほかに載せる部品。すべて裏に付ける。
# 位置は、ケースの座標で測った (右手を基準にした x, y, 角度) で、左手では x の符号を変え、角度に 180 度を足す。
CHIP = ('MCP23017-E/SP', 'Package_DIP:DIP-28_W7.62mm', (dims.chip_x, dims.chip_y, 0))  # IC の中心の位置
CAP = ('1uF', 'Capacitor_SMD:C_0805_2012Metric_Pad1.18x1.45mm_HandSolder')
# 接点と、その横に置く部品。(シンボル, 値, フットプリント, 接続, (足の列からの x, y, 角度)) で書く。
CONTACT_PARTS = {
    'J1': (HOLE_SIDE[0], 'TO CENTRE', HOLE_SIDE[1], numbered([{'VOUT': 'VDD'}.get(net, net) for net in HAND_PINS[::-1]]), (0, 0, 90)),
    'U2': (*USBLC6, {'1': 'SDA', '2': 'GND', '3': 'SCL', '4': 'SCL', '5': 'VDD', '6': 'SDA'}, (0.8, -9.9, 270)),
    'C2': ('Device:C', '100nF', 'Capacitor_SMD:C_0603_1608Metric_Pad1.08x0.95mm_HandSolder', {'1': 'VDD', '2': 'GND'}, (-0.7, 9.6, 90)),
    # 外したときや中央が電源を切ったときに、C1 と C2 に残った電気を約 0.5 秒で抜く。残っていると、IC が正しく初期化されないことがある。
    'R1': ('Device:R', '100k', 'Resistor_SMD:R_0603_1608Metric_Pad0.98x0.95mm_HandSolder', {'1': 'VDD', '2': 'GND'}, (1.1, 9.6, 90)),
}
# 静電気の保護部品は、線が端子を通り抜けるようにつなぐ。枝の先に付けると効きが落ちる。
CHAINS = {'SDA': ['J1.3', 'U2.1', 'U2.6', 'U1.13'], 'SCL': ['J1.2', 'U2.3', 'U2.4', 'U1.12']}

# notches はケースの柱と連結部をよける切り欠きで、(幅, 奥行き, 中心の x, 中心の y) で書く。
# 左手前 (中央側) の切り欠きは、SW26 のソケットの穴との間に材料を残すため、右手前より幅を狭くしている。

HANDS = {
    'right': {
        'wide': ('VDD',), 'chains': CHAINS, 'drops': ('U2.2',), 'cap_at': (35.4, -62.6, 90),
        'title': '右手基板', 'mark': 'RIGHT', 'side': 1, 'pins': RIGHT_PINS, 'address': 'VDD',
        'outline': [(30.324, 0.5, 1), (193.066, 0.5, 6), (193.066, -94.543, 6), (128.869, -94.543, 3.5),
                    (53.62, -124.644, 3.5), (30.324, -96.881, 3.5)],
        'notches': [(17.6, 13.7, 34.8, -2.85), (13.4, 12.4, 32.7, -88.2), (7.8, 9.6, 42.1, 0.2),
                    (7.8, 9.6, 63.3, 0.2), (7.8, 9.6, 114.3, 0.2), (13, 7.6, 194.3, -30), (13, 7.6, 194.3, -71),
                    (13, 7.6, 99.4, -106.2), (13, 7.6, 75.9, -115.7)],
        'screws': [(45.5, -12), (156.9, -19.5), (153.9, -57.5), (93.9, -44), (56.4, -67), (130.9, -91.5)],
    },
    'left': {
        'wide': ('VDD',), 'chains': CHAINS, 'drops': ('U2.2',), 'cap_at': (35.4, -68.6, 90),
        'title': '左手基板', 'mark': 'LEFT', 'side': -1, 'pins': LEFT_PINS, 'address': 'GND',
        'outline': [(-30.324, 0.5, 1), (-185.626, 0.5, 6), (-185.626, -94.543, 6), (-128.869, -94.543, 3.5),
                    (-53.62, -124.644, 3.5), (-30.324, -96.881, 3.5)],
        'notches': [(17.6, 13.7, -34.8, -2.85), (11.8, 12.4, -31.9, -88.2), (7.8, 9.6, -42.1, 0.2),
                    (7.8, 9.6, -63.1, 0.2), (7.8, 9.6, -115.6, 0.2), (13, 7.6, -186.9, -30), (13, 7.6, -186.9, -72.5),
                    (13, 7.6, -99.7, -106.2), (13, 7.6, -74.7, -116.2)],
        'screws': [(-39.2, -27), (-154.7, -20.5), (-157.2, -52.5), (-93.7, -44), (-56.2, -65.5), (-131.2, -91.5)],
    },
}
