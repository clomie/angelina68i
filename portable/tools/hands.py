"""左右の基板の部品・接続・位置を定義する。

座標はケースの 3D モデルと同じで、原点は左右の中央、最上段キーの奥の縁である。
x は右が正、y は奥が正 (手前は負)、単位は mm とする。
"""
import math
import os

import sexpr

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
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


# XIAO nRF52840 Plus の端子番号。D16 (P0.31) はモジュールの中で電池電圧の測定に使っているため、つながない。
XIAO = {'D0': 1, 'D1': 2, 'D2': 3, 'D3': 4, 'D4': 5, 'D5': 6, 'D6': 7, 'D7': 8, 'D8': 9, 'D9': 10, 'D10': 11,
        '3V3': 12, 'GND': 13, 'VBUS': 14, 'D11': 15, 'D12': 16, 'D13': 17, 'D14': 18, 'D15': 19, 'D16': 20,
        'D17': 21, 'D18': 22, 'D19': 23, 'SWDIO': 24, 'SWDCLK': 25, 'RST': 26, 'GND2': 27, 'BAT+': 28, 'BAT-': 29}
XIAO_GPIO = {'D0': 'P0.02', 'D1': 'P0.03', 'D2': 'P0.28', 'D3': 'P0.29', 'D4': 'P0.04', 'D5': 'P0.05', 'D6': 'P1.11',
             'D7': 'P1.12', 'D8': 'P1.13', 'D9': 'P1.14', 'D10': 'P1.15', 'D11': 'P0.15', 'D12': 'P0.19',
             'D13': 'P1.01', 'D14': 'P0.09', 'D15': 'P0.10', 'D16': 'P0.31', 'D17': 'P1.03', 'D18': 'P1.05', 'D19': 'P1.07'}

# モジュールの裏に露出している USB コネクターの足。(x, y, 幅, 奥行き) で、フットプリントの座標で書く。
# Seeed の裏面の図 (XIAO_nRF52840_Plus_back_pinout.png) から、端子の間隔 2.54 mm を基準に読み取った。
XIAO_SHELL = [(x, y, 1.9, 1.0) for x in (5.16, 9.27) for y in (-4.32, 4.32)]

RIGHT_PINS = {
    # センサーの速い信号は、無線の感度に影響しにくい P0.15 と P0.19 に割り当てる。
    'D11': 'SCLK', 'D12': 'SDIO', 'D10': 'CS', 'D19': 'MOTION', 'D9': 'CLICK_L', 'D18': 'CLICK_R',
    'D8': 'ROW0', 'D17': 'COL7', 'D7': 'ROW1',
    'D6': 'ROW2', 'D5': 'COL6', 'D15': 'COL5', 'D4': 'COL4', 'D14': 'COL3', 'D3': 'COL2', 'D13': 'COL1', 'D2': 'COL0',
    'D1': 'ROW3', 'D0': 'ROW4',
}
# 右手の接点の信号線を守る部品と、その 2 本の信号線 (端子 1 と 6 につなぐ線、端子 3 と 4 につなぐ線)。
ESD = {'U2': ('SDIO', 'SCLK'), 'U3': ('CS', 'MOTION'), 'U4': ('CLICK_R', 'CLICK_L')}
# 接点からモジュールまでの線を通す端子の順番。保護部品の端子を通り抜けるようにして、枝分かれさせない。
CHAINS = {
    'SDIO': ['J1.4', 'U2.1', 'U2.6', 'U1.16'], 'SCLK': ['J1.3', 'U2.3', 'U2.4', 'U1.15'],
    'CS': ['J1.5', 'U3.1', 'U3.6', 'U1.11'], 'MOTION': ['J1.6', 'U3.3', 'U3.4', 'U1.23'],
    'CLICK_R': ['J1.8', 'U4.6', 'U4.1', 'U1.22'], 'CLICK_L': ['J1.7', 'U4.4', 'U4.3', 'U1.10'],
}
LEFT_PINS = {
    'D6': 'ROW1', 'D5': 'ROW0', 'D15': 'COL6', 'D4': 'COL5', 'D14': 'COL4', 'D3': 'COL3', 'D13': 'COL2', 'D2': 'COL1',
    'D7': 'ROW2', 'D17': 'COL7', 'D8': 'ROW3', 'D18': 'ROW4',
}

# notches はケースの柱と連結部をよける切り欠きで、(幅, 奥行き, 中心の x, 中心の y) で書く。
# 左手前の切り欠きは、SW26 のソケットの穴との間に材料を残すため、右手前より幅を狭くしている。
HANDS = {
    'right': {
        'title': '右手基板', 'mark': 'RIGHT', 'side': 1, 'pins': RIGHT_PINS,
        # 配線プログラムに渡す指定。意味は route/main.go の input に書いてある。seed は、試した中で接点側の線が最も短くなった値である。
        'chains': CHAINS, 'short': [*CHAINS, '3V3_EXT', '+3V3'], 'drops': ['U2.2', 'U3.2', 'U4.2', 'C1.2'], 'seed': 4,
        # D33 は、いつもの場所だと保護部品の場所をふさぐため、ソケットの反対側へ移す。
        'diode_at': {33: (-3.0, 4.75)},
        'outline': [(30.324, 0.5, 1), (193.066, 0.5, 6), (193.066, -94.543, 6), (128.869, -94.543, 3.5),
                    (53.62, -124.644, 3.5), (30.324, -96.881, 3.5)],
        'notches': [(17.6, 13.7, 34.8, -2.85), (8, 26, 30, -19), (13.4, 12.4, 32.7, -88.2), (7.8, 9.6, 42.1, 0.2),
                    (7.8, 9.6, 63.3, 0.2), (7.8, 9.6, 114.3, 0.2), (13, 7.6, 194.3, -30), (13, 7.6, 194.3, -71),
                    (13, 7.6, 99.4, -106.2), (13, 7.6, 75.9, -115.7)],
        'screws': [(45.5, -12), (156.9, -19.5), (153.9, -57.5), (93.9, -44), (56.4, -67), (130.9, -91.5)],
    },
    'left': {
        'title': '左手基板', 'mark': 'LEFT', 'side': -1, 'pins': LEFT_PINS,
        'outline': [(-30.324, 0.5, 1), (-185.626, 0.5, 6), (-185.626, -94.543, 6), (-128.869, -94.543, 3.5),
                    (-53.62, -124.644, 3.5), (-30.324, -96.881, 3.5)],
        'notches': [(17.6, 13.7, -34.8, -2.85), (8, 22.3, -30, -17.15), (11.8, 12.4, -31.9, -88.2), (7.8, 9.6, -42.1, 0.2),
                    (7.8, 9.6, -63.1, 0.2), (7.8, 9.6, -115.6, 0.2), (13, 7.6, -186.9, -30), (13, 7.6, -186.9, -72.5),
                    (13, 7.6, -99.7, -106.2), (13, 7.6, -74.7, -116.2)],
        'screws': [(-39.2, -27), (-154.7, -20.5), (-157.2, -52.5), (-93.7, -44), (-56.2, -65.5), (-131.2, -91.5)],
    },
}
