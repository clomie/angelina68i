"""中央の基板と、左右とつなぐ基板の部品・接続・位置を定義する。

座標は基板ごとに決め、部品面を上から見て右が +x、下が +y である。単位は mm とする。
CASE は、基板の座標をケースの 3D モデルの座標 (x は右、y は奥、z は上) に直す関数である。
"""
import math

from hands import HAND_PINS, PIN_SIDE, USBLC6, dims, numbered
from xiao import XIAO

# ケースの高さと、レンズからボールまでの距離は、この厚さを前提に決めてある。
THICKNESS = 1.2
ORIGIN = (100.0, 100.0)

BALL = (-65.0, 19.4)  # ボールの中心の y と z
TILT = math.radians(28)
# ボールの中心から、センサー基板の部品面までの距離。球の半径 17 と、仕様書の図 4 にある「基板の上面から面まで 7.40」の和である。
SENSOR_FACE = 17 + 7.4

CASE = {
    'centre': lambda x, y: (x, -y, dims.main_top),
    'link@right': lambda x, y: (20 + x, dims.port_y + y, dims.link_z),
    'link@left': lambda x, y: (-20 - x, dims.port_y - y, dims.link_z),
    'sensor': lambda x, y: (x, BALL[0] - SENSOR_FACE * math.cos(TILT) + y * math.sin(TILT),
                            BALL[1] - SENSOR_FACE * math.sin(TILT) - y * math.cos(TILT)),
    'click': lambda x, y: (-x, -115 - y, dims.click_pcb - THICKNESS),
}


def to_board(x, y):
    return ORIGIN[0] + x, ORIGIN[1] + y


# 手ではんだ付けするので、端子が部品より外側まで長いフットプリントを使う。大きさは、部品の長さ 1.6 mm と 2.0 mm の 2 種類である。
C0603 = 'Capacitor_SMD:C_0603_1608Metric_Pad1.08x0.95mm_HandSolder'
C0805 = 'Capacitor_SMD:C_0805_2012Metric_Pad1.18x1.45mm_HandSolder'
R0603 = 'Resistor_SMD:R_0603_1608Metric_Pad0.98x0.95mm_HandSolder'
R0805 = 'Resistor_SMD:R_0805_2012Metric_Pad1.20x1.40mm_HandSolder'
SOT23 = 'portable:SOT-23_Long'

# 基板どうしは電線でつなぎ、両端をはんだ付けする。電線は細かい部品の付いた面から差し、反対の面ではんだ付けする。
# 両端の同じ番号の穴をつなぐ。左右の接点へ行く線は、電源と割り込みだけ、主基板の側のネット名に _R か _L が付く。
SENSOR_BUS = ['GND', '3V3', 'SDIO', 'SCLK', 'CS', 'MOTION']
HAND_LINK = ['GND', 'VOUT', 'INT', 'SDA', 'SCL']
CLICK_LINK = ['GND', 'CELL', 'CLICK_L', 'CLICK_R']
# 穴の横に印刷する 1 文字。
LETTERS = {'GND': 'G', '3V3': 'V', 'VOUT': 'V', 'CELL': 'B', 'SCLK': 'K', 'SDIO': 'D', 'CS': 'S', 'MOTION': 'M', 'INT': 'I', 'SDA': 'D', 'SCL': 'C',
           'CLICK_L': 'L', 'CLICK_R': 'R'}


def letter(net):
    """信号の名前を表す 1 文字。右と左で分かれた信号は、同じ文字にする。"""
    return next(v for k, v in LETTERS.items() if net in (k, k + '_R', k + '_L'))


def wires(value, nets, at):
    """電線を通してはんだ付けする穴の列。at は、列の真ん中の (x, y, 角度) か (x, y, 角度, 裏か) である。角度が 0 のとき、1 番が上に来る。"""
    return f'Connector_Generic:Conn_01x{len(nets):02d}', value, f'portable:WirePads_1x{len(nets):02d}', numbered(nets), at


def side_link(side):
    """左右の接点へ行く電線。I2C の 2 本は左右で共有し、電源と割り込みは左右で別のネットにする。"""
    return [net if net in ('GND', 'SDA', 'SCL') else f'{net}_{side}' for net in HAND_LINK]


