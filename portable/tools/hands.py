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
import dims  # noqa: E402  口の位置は、ケースの寸法に合わせる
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
PORT_X = 31.85  # 左右の口の部品の原点。口の先は 3.65 mm 内側にある
# 口の足の穴のまわりに材料を残すため、基板の縁を口の所だけ内側へ張り出す。ケースの壁にくぼみがある。
PORT_TAB = (4.5, 13, 31.8, dims.port_y)

# ソケットと電線のほかの部品は、すべて裏に付ける。位置は (右手を基準にした x, y, 角度) で、左手では x の符号を変え、角度に 180 度を足す。
# 番号のある部品は JLCPCB に実装を頼める。U1 と U2 は同じ IC で、どちらか片方だけを付ける。
# U1 は手ではんだ付けする DIP、U2 は JLCPCB に頼む SOIC である。
C0603, R0603 = 'Capacitor_SMD:C_0603_1608Metric', 'Resistor_SMD:R_0603_1608Metric'
PORT_PINS = {**{p: 'GND' for p in ('A1', 'A12', 'B1', 'B12', 'SH')}, **{p: 'VDD' for p in ('A4', 'A9', 'B4', 'B9')},
             'A5': 'CC1', 'B5': 'CC2', 'A6': 'SDA', 'B6': 'SDA', 'A7': 'SCL', 'B7': 'SCL', 'A8': None, 'B8': None}
BACK = {
    # CC に 5.1 kΩ を付けないので、USB-C どうしのケーブルをつないでも、充電器や PC は 5 V を出さない見込みである。
    'J1': ('Connector:USB_C_Receptacle_USB2.0_16P', 'USB-C', 'Connector_USB:USB_C_Receptacle_HRO_TYPE-C-31-M-12', 'C165948', PORT_PINS, (PORT_X, dims.port_y, 90)),
    'U3': ('portable:USBLC6-2SC6', 'USBLC6-2SC6', 'Package_TO_SOT_SMD:SOT-23-6', 'C7519',
           {'1': 'SDA', '2': 'GND', '3': 'SCL', '4': 'SCL', '5': 'VDD', '6': 'SDA'}, (40.2, -43.45, 0)),
    # 電源の残りを抜く R3 があるため、コンデンサーの容量を変えると、抜ける時間も変わる。
    'C1': ('Device:C', '1uF', C0603, 'C15849', {'1': 'VDD', '2': 'GND'}, (35.6, -62.5, 90)),
    'C2': ('Device:C', '100nF', C0603, 'C14663', {'1': 'VDD', '2': 'GND'}, (44.0, -43.45, 0)),
    'C3': ('Device:C', '100nF', C0603, 'C14663', {'1': 'VDD', '2': 'GND'}, (47.9, -43.45, 0)),
    # 割り込みの線を、CC の 2 つの端子へ別々の抵抗でつなぐ。延長ケーブルには片方しか通らない物や、片方を約 1 kΩ で GND につないだ物がある。
    # 2 つを直接つなぐと、その 1 kΩ に引かれて読めなくなる。
    'R1': ('Device:R', '150', R0603, 'C22808', {'2': 'CC1', '1': 'INT'}, (33.6, -50.2, 0)),
    'R2': ('Device:R', '150', R0603, 'C22808', {'2': 'CC2', '1': 'INT'}, (33.6, -35.8, 0)),
    # 外したときや中央が電源を切ったときに、コンデンサーに残った電気を約 2 秒で抜く。残っていると、IC が正しく初期化されないことがある。
    'R3': ('Device:R', '510k', R0603, 'C23192', {'1': 'VDD', '2': 'GND'}, (33.6, -52.4, 0)),
}
# IC の中心の位置と角度。U2 は、右手ではソケットを、左手ではねじの柱をよけるため、左右で前後の位置が違う。
EXPANDERS = {'U1': ('MCP23017-E/SP', 'Package_DIP:DIP-28_W7.62mm', None, (dims.chip_x, dims.chip_y, 0)),
             'U2': ('MCP23017-E/SO', 'Package_SO:SOIC-28W_7.5x17.9mm_P1.27mm', 'C47023', (46.5, -35.6, 90))}

# notches はケースの柱と連結部をよける切り欠きで、(幅, 奥行き, 中心の x, 中心の y) で書く。
# 左手前 (中央側) の切り欠きは、SW26 のソケットの穴との間に材料を残すため、右手前より幅を狭くしている。
# 静電気の保護部品は、線が端子を通り抜けるようにつなぐ。枝の先に付けると効きが落ちる。
ROUTE = {'chains': {'SDA': ['J1.B6', 'U3.1', 'U3.6'], 'SCL': ['J1.B7', 'U3.3', 'U3.4']}, 'drops': ('U3.2',), 'wide': ('VDD',)}

HANDS = {
    'right': {
        **ROUTE,
        # D33 は、U2 の場所を空けるために、ソケットの左へ移してある。
        'moved': {'U2': (45.3, -31.7, 90)}, 'diode_at': {33: (-10.41, -4.59)},
        'title': '右手基板', 'mark': 'RIGHT', 'side': 1, 'pins': RIGHT_PINS, 'address': 'VDD',
        'outline': [(30.324, 0.5, 1), (193.066, 0.5, 6), (193.066, -94.543, 6), (128.869, -94.543, 3.5),
                    (53.62, -124.644, 3.5), (30.324, -96.881, 3.5)],
        'notches': [(17.6, 13.7, 34.8, -2.85), (13.4, 12.4, 32.7, -88.2), (7.8, 9.6, 42.1, 0.2),
                    (7.8, 9.6, 63.3, 0.2), (7.8, 9.6, 114.3, 0.2), (13, 7.6, 194.3, -30), (13, 7.6, 194.3, -71),
                    (13, 7.6, 99.4, -106.2), (13, 7.6, 75.9, -115.7)],
        'screws': [(45.5, -12), (156.9, -19.5), (153.9, -57.5), (93.9, -44), (56.4, -67), (130.9, -91.5)],
    },
    'left': {
        **ROUTE,
        'title': '左手基板', 'mark': 'LEFT', 'side': -1, 'pins': LEFT_PINS, 'address': 'GND',
        'outline': [(-30.324, 0.5, 1), (-185.626, 0.5, 6), (-185.626, -94.543, 6), (-128.869, -94.543, 3.5),
                    (-53.62, -124.644, 3.5), (-30.324, -96.881, 3.5)],
        'notches': [(17.6, 13.7, -34.8, -2.85), (11.8, 12.4, -31.9, -88.2), (7.8, 9.6, -42.1, 0.2),
                    (7.8, 9.6, -63.1, 0.2), (7.8, 9.6, -115.6, 0.2), (13, 7.6, -186.9, -30), (13, 7.6, -186.9, -72.5),
                    (13, 7.6, -99.7, -106.2), (13, 7.6, -74.7, -116.2)],
        'screws': [(-39.2, -27), (-154.7, -20.5), (-157.2, -52.5), (-93.7, -44), (-56.2, -65.5), (-131.2, -91.5)],
    },
}
