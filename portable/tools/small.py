"""中央の基板と、左右とつなぐ小さな基板の部品・接続・位置を定義する。

座標は基板ごとに決め、部品面を上から見て右が +x、下が +y である。単位は mm とする。
CASE は、基板の座標をケースの 3D モデルの座標 (x は右、y は奥、z は上) に直す関数である。
"""
import math

from hands import dims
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
    'plug@right': lambda x, y: (20 + x, dims.port_y + y, dims.plug_z),
    'plug@left': lambda x, y: (-20 - x, dims.port_y - y, dims.plug_z),
    'sensor': lambda x, y: (x, BALL[0] - SENSOR_FACE * math.cos(TILT) + y * math.sin(TILT),
                            BALL[1] - SENSOR_FACE * math.sin(TILT) - y * math.cos(TILT)),
    'click': lambda x, y: (-x, -115 - y, dims.click_pcb - THICKNESS),
}


def to_board(x, y):
    return ORIGIN[0] + x, ORIGIN[1] + y


def numbered(nets, **extra):
    return {**{str(i + 1): net for i, net in enumerate(nets)}, **extra}


C0603 = 'Capacitor_SMD:C_0603_1608Metric'
C0805 = 'Capacitor_SMD:C_0805_2012Metric'
R0603 = 'Resistor_SMD:R_0603_1608Metric'
SOT23 = 'Package_TO_SOT_SMD:SOT-23'
SOT236 = 'Package_TO_SOT_SMD:SOT-23-6'

# 基板どうしは、0.5 mm ピッチ 6 極の FFC でつなぐ。両端の接点が同じ面にある物 (A タイプ) を使う。
# コネクター (JUSHUO AFC07-S06FCA-00) の接点は基板の側にある。4 本とも、ケーブルを折り返さずに前後へまっすぐ通す。
# フットプリントの原点から、閉じたふたの先までは 3.65 mm、端子の先までは 2.25 mm である。
FFC = ('Connector_Generic_MountingPin:Conn_01x06_MountingPin', 'Connector_FFC-FPC:Jushuo_AFC07-S06FCA-00_1x6-1MP_P0.50_Horizontal', 'C262553')
LATCH = 3.65
# ケーブルの中心の x。FFC は横に曲がらないので、両端のコネクターを同じ x に置く。
# 配線プログラムの格子に端子が乗るように、0.25 mm の倍数にする。
SENSOR_X, CLICK_X = -10.75, 6.5
PLUG_X = -3.25  # プラグ基板の座標

# ケーブルの心線のネット。ケースの座標で x の小さい方から並べる。
SENSOR_BUS = ['GND', '3V3', 'SCLK', 'SDIO', 'CS', 'MOTION']
PLUG_LINK = ['GND', 'VPLUG', 'CC1', 'SDA', 'SCL', 'CC2']
CLICK_LINK = ['GND', 'CELL', 'CELL', 'CLICK_L', 'CLICK_R', 'GND']


def ffc(value, nets, at, flip=False):
    """FFC のコネクター。主基板 (flip) では裏に付くため、1 番が x の大きい側に来て、番号の並びが相手の基板と逆になる。"""
    return FFC[0], value, FFC[1], FFC[2], numbered(nets[::-1] if flip else nets, MP='GND'), at


def side_link(side):
    """左右のプラグへ行く心線。I2C の 2 本は左右で共有し、ほかは左右で別のネットにする。"""
    return [net if net in ('GND', 'SDA', 'SCL') else f'{net}_{side}' for net in PLUG_LINK]


def side_parts(side, refs, places):
    """左右のプラグへ行く線に入れる部品。ほかの機器の 5 V が中央の 3.3 V へ流れ込むのをダイオードで止め、短絡したときの電流を 100 Ω で約 30 mA に抑える。

    割り込みの線は、CC の 2 つの端子へ別々の抵抗でつなぐ。延長ケーブルには片方しか通らない物や、片方を約 1 kΩ で GND につないだ物がある。
    2 つを直接つなぐと、その 1 kΩ に引かれて読めなくなる。
    """
    (diode, feed, cc1, cc2), (at_diode, at_feed, at_cc1, at_cc2) = refs, places
    return {
        diode: ('Device:D_Schottky', 'B5819W', 'Diode_SMD:D_SOD-123', 'C8598', {'2': '3V3_HANDS', '1': f'FEED_{side}'}, (*at_diode, True)),
        feed: ('Device:R', '100', R0603, 'C22775', {'1': f'FEED_{side}', '2': f'VPLUG_{side}'}, (*at_feed, True)),
        cc1: ('Device:R', '1k', R0603, 'C21190', {'1': f'INT_{side}', '2': f'CC1_{side}'}, (*at_cc1, True)),
        cc2: ('Device:R', '1k', R0603, 'C21190', {'1': f'INT_{side}', '2': f'CC2_{side}'}, (*at_cc2, True)),
    }