def side_parts(side, refs, places):
    """左右の接点へ行く線に入れる抵抗。

    左右を外すと、中央の接点のピンが外に出る。金属が触れて短絡したときの電流を、電源は 100 Ω で約 33 mA に、割り込みの線は 1 kΩ で約 3 mA に抑える。
    短絡が続くと 100 Ω の抵抗に約 0.11 W がかかる。そのため、定格 1/8 W の大きいほうの抵抗を使う。
    """
    (feed, pull), (at_feed, at_pull) = refs, places
    return {
        feed: ('Device:R', '100', R0805, {'1': '3V3_HANDS', '2': f'VOUT_{side}'}, (*at_feed, True)),
        pull: ('Device:R', '1k', R0603, {'1': f'SENSE_{side}', '2': f'INT_{side}'}, (*at_pull, True)),
    }


# 中央のモジュールの端子。センサーの速い信号は、無線の感度に影響しにくい P0.04 と P0.05 に割り当てる。
CENTRE_PINS = {'D0': 'SENSE_L', 'D1': 'CLICK_L', 'D2': 'CLICK_R', 'D3': 'CS', 'D4': 'SCLK', 'D5': 'SDIO', 'D6': 'MOTION',
               'D7': 'HANDS_OFF', 'D8': 'SDA', 'D9': 'SCL', 'D10': 'SENSE_R'}
MODULE = {str(n): CENTRE_PINS.get(name) for name, n in XIAO.items()}
MODULE.update({str(XIAO[n]): net for n, net in (('3V3', '3V3'), ('GND', 'GND'), ('VBUS', 'VBUS'), ('RST', 'RST'), ('BAT+', 'BATT'))})