# 中央のモジュールの端子。センサーの速い信号は、無線の感度に影響しにくい P0.04 と P0.05 に割り当てる。
CENTRE_PINS = {'D0': 'INT_L', 'D1': 'CLICK_L', 'D2': 'CLICK_R', 'D3': 'CS', 'D4': 'SCLK', 'D5': 'SDIO', 'D6': 'MOTION',
               'D7': 'HANDS_OFF', 'D8': 'SDA', 'D9': 'SCL', 'D10': 'INT_R'}
MODULE = {str(n): CENTRE_PINS.get(name) for name, n in XIAO.items()}
MODULE.update({str(XIAO[n]): net for n, net in (('3V3', '3V3'), ('GND', 'GND'), ('VBUS', 'VBUS'), ('RST', 'RST'), ('BAT+', 'BATT'))})

# 部品は (シンボル, 値, フットプリント, LCSC の番号, 接続, (x, y, 角度) か (x, y, 角度, 裏に付けるか))。
# 番号がある部品は JLCPCB に実装を頼み、無い部品は手ではんだ付けする。
# 型番・寸法・在庫は、2026-12-31 から 2027-01-02 に LCSC・JLCPCB と各社の図面で確かめた。
BOARDS = {
    'centre': {
        # 手ではんだ付けする部品は表に、JLCPCB に頼む部品は裏に付ける。FFC は、基板をケースに留めた後に、底の側から差せる。
        'module': 'U1', 'flags': ('GND',),
        'wide': ('CELL', 'BATT', '3V3', '3V3_HANDS', 'VPLUG_R', 'VPLUG_L', 'FEED_R', 'FEED_L'),
        # 配線プログラムに渡す指定。意味は tools/route/main.go の input に書いてある。
        'title': '中央の主基板', 'mark': 'CENTRE rev 0.3', 'mark_at': (-14.5, 28.5, 0),
        # 後ろの USB-C の口を壁の穴へ通すため、基板を手前へ 1.7 mm 以上ずらして入れる。手前の縁は、そのときプラグ基板のコネクターに当たらない位置にする。
        # 手前の細い張り出しは、クリック基板への FFC が長さ 76 mm で届くようにするためにある。
        'outline': [(-25.2, 10, 0.5), (-20.2, 10, 0.5), (-20.2, 0.95, 0.5), (-10.2, 0.95, 0.3), (-10.2, 0.3, 0.3),
                    (10.2, 0.3, 0.3), (10.2, 0.95, 0.3), (20.2, 0.95, 0.5), (20.2, 10, 0.5), (24.4, 10, 0.5),
                    (24.4, 30.3, 1), (11, 30.3, 1), (11, 38.8, 1), (2, 38.8, 1), (2, 30.3, 1), (-25.2, 30.3, 1)],
        'screws': [(-22.2, 18.4), (22.2, 18.4), (21.4, 28.2)],
        'parts': {
            # モジュールの USB-C の口を後ろの面へ向け、PC につなぐ口として使う。
            'U1': ('portable:XIAO_nRF52840', 'XIAO nRF52840', 'portable:XIAO_nRF52840', None, MODULE, (0, -dims.module_y, 90)),
            # 電池の電流は Q1 が通す。スイッチは Q1 のゲートを GND につなぐだけで、数 uA しか流れない。
            'SW1': ('Switch:SW_SPDT', 'POWER', 'portable:SW_Slide_SK-12D11VG3', None, {'2': 'PWR_GATE', '1': 'GND', '3': None}, (dims.main_switch_x, -dims.switch_y, 180)),
            # Q1 のソースは電池の側に置く。逆にすると、Q1 の中のダイオードを通って、切っていても電池が減る。
            'Q1': ('Transistor_FET:Q_PMOS_GSD', 'AO3401A', SOT23, 'C15127', {'1': 'PWR_GATE', '2': 'CELL', '3': 'BATT'}, (-0.4, 9.4, 0, True)),
            # USB-C をつないでいる間は、スイッチを切っていても Q2 が Q1 を入れる。そのため、満充電まで充電できる。
            'Q2': ('Transistor_FET:Q_NMOS_GSD', '2N7002', SOT23, 'C8545', {'1': 'VBUS', '2': 'GND', '3': 'PWR_GATE'}, (4.6, 3.9, 0, True)),
            'R1': ('Device:R', '1M', R0603, 'C22935', {'1': 'CELL', '2': 'PWR_GATE'}, (-0.4, 12.4, 0, True)),
            # USB-C を抜いた後に、モジュールの中のダイオードから漏れる電流で Q2 が入ったままになるのを防ぐ。
            'R2': ('Device:R', '10k', R0603, 'C25804', {'1': 'VBUS', '2': 'GND'}, (0.6, 6.2, 0, True)),
            # 左右の IC が固まったときに、D7 を H にして左右の電源だけを切る。D7 が何も出していない間は、R3 が Q3 を入れておく。
            'Q3': ('Transistor_FET:Q_PMOS_GSD', 'AO3401A', SOT23, 'C15127', {'1': 'HANDS_OFF', '2': '3V3', '3': '3V3_HANDS'}, (4.6, 8.0, 180, True)),
            'R3': ('Device:R', '10k', R0603, 'C25804', {'1': 'HANDS_OFF', '2': 'GND'}, (4.6, 10.8, 0, True)),
            # I2C のプルアップ。左右の電源と同じ所につなぎ、左右を切ったときに信号の線から電気が回り込まないようにする。
            'R4': ('Device:R', '2.2k', R0603, 'C4190', {'1': 'SDA', '2': '3V3_HANDS'}, (4.6, 12.5, 0, True)),
            'R5': ('Device:R', '2.2k', R0603, 'C4190', {'1': 'SCL', '2': '3V3_HANDS'}, (4.6, 14.2, 0, True)),
            **side_parts('R', ('D1', 'R6', 'R7', 'R8'), ((12.2, 17.3, 0), (12.2, 19.5, 0), (12.2, 21.2, 0), (12.2, 22.9, 0))),
            **side_parts('L', ('D2', 'R9', 'R10', 'R11'), ((-4.4, 27, 180), (-4.4, 29.2, 180), (-0.4, 26.4, 180), (-0.4, 28.1, 180))),
            'SW2': ('Switch:SW_Push', 'RESET', 'portable:SW_Tact_THBP07-043', None, {'1': 'RST', '2': 'GND'}, (dims.main_reset_x, -dims.main_reset_y, 180)),
            'J1': ffc('TO SENSOR', SENSOR_BUS, (SENSOR_X, 22.5 - LATCH, 180, True), flip=True),
            'J2': ffc('TO RIGHT PLUG', side_link('R'), (20 + PLUG_X, 14.8 - LATCH, 180, True), flip=True),
            'J3': ffc('TO LEFT PLUG', side_link('L'), (-20 - PLUG_X, 14.8 - LATCH, 180, True), flip=True),
            'J4': ffc('TO CLICK', CLICK_LINK, (CLICK_X, 39 - LATCH, 180, True), flip=True),
        },
        'texts': [('RIGHT', 16.6, 16.6, 0, True), ('LEFT', -16.6, 16.6, 0, True), ('CLICK', 6.5, 31.4, 0, True), ('SENSOR', -10.7, 28.5, 0, True)],
    },
    'plug': {
        # 耳 (前後に出た所) の外側の縁がケースの壁に、内側の縁が底板の柱に掛かり、抜き差しの力を受ける。基板ごと上下左右に約 0.4 mm 動く。
        'wide': ('VPLUG',),
        # 静電気の保護部品は、線が端子を通り抜けるようにつなぐ。枝の先に付けると効きが落ちる。
        'chains': {'SDA': ['J1.A6', 'U1.3', 'U1.4', 'J2.4', 'J3.4'], 'SCL': ['J1.A7', 'U1.1', 'U1.6', 'J2.5', 'J3.5']},
        'drops': ('U1.2',),
        'seed': 7,
        'title': 'プラグ基板 (右手用・左手用で共用)', 'mark': 'PLUG rev 0.3', 'mark_at': (-1, 0, 90), 'mark_back': True,
        'outline': [(-7.8, -9.4, 0.5), (1, -9.4, 0.5), (1, -6, 1), (3.05, -6, 1), (3.05, -9.4, 0.5), (5.2, -9.4, 0.5), (5.2, -6, 1), (7, -6, 0.5),
                    (7, 6, 0.5), (5.2, 6, 1), (5.2, 9.4, 0.5), (3.05, 9.4, 0.5), (3.05, 6, 1), (1, 6, 1), (1, 9.4, 0.5), (-7.8, 9.4, 0.5)],
        'screws': [],
        'parts': {
            # USB-C の形のプラグに、3.3 V と I2C を通す。USB の信号も 5 V も通らない。
            'J1': ('portable:USB_C_Plug_12P', 'TYPE-C-31-G-10', 'portable:USB_C_Plug_HRO_TYPE-C-31-G-10', 'C5370430',
                   {'A1': 'GND', 'B12': 'GND', 'SH': 'GND', 'A4': 'VPLUG', 'B9': 'VPLUG', 'A6': 'SDA', 'A7': 'SCL', 'A5': 'CC1', 'B5': 'CC2',
                    'A10': None, 'A11': None, 'B2': None, 'B3': None}, (3.55, 0, 90)),
            # 同じ基板を右手用と、180 度回した左手用に使う。コネクターは主基板を向く側だけに付ける。右手用は J2、左手用は J3 である。
            'J2': ffc('TO CENTRE (RIGHT)', PLUG_LINK, (PLUG_X, 9.7 - LATCH, 0)),
            'J3': ffc('TO CENTRE (LEFT)', PLUG_LINK, (PLUG_X, LATCH - 9.7, 180)),
            'U1': ('portable:USBLC6-2SC6', 'USBLC6-2SC6', SOT236, 'C7519',
                   {'1': 'SCL', '2': 'GND', '3': 'SDA', '4': 'SDA', '5': 'VPLUG', '6': 'SCL'}, (-3.4, 0, 180)),
        },
        # コネクターの付いた側の裏に、どちらの手のプラグかが読める。
        'texts': [('RIGHT', PLUG_X, 7.6, 0, True), ('LEFT', PLUG_X, -7.6, 180, True)],
    },
    'sensor': {
        # 原点はセンサーの光学中心である。上の帯は、センサーのすぐ近くにコンデンサーを置くためにある。
        # 下の帯は、センサーの足から線を引き出すためにある。
        # 仕様書は、CP・CN・VCP の線を 5 mm 未満、幅 0.5 mm より太くするように求めている。
        'wide': ('CP', 'CN', 'VCP', 'VCSEL', '1V8', '3V3'),
        'title': 'センサー基板', 'mark': 'SENSOR 0.3', 'mark_at': (-15.4, 2.7, 90),
        'outline': [(-16.2, -9.3, 0.8), (17.7, -9.3, 0.8), (17.7, 7.3, 0.8), (-16.2, 7.3, 0.8)],
        'screws': [(-9.6, -3.25), (15.1, -0.6)],
        'parts': {
            # 回路は仕様書の図 6 と siderakb/pmw3610-pcb (CERN-OHL-P v2) を参考にした。
            'U1': ('portable:PMW3610DM-SUDU', 'PMW3610DM-SUDU', 'portable:PMW3610DM-SUDU', None,
                   {'1': 'VCSEL', '2': 'SDIO', '3': 'SCLK', '4': None, '5': 'CS', '6': '3V3', '7': 'NRESET', '8': 'MOTION', '9': 'VCP', '10': 'VCSEL',
                    '11': 'GND', '12': 'CP', '13': 'CN', '14': '1V8', '15': 'XYLASER', '16': 'XYLASER'}, (0, 0, 180)),
            'U2': ('portable:XC6206P182MR', 'XC6206P182MR', SOT23, 'C21659', {'1': 'GND', '2': '1V8', '3': '3V3'}, (-13.7, -6.9, 180)),
            'C1': ('Device:C', '4.7uF', C0805, 'C1779', {'1': '1V8', '2': 'GND'}, (-2.95, -7.6, 180)),
            'C2': ('Device:C', '100nF', C0603, 'C14663', {'1': '1V8', '2': 'GND'}, (0.6, -7.6, 0)),
            'C3': ('Device:C', '100nF', C0603, 'C14663', {'1': '3V3', '2': 'GND'}, (13, 3.6, 270)),
            'C4': ('Device:C', '100nF', C0603, 'C14663', {'1': 'CN', '2': 'CP'}, (3.95, -7.6, 0)),
            'C5': ('Device:C', '10nF', C0603, 'C57112', {'1': 'GND', '2': 'VCSEL'}, (7.3, -7.6, 0)),
            'C6': ('Device:C', '10uF', C0805, 'C95841', {'1': 'VCP', '2': 'GND'}, (14.2, -7.4, 0)),
            'C7': ('Device:C', '10nF', C0603, 'C57112', {'1': 'VCP', '2': 'GND'}, (13.45, -4.3, 0)),
            'C8': ('Device:C', '1uF', C0603, 'C15849', {'1': '3V3', '2': 'GND'}, (-14.2, -4.3, 180)),
            'C9': ('Device:C', '1uF', C0603, 'C15849', {'1': '1V8', '2': 'GND'}, (-9.9, -7.9, 180)),
            'R1': ('Device:R', '10k', R0603, 'C25804', {'1': '3V3', '2': 'NRESET'}, (16.7, 3.6, 270)),
            # 仕様書は電源が 1 ms 以上かけて立ち上がることを求めているが、U2 の出力はそれより速い見込みである。
            # R1 と C10 で NRESET を約 1 ms 遅らせ、電源が落ち着くまでセンサーを止めておく。
            'C10': ('Device:C', '100nF', C0603, 'C14663', {'1': 'NRESET', '2': 'GND'}, (14.85, 3.6, 90)),
            'J1': ffc('TO CENTRE', SENSOR_BUS, (SENSOR_X, 5.7 - LATCH, 0)),
        },
        'texts': [],
    },
    'click': {
        # 部品面はケースの下を向く。スイッチは反対の面から差す。
        # 後ろの広い所は、電池と FFC をつなぐためにある。反対の面に出るはんだが、クリックキーの板に当たらない所に置く。
        'wide': ('CELL',),
        'title': 'クリック基板', 'mark': 'CLICK rev 0.3', 'mark_at': (9, -10.2, 0),
        'outline': [(-37, 7.4, 1), (-37, 0.8, 1), (-31, -8.4, 1), (-20, -8.4, 1), (-20, -20.1, 1), (20, -20.1, 1), (20, -8.4, 1), (31, -8.4, 1), (37, 0.8, 1), (37, 7.4, 1)],
        'screws': [(34, 3), (-34, 3), (1, -14.6)],
        'parts': {
            'SW1': ('Switch:SW_Push', 'LEFT CLICK', 'portable:SW_ChocV2_Hotswap', None, {'1': 'CLICK_L', '2': 'GND'}, (14.29, 0, 0)),
            'SW2': ('Switch:SW_Push', 'RIGHT CLICK', 'portable:SW_ChocV2_Hotswap', None, {'1': 'CLICK_R', '2': 'GND'}, (-14.29, 0, 0)),
            # 縁より 4.6 mm 内側に置き、ケースの中の仕切りとの間で、ケーブルの固い端をまっすぐ差せるようにする。
            'J1': ffc('TO CENTRE', CLICK_LINK, (-CLICK_X, LATCH - 15.5, 180)),
            # 電池は、底板を開けて最後につなぐ。口は横の、中央の側を向く。
            'J2': ('Connector_Generic:Conn_01x02', 'BATTERY', 'Connector_JST:JST_PH_S2B-PH-K_1x02_P2.00mm_Horizontal', None, {'1': 'CELL', '2': 'GND'}, (17, -18.05, 270)),
        },
        'texts': [('LEFT', 14.29, 9.3 - 3.2, 0), ('RIGHT', -14.29, 9.3 - 3.2, 0), ('+', 9.4, -18.05, 0), ('-', 9.4, -16.05, 0), ('BATTERY', 14.5, -12.6, 0)],
    },
}