# 部品は (シンボル, 値, フットプリント, 接続, (x, y, 角度) か (x, y, 角度, 裏に付けるか))。全部、手ではんだ付けする。
# 型番・寸法・在庫は、2026-12-31 から 2027-01-02 に各社の図面と店のページで確かめた。
BOARDS = {
    'centre': {
        # モジュール・スイッチ・ボタンは表に、細かい部品は裏に付ける。電線は裏から差し、表ではんだ付けする。
        'module': 'U1', 'flags': ('GND',),
        'wide': ('CELL', 'BATT', '3V3', '3V3_HANDS', 'VOUT_R', 'VOUT_L'),
        # 配線プログラムに渡す指定。意味は tools/route/main.go の input に書いてある。
        'title': '中央の主基板', 'mark': 'CENTRE rev 0.5', 'mark_at': (0, 23.2, 0),
        # 後ろの USB-C の口を壁の穴へ通すため、基板を手前へ 1.7 mm 以上ずらして入れる。接点の基板は高さが重なるので、この基板を留めた後に入れる。
        'outline': [(-25.2, 10, 0.5), (-20.2, 10, 0.5), (-20.2, 0.95, 0.5), (-10.2, 0.95, 0.3), (-10.2, 0.3, 0.3),
                    (10.2, 0.3, 0.3), (10.2, 0.95, 0.3), (20.2, 0.95, 0.5), (20.2, 10, 0.5), (24.4, 10, 0.5),
                    (24.4, 29.6, 1), (-25.2, 29.6, 1)],
        'screws': [(-22.2, 18.4), (22.2, 18.4), (21.4, 27.2)],
        'parts': {
            # モジュールの USB-C の口を後ろの面へ向け、PC につなぐ口として使う。
            'U1': ('portable:XIAO_nRF52840', 'XIAO nRF52840', 'portable:XIAO_nRF52840', MODULE, (0, -dims.module_y, 90)),
            # 電池の電流は Q1 が通す。スイッチは Q1 のゲートを GND につなぐだけで、数十 uA しか流れない。
            'SW1': ('Switch:SW_SPDT', 'POWER', 'portable:SW_Slide_SK-12D11VG3', {'2': 'PWR_GATE', '1': 'GND', '3': None}, (dims.main_switch_x, -dims.switch_y, 180)),
            # Q1 のソースは電池の側に置く。逆にすると、Q1 の中のダイオードを通って、切っていても電池が減る。
            'Q1': ('Transistor_FET:Q_PMOS_GSD', 'IRLML6402', SOT23, {'1': 'PWR_GATE', '2': 'CELL', '3': 'BATT'}, (-0.6, 9.8, 0, True)),
            # USB-C をつないでいる間は、スイッチを切っていても Q2 が Q1 を入れる。そのため、満充電まで充電できる。
            'Q2': ('Transistor_FET:Q_NMOS_GSD', '2N7002K', SOT23, {'1': 'VBUS', '2': 'GND', '3': 'PWR_GATE'}, (4.7, 3.9, 0, True)),
            # Q2 の漏れ電流は最大 1 uA、Q1 が入り始めるゲートの電圧は最小 0.4 V である。100 kΩ なら漏れで生じる電圧が 0.1 V に収まり、Q1 は切れたままになる。
            'R1': ('Device:R', '100k', R0603, {'1': 'CELL', '2': 'PWR_GATE'}, (-0.6, 13.2, 0, True)),
            # USB-C を抜いた後に、モジュールの中のダイオードから漏れる電流で Q2 が入ったままになるのを防ぐ。
            'R2': ('Device:R', '10k', R0805, {'1': 'VBUS', '2': 'GND'}, (0.2, 6.3, 0, True)),
            # 左右の IC が固まったときに、D7 を H にして左右の電源だけを切る。D7 が何も出していない間は、R3 が Q3 を入れておく。
            'Q3': ('Transistor_FET:Q_PMOS_GSD', 'IRLML6402', SOT23, {'1': 'HANDS_OFF', '2': '3V3', '3': '3V3_HANDS'}, (4.9, 9.0, 180, True)),
            'R3': ('Device:R', '10k', R0805, {'1': 'HANDS_OFF', '2': 'GND'}, (5.2, 12.9, 0, True)),
            # I2C のプルアップ。左右の電源と同じ所につなぎ、左右を切ったときに信号の線から電気が回り込まないようにする。
            # 1 本の線に 1 kΩ を 2 個、直列に入れる。小分けで買える値だけで、約 2 kΩ にするためである。
            'R4': ('Device:R', '1k', R0603, {'1': 'SDA', '2': 'PULL_A'}, (13, 12.8, 0, True)),
            'R5': ('Device:R', '1k', R0603, {'1': 'PULL_A', '2': '3V3_HANDS'}, (13, 14.7, 180, True)),
            'R6': ('Device:R', '1k', R0603, {'1': 'PULL_C', '2': '3V3_HANDS'}, (13, 16.6, 180, True)),
            'R7': ('Device:R', '1k', R0603, {'1': 'SCL', '2': 'PULL_C'}, (13, 18.5, 0, True)),
            **side_parts('R', ('R8', 'R9'), ((12.2, 21, 0), (12.2, 23.2, 0))),
            **side_parts('L', ('R10', 'R11'), ((-12.2, 21, 180), (-12.2, 23.2, 180))),
            'SW2': ('Switch:SW_Push', 'RESET', 'portable:SW_Tact_THBP07-043', {'1': 'RST', '2': 'GND'}, (dims.main_reset_x, -dims.main_reset_y, 180)),
            'J1': wires('TO SENSOR', SENSOR_BUS, (-8, 28.1, 90, True)),
            'J2': wires('TO RIGHT', side_link('R'), (17.2, 22.9, 180, True)),
            'J3': wires('TO LEFT', side_link('L'), (-17.2, 22.9, 0, True)),
            'J4': wires('TO CLICK', CLICK_LINK, (6, 28.1, 270, True)),
        },
        # 電線の穴の横に印刷する文字の、穴からの位置
        'letters': {'J1': (0, -1.6), 'J2': (-1.6, 0), 'J3': (1.6, 0), 'J4': (0, -1.6)},
        'texts': [(name, x, y, rot, *back) for name, x, y, rot in (('SENSOR', -8, 24.7, 0), ('CLICK', 6, 24.7, 0), ('RIGHT', 19, 22.9, 90), ('LEFT', -19, 22.9, 90)) for back in ((), (True,))]
        # 2 種類のトランジスターは形が同じなので、型番の数字を印刷して取り違えを防ぐ。
        + [('6402', -4.5, 12.6, 90, True), ('7002', 8.0, 3.6, 90, True), ('6402', 8.2, 9.2, 90, True)],
    },
    'link': {
        # 部品面を下に向けて、中央の両側に入れる。同じ基板を、左では 180 度回して使う。
        # 接点のつばが、ケースの壁の内側に当たって外へ抜けない。接点の後ろは、底板の柱が支える。基板は上下と前後に少し動き、左右の接点に合う。
        'wide': ('VOUT',),
        # 静電気の保護部品は、線が端子を通り抜けるようにつなぐ。枝の先に付けると効きが落ちる。
        'chains': {'SDA': ['J1.4', 'U1.1', 'U1.6', 'J2.4'], 'SCL': ['J1.5', 'U1.3', 'U1.4', 'J2.5']},
        'drops': ('U1.2',),
        'seed': 7,
        'title': '接点の基板 (中央の右側用・左側用で共用)', 'mark': 'LINK rev 0.5', 'mark_at': (-1.6, 0, 90), 'mark_back': True,
        # 内側の角は、ボール受けをよけるために落とす。接点の本体は、基板の前後の縁から 0.5 mm ほど出る。
        'outline': [(-8.6, -5.6, 0.5), (-1.6, -11.8, 0.5), (5.2, -11.8, 0.5), (5.2, 11.8, 0.5), (-1.6, 11.8, 0.5), (-8.6, 5.6, 0.5)],
        'screws': [],
        'parts': {
            # 足の列の位置は、合わさる面がケースの側面にそろうように決める。
            'J1': (PIN_SIDE[0], 'TO HAND', PIN_SIDE[1], numbered(HAND_PINS), (dims.centre_x - dims.contact_legs - 20, 0, 90)),
            'J2': wires('TO CENTRE', HAND_LINK, (-6, 0, 180)),
            'U1': (*USBLC6, {'1': 'SDA', '2': 'GND', '3': 'SCL', '4': 'SCL', '5': 'VOUT', '6': 'SDA'}, (-2.2, 0, 180)),
        },
        'letters': {'J2': (-1.7, 0)},
        'texts': [],
    },
    'sensor': {
        # 原点はセンサーの光学中心である。上の帯は、センサーのすぐ近くにコンデンサーを置くためにある。
        # 下の帯は、センサーの足から線を引き出すためにある。
        # 仕様書は、CP・CN・VCP の線を 5 mm 未満、幅 0.5 mm より太くするように求めている。
        'wide': ('CP', 'CN', 'VCP', 'VCSEL', '1V8', '3V3'),
        'title': 'センサー基板', 'mark': 'SENSOR 0.5', 'mark_at': (-10.6, 2.2, 0),
        'outline': [(-18.9, -9.3, 0.8), (17.7, -9.3, 0.8), (17.7, 7.3, 0.8), (-18.9, 7.3, 0.8)],
        'screws': [(-9.6, -3.25), (15.1, -0.6)],
        'parts': {
            # 回路は仕様書の図 6 と siderakb/pmw3610-pcb (CERN-OHL-P v2) を参考にした。
            'U1': ('portable:PMW3610DM-SUDU', 'PMW3610DM-SUDU', 'portable:PMW3610DM-SUDU',
                   {'1': 'VCSEL', '2': 'SDIO', '3': 'SCLK', '4': None, '5': 'CS', '6': '3V3', '7': 'NRESET', '8': 'MOTION', '9': 'VCP', '10': 'VCSEL',
                    '11': 'GND', '12': 'CP', '13': 'CN', '14': '1V8', '15': 'XYLASER', '16': 'XYLASER'}, (0, 0, 180)),
            # 足が 4 本で、1 番だけ太い。4 番はどこにもつながっていない。
            'U2': ('portable:NCP563SQ18', 'NCP563SQ18', 'portable:SC-82AB_Long', {'1': 'GND', '2': '3V3', '3': '1V8', '4': None}, (-13.2, -7.1, 0)),
            'C1': ('Device:C', '4.7uF', C0805, {'1': '1V8', '2': 'GND'}, (-3.1, -7.6, 180)),
            'C2': ('Device:C', '100nF', C0603, {'1': '1V8', '2': 'GND'}, (0.6, -7.6, 0)),
            'C3': ('Device:C', '100nF', C0603, {'1': '3V3', '2': 'GND'}, (12.7, 3.6, 270)),
            'C4': ('Device:C', '100nF', C0603, {'1': 'CN', '2': 'CP'}, (3.95, -7.6, 0)),
            'C5': ('Device:C', '10nF', C0805, {'1': 'GND', '2': 'VCSEL'}, (7.7, -7.6, 0)),
            'C6': ('Device:C', '10uF', C0805, {'1': 'VCP', '2': 'GND'}, (14.2, -7.5, 0)),
            'C7': ('Device:C', '10nF', C0805, {'1': 'VCP', '2': 'GND'}, (13.9, -4.7, 0)),
            'C8': ('Device:C', '1uF', C0805, {'1': '3V3', '2': 'GND'}, (-17.2, -7, 90)),
            'C9': ('Device:C', '1uF', C0805, {'1': '1V8', '2': 'GND'}, (-8.2, -8, 180)),
            'R1': ('Device:R', '10k', R0805, {'1': '3V3', '2': 'NRESET'}, (16.5, 4.0, 270)),
            # 仕様書は電源が 1 ms 以上かけて立ち上がることを求めているが、U2 の出力はそれより速い見込みである。
            # R1 と C10 で NRESET を約 1 ms 遅らせ、電源が落ち着くまでセンサーを止めておく。
            'C10': ('Device:C', '100nF', C0603, {'1': 'NRESET', '2': 'GND'}, (14.55, 3.6, 90)),
            'J1': wires('TO CENTRE', SENSOR_BUS, (-17.4, 0.9, 0)),
        },
        'letters': {'J1': (1.6, 0)},
        'texts': [],
    },
    'click': {
        # 部品面はケースの下を向く。スイッチは反対の面から差す。
        # 後ろの広い所は、電池と電線をつなぐためにある。反対の面に出るはんだが、クリックキーの板に当たらない所に置く。
        'wide': ('CELL',),
        'title': 'クリック基板', 'mark': 'CLICK rev 0.5', 'mark_at': (9, -10.2, 0),
        'outline': [(-37, 7.4, 1), (-37, 0.8, 1), (-31, -8.4, 1), (-20, -8.4, 1), (-20, -20.1, 1), (20, -20.1, 1), (20, -8.4, 1), (31, -8.4, 1), (37, 0.8, 1), (37, 7.4, 1)],
        'screws': [(34, 3), (-34, 3), (1.75, -14.6)],
        'parts': {
            'SW1': ('Switch:SW_Push', 'LEFT CLICK', 'portable:SW_ChocV2_Hotswap', {'1': 'CLICK_L', '2': 'GND'}, (14.29, 0, 0)),
            'SW2': ('Switch:SW_Push', 'RIGHT CLICK', 'portable:SW_ChocV2_Hotswap', {'1': 'CLICK_R', '2': 'GND'}, (-14.29, 0, 0)),
            'J1': wires('TO CENTRE', CLICK_LINK, (-6, -17.8, 270)),
            # 電池は、底板を開けて最後につなぐ。口は横の、中央の側を向く。
            'J2': ('Connector_Generic:Conn_01x02', 'BATTERY', 'Connector_JST:JST_PH_S2B-PH-K_1x02_P2.00mm_Horizontal', {'1': 'CELL', '2': 'GND'}, (17, -18.05, 270)),
        },
        'letters': {'J1': (0, 1.6)},
        'texts': [('LEFT', 14.29, 9.3 - 3.2, 0), ('RIGHT', -14.29, 9.3 - 3.2, 0), ('+', 9.4, -18.05, 0), ('-', 9.4, -16.05, 0), ('BATTERY', 14.5, -12.6, 0)],
    },
}


def wire_holes(name, ref):
    """電線の穴の位置を、番号の順に基板の座標で返す。裏に付けた列は、番号が逆の順に並ぶ。"""
    *_, nets, (x, y, turn, *back) = BOARDS[name]['parts'][ref]
    a, n = math.radians(turn), len(nets)
    steps = [(-1 if back else 1) * (2 * i - (n - 1)) for i in range(n)]
    return [(x + v * math.sin(a), y + v * math.cos(a)) for v in steps]
