"""中央の基板と、左右とつなぐ小さな基板の部品・接続・位置を定義する。

座標は基板ごとに決め、部品面を上から見て右が +x、下が +y である。単位は mm とする。
CASE は、基板の座標をケースの 3D モデルの座標 (x は右、y は奥、z は上) に直す関数である。
"""
import math

from hands import LINKS, PORT_X, dims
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
    'plug@right': lambda x, y: (20 + x, dims.port_y - y, dims.port_z - 1.35),
    'plug@left': lambda x, y: (-20 - x, dims.port_y + y, dims.port_z - 1.35),
    'port@right': lambda x, y: (PORT_X + x, dims.port_y - y, dims.pcb_top + THICKNESS),
    'port@left': lambda x, y: (-PORT_X - x, dims.port_y + y, dims.pcb_top + THICKNESS),
    'sensor': lambda x, y: (x, BALL[0] - SENSOR_FACE * math.cos(TILT) + y * math.sin(TILT),
                            BALL[1] - SENSOR_FACE * math.sin(TILT) - y * math.cos(TILT)),
    'click': lambda x, y: (-x, -115 - y, dims.click_pcb - THICKNESS),
}


def to_board(x, y):
    return ORIGIN[0] + x, ORIGIN[1] + y


def numbered(nets, **extra):
    return {**{str(i + 1): net for i, net in enumerate(nets)}, **extra}


# 手ではんだ付けする抵抗。こて先を当てられるように、端子が外側へ長いものを使う。
R0805_HAND = 'Resistor_SMD:R_0805_2012Metric_Pad1.20x1.40mm_HandSolder'
C0603 = 'Capacitor_SMD:C_0603_1608Metric'
C0805 = 'Capacitor_SMD:C_0805_2012Metric'
R0603 = 'Resistor_SMD:R_0603_1608Metric'
SOT236 = 'Package_TO_SOT_SMD:SOT-23-6'


def wires(count):
    return f'Connector_Generic:Conn_01x{count:02d}', f'portable:WirePads_1x{count:02d}'


def header(name):
    link, (x, y) = LINKS[name]
    return ('Connector_Generic:Conn_01x02', 'TO HAND', 'portable:PinPair_P2.54mm', None, numbered(link), (x, -y, 0))


# 電線でつなぐ端子の、番号ごとのネット。両側の基板で同じ表を使う。
SENSOR_BUS = ['GND', '3V3', 'SCLK', 'SDIO', 'CS', 'MOTION']
PLUG_LINK = ['GND', '3V3', 'INT', 'SDA', 'SCL']
CLICK_LINK = ['GND', 'CELL', 'CLICK_L', 'CLICK_R']


def side_link(side):
    """左右のプラグへ行く電線。割り込みの線は、左右で別の端子につなぐ。電源は、中央から切れる 3.3 V につなぐ。"""
    return [{'INT': f'INT_{side}', '3V3': '3V3_HANDS'}.get(net, net) for net in PLUG_LINK]


# 中央のモジュールの端子。センサーの速い信号は、無線の感度に影響しにくい P0.04 と P0.05 に割り当てる。
CENTRE_PINS = {'D0': 'INT_L', 'D1': 'CLICK_L', 'D2': 'CLICK_R', 'D3': 'CS', 'D4': 'SCLK', 'D5': 'SDIO', 'D6': 'MOTION',
               'D7': 'HANDS_OFF', 'D8': 'SDA', 'D9': 'SCL', 'D10': 'INT_R'}
MODULE = {str(n): CENTRE_PINS.get(name) for name, n in XIAO.items()}
MODULE.update({str(XIAO[n]): net for n, net in (('3V3', '3V3'), ('GND', 'GND'), ('VBUS', 'VBUS'), ('RST', 'RST'), ('BAT+', 'BATT'))})

# 部品は (シンボル, 値, フットプリント, LCSC の番号, 接続, (x, y, 角度))。番号がある部品は JLCPCB に実装を頼み、無い部品は手ではんだ付けする。
# 型番・寸法・在庫は、2026-12-31 と 2027-01-01 に LCSC・JLCPCB と各社の図面で確かめた。
BOARDS = {
    'centre': {
        'module': 'U1', 'flags': ('GND',),
        'wide': ('CELL', 'BATT', '3V3', '3V3_HANDS'),
        # 配線プログラムに渡す指定。意味は tools/route/main.go の input に書いてある。
        'title': '中央の主基板', 'mark': 'CENTRE rev 0.2', 'mark_at': (-11, 31.5, 0),
        'outline': [(-25.2, 10, 0.5), (-20.2, 10, 0.5), (-20.2, 0.95, 0.5), (-10.2, 0.95, 0.3), (-10.2, 0.3, 0.3),
                    (10.2, 0.3, 0.3), (10.2, 0.95, 0.3), (20.2, 0.95, 0.5), (20.2, 10, 0.5), (24.4, 10, 0.5),
                    (24.4, 33.2, 1), (-25.2, 33.2, 1)],
        'screws': [(-22, 12.4), (22, 12.4), (21.6, 30.4)],
        'parts': {
            # モジュールの USB-C の口を後ろの面へ向け、PC につなぐ口として使う。
            'U1': ('portable:XIAO_nRF52840', 'XIAO nRF52840', 'portable:XIAO_nRF52840', None, MODULE, (0, -dims.module_y, 90)),
            # 電池の電流は Q1 が通す。スイッチは Q1 のゲートを GND につなぐだけで、数 uA しか流れない。
            'SW1': ('Switch:SW_SPDT', 'POWER', 'portable:SW_Slide_SK-12D11VG3', None, {'2': 'PWR_GATE', '1': 'GND', '3': None}, (dims.main_switch_x, -dims.switch_y, 180)),
            # Q1 のソースは電池の側に置く。逆にすると、Q1 の中のダイオードを通って、切っていても電池が減る。
            'Q1': ('Transistor_FET:Q_PMOS_GSD', 'IRLML6402', 'portable:SOT-23_Long', None, {'1': 'PWR_GATE', '2': 'CELL', '3': 'BATT'}, (-14, 15.5, 180)),
            # USB-C をつないでいる間は、スイッチを切っていても Q2 が Q1 を入れる。そのため、満充電まで充電できる。
            'Q2': ('Transistor_FET:Q_NMOS_GSD', '2N7002K', 'portable:SOT-23_Long', None, {'1': 'VBUS', '2': 'GND', '3': 'PWR_GATE'}, (14.34, 9.2, 0)),
            'R1': ('Device:R', '1M', R0805_HAND, None, {'1': 'CELL', '2': 'PWR_GATE'}, (-14.39, 19.6, 0)),
            # USB-C を抜いた後に、モジュールの中のダイオードから漏れる電流で Q2 が入ったままになるのを防ぐ。
            'R2': ('Device:R', '10k', R0805_HAND, None, {'1': 'VBUS', '2': 'GND'}, (14.41, 19.9, 0)),
            # 左右の IC が固まったときに、D7 を H にして左右の電源だけを切る。D7 が何も出していない間は、R3 が Q3 を入れておく。
            'Q3': ('Transistor_FET:Q_PMOS_GSD', 'IRLML6402', 'portable:SOT-23_Long', None, {'1': 'HANDS_OFF', '2': '3V3', '3': '3V3_HANDS'}, (14.2, 24.6, 90)),
            'R3': ('Device:R', '10k', R0805_HAND, None, {'1': 'HANDS_OFF', '2': 'GND'}, (11, 26.2, 270)),
            'SW2': ('Switch:SW_Push', 'RESET', 'portable:SW_Tact_THBP07-043', None, {'1': 'RST', '2': 'GND'}, (dims.main_reset_x, -dims.main_reset_y, 180)),
            'J1': ('Connector_Generic:Conn_01x06', 'TO SENSOR', 'portable:JST_ZH_S6B-ZR-3.4_1x06_Horizontal', None, numbered(SENSOR_BUS), (4, 29.2, 0)),
            # ここから先は電線を直接はんだ付けする。
            'J2': (wires(5)[0], 'TO RIGHT PLUG', wires(5)[1], None, numbered(side_link('R')), (17.5, 26, 0)),
            'J3': (wires(5)[0], 'TO LEFT PLUG', wires(5)[1], None, numbered(side_link('L')), (-17.5, 26, 180)),
            'J4': (wires(4)[0], 'TO CLICK', wires(4)[1], None, numbered(CLICK_LINK), (-21.5, 21.5, 0)),
        },
        # 2 種類のトランジスターは形が同じなので、型番の数字を印刷して取り違えを防ぐ。
        'texts': [('RIGHT', 19.6, 26, 90), ('LEFT', -15.4, 26, 90), ('CLICK', -23.6, 21.5, 90), ('SENSOR', 4, 26.2, 0),
                  ('6402', -14.6, 12.3, 0), ('7002', 14.34, 6.7, 0), ('6402', 14.2, 27.7, 0), ('1M', -14.39, 21.1, 0), ('10k', 14.41, 18.4, 0), ('10k', 11, 23.6, 0)],
    },
    'plug': {
        # 広い所の前の縁がケースの壁に掛かり、プラグが抜けるのを止める。基板ごと上下左右に約 0.4 mm 動く。
        'wide': ('3V3', 'VPLUG', 'FEED'),
        # 静電気の保護部品は、線が端子を通り抜けるようにつなぐ。枝の先に付けると効きが落ちる。
        'chains': {'SDA': ['J1.A6', 'U1.3', 'U1.4', 'J2.4'], 'SCL': ['J1.A7', 'U1.1', 'U1.6', 'J2.5']},
        'drops': ('U1.2',),
        'seed': 7,
        'title': 'プラグ基板 (右手用・左手用で共用)', 'mark': 'PLUG rev 0.2', 'mark_at': (-1, 0, 0), 'mark_back': True,
        'outline': [(-8.7, -6, 0.5), (2.7, -6, 0.6), (2.7, -9.4, 0.5), (5.2, -9.4, 0.5), (5.2, -6, 0.6), (7, -6, 0.5),
                    (7, 6, 0.5), (5.2, 6, 0.6), (5.2, 9.4, 0.5), (2.7, 9.4, 0.5), (2.7, 6, 0.6), (-8.7, 6, 0.5)],
        'screws': [],
        'parts': {
            # USB-C の形のプラグに、3.3 V と I2C を通す。USB の信号も 5 V も通らない。
            'J1': ('portable:USB_C_Plug_12P', 'TYPE-C-31-G-10', 'portable:USB_C_Plug_HRO_TYPE-C-31-G-10', 'C5370430',
                   {'A1': 'GND', 'B12': 'GND', 'SH': 'GND', 'A4': 'VPLUG', 'B9': 'VPLUG', 'A6': 'SDA', 'A7': 'SCL', 'A5': 'CC1', 'B5': 'CC2',
                    'A10': None, 'A11': None, 'B2': None, 'B3': None}, (3.55, 0, 90)),
            'J2': (wires(5)[0], 'TO CENTRE', wires(5)[1], None, numbered(PLUG_LINK), (-7.4, 0, 0)),
            # D1 は、ほかの機器の 5 V が中央の 3.3 V へ流れ込むのを止める。R1 は、短絡したときの電流を約 30 mA に抑える。
            'D1': ('Device:D_Schottky', 'B5819W', 'Diode_SMD:D_SOD-123', 'C8598', {'2': '3V3', '1': 'FEED'}, (-3.9, -4.7, 180)),
            'R1': ('Device:R', '100', R0603, 'C22775', {'1': 'FEED', '2': 'VPLUG'}, (-1.87, -2.8, 0)),
            'U1': ('portable:USBLC6-2SC6', 'USBLC6-2SC6', SOT236, 'C7519',
                   {'1': 'SCL', '2': 'GND', '3': 'SDA', '4': 'SDA', '5': 'VPLUG', '6': 'SCL'}, (-3.0, 0, 180)),
            # I2C のプルアップ。左右のプラグ基板の分が並列になり、合わせて約 2.35 kΩ になる。
            'R2': ('Device:R', '4.7k', R0603, 'C23162', {'1': 'SDA', '2': '3V3'}, (-4.88, 2.5, 0)),
            'R3': ('Device:R', '4.7k', R0603, 'C23162', {'1': 'SCL', '2': '3V3'}, (-4.88, 4.05, 0)),
            # 割り込みの線は、CC の 2 つの端子へ別々の抵抗でつなぐ。延長ケーブルには片方しか通らない物や、片方を約 1 kΩ で GND につないだ物がある。
            # 2 つを直接つなぐと、その 1 kΩ に引かれて読めなくなる。
            'R4': ('Device:R', '1k', R0603, 'C21190', {'1': 'INT', '2': 'CC1'}, (-4.88, -2.8, 0)),
            'R5': ('Device:R', '1k', R0603, 'C21190', {'1': 'INT', '2': 'CC2'}, (-1.87, 2.6, 0)),
        },
        'texts': [],
    },
    'port': {
        # 左右の基板の表に重ねる。左手では 180 度回して使う。
        # 3 組の穴にピンヘッダーを通し、左右の基板と一緒にはんだ付けする。
        # 右の小さな張り出しは、J1 の A6 と B6 を接点の外側でつなぐためにある。
        'wide': ('VDD',),
        'chains': {'SDA': ['J1.B6', 'U1.1', 'U1.6', 'J3.1'], 'SCL': ['J1.B7', 'U1.3', 'U1.4', 'J3.2']},
        'drops': ('U1.2',),
        'seed': 12,
        'title': '口の基板 (右手用・左手用で共用)', 'mark': 'PORT rev 0.2', 'mark_at': (0.6, 0, 90), 'mark_back': True,
        'outline': [(-2.3, -9, 0.4), (-1.45, -9, 0.4), (-1.45, -16.4, 0.5), (5.1, -16.4, 0.5), (5.1, -2.2, 0.3), (5.8, -2.2, 0.3), (5.8, 2.2, 0.3), (5.1, 2.2, 0.3),
                    (5.1, 12.7, 0.5), (-1.45, 12.7, 0.5), (-1.45, 9, 0.4), (-2.3, 9, 0.4)],
        'screws': [],
        'parts': {
            # CC に 5.1 kΩ を付けないので、USB-C どうしのケーブルをつないでも、充電器や PC は 5 V を出さない見込みである。
            'J1': ('Connector:USB_C_Receptacle_USB2.0_16P', 'USB-C', 'Connector_USB:USB_C_Receptacle_HRO_TYPE-C-31-M-12', 'C165948',
                   {**{p: 'GND' for p in ('A1', 'A12', 'B1', 'B12', 'SH')}, **{p: 'VDD' for p in ('A4', 'A9', 'B4', 'B9')},
                    'A5': 'CC1', 'B5': 'CC2', 'A6': 'SDA', 'B6': 'SDA', 'A7': 'SCL', 'B7': 'SCL', 'A8': None, 'B8': None}, (0, 0, 270)),
            'J2': header('J1'), 'J3': header('J2'), 'J4': header('J3'),
            'U1': ('portable:USBLC6-2SC6', 'USBLC6-2SC6', SOT236, 'C7519',
                   {'1': 'SDA', '2': 'GND', '3': 'SCL', '4': 'SCL', '5': 'VDD', '6': 'SDA'}, (1.0, -8.1, 90)),
            'C1': ('Device:C', '100nF', C0603, 'C14663', {'1': 'VDD', '2': 'GND'}, (4.2, -8.1, 90)),
            # 外したときや中央が電源を切ったときに、左右の基板のコンデンサー (1 uF) と C1 に残った電気を約 2 秒で抜く。残っていると、IC が正しく初期化されないことがある。
            'R3': ('Device:R', '510k', R0603, 'C23192', {'1': 'VDD', '2': 'GND'}, (4.2, 10.9, 270)),
            # 割り込みの線を、CC の 2 つの端子へ別々の抵抗でつなぐ。理由はプラグ基板の R4 と R5 と同じである。
            'R1': ('Device:R', '150', R0603, 'C22808', {'2': 'CC1', '1': 'INT'}, (1.6, 11.7, 0)),
            'R2': ('Device:R', '150', R0603, 'C22808', {'2': 'CC2', '1': 'INT'}, (1.6, 10.2, 0)),
        },
        'texts': [],
    },
    'sensor': {
        # 原点はセンサーの光学中心である。上の帯は、センサーのすぐ近くにコンデンサーを置くためにある。
        # 下の帯は、センサーの足から線を引き出すためにある。
        # 仕様書は、CP・CN・VCP の線を 5 mm 未満、幅 0.5 mm より太くするように求めている。
        'wide': ('CP', 'CN', 'VCP', 'VCSEL', '1V8', '3V3'),
        'title': 'センサー基板', 'mark': 'SENSOR\nrev 0.2', 'mark_at': (-10, 5, 0),
        'outline': [(-18.8, -9.3, 0.8), (17.7, -9.3, 0.8), (17.7, 7.3, 0.8), (-18.8, 7.3, 0.8)],
        'screws': [(-9.6, 0), (15.1, -0.6)],
        'parts': {
            # 回路は仕様書の図 6 と siderakb/pmw3610-pcb (CERN-OHL-P v2) を参考にした。
            'U1': ('portable:PMW3610DM-SUDU', 'PMW3610DM-SUDU', 'portable:PMW3610DM-SUDU', None,
                   {'1': 'VCSEL', '2': 'SDIO', '3': 'SCLK', '4': None, '5': 'CS', '6': '3V3', '7': 'NRESET', '8': 'MOTION', '9': 'VCP', '10': 'VCSEL',
                    '11': 'GND', '12': 'CP', '13': 'CN', '14': '1V8', '15': 'XYLASER', '16': 'XYLASER'}, (0, 0, 180)),
            'U2': ('portable:XC6206P182MR', 'XC6206P182MR', 'Package_TO_SOT_SMD:SOT-23', 'C21659', {'1': 'GND', '2': '1V8', '3': '3V3'}, (-10.1, -6.9, 180)),
            'C1': ('Device:C', '4.7uF', C0805, 'C1779', {'1': '1V8', '2': 'GND'}, (-2.95, -7.6, 180)),
            'C2': ('Device:C', '100nF', C0603, 'C14663', {'1': '1V8', '2': 'GND'}, (0.6, -7.6, 0)),
            'C3': ('Device:C', '100nF', C0603, 'C14663', {'1': '3V3', '2': 'GND'}, (13, 3.6, 270)),
            'C4': ('Device:C', '100nF', C0603, 'C14663', {'1': 'CN', '2': 'CP'}, (3.95, -7.6, 0)),
            'C5': ('Device:C', '10nF', C0603, 'C57112', {'1': 'GND', '2': 'VCSEL'}, (7.3, -7.6, 0)),
            'C6': ('Device:C', '10uF', C0805, 'C95841', {'1': 'VCP', '2': 'GND'}, (14.2, -7.4, 0)),
            'C7': ('Device:C', '10nF', C0603, 'C57112', {'1': 'VCP', '2': 'GND'}, (13.45, -4.3, 0)),
            'C8': ('Device:C', '1uF', C0603, 'C15849', {'1': '3V3', '2': 'GND'}, (-14.1, -7.6, 180)),
            'C9': ('Device:C', '1uF', C0603, 'C15849', {'1': '1V8', '2': 'GND'}, (-7, -7.55, 90)),
            'R1': ('Device:R', '10k', R0603, 'C25804', {'1': '3V3', '2': 'NRESET'}, (16.7, 3.6, 270)),
            # 仕様書は電源が 1 ms 以上かけて立ち上がることを求めているが、U2 の出力はそれより速い見込みである。
            # R1 と C10 で NRESET を約 1 ms 遅らせ、電源が落ち着くまでセンサーを止めておく。
            'C10': ('Device:C', '100nF', C0603, 'C14663', {'1': 'NRESET', '2': 'GND'}, (14.85, 3.6, 90)),
            'J1': (wires(6)[0], 'TO CENTRE', wires(6)[1], None, numbered(SENSOR_BUS), (-16.6, 0, 0)),
        },
        'texts': [],
    },
    'click': {
        # 部品面はケースの下を向く。スイッチは反対の面から差す。
        # 後ろの広い所は、電池と電線をつなぐためにある。反対の面に出るはんだが、クリックキーの板に当たらない所に置く。
        'wide': ('CELL',),
        'title': 'クリック基板', 'mark': 'CLICK rev 0.2', 'mark_at': (0, -9.5, 0),
        'outline': [(-37, 7.4, 1), (-37, 0.8, 1), (-31, -8.4, 1), (-20, -8.4, 1), (-20, -20.1, 1), (20, -20.1, 1), (20, -8.4, 1), (31, -8.4, 1), (37, 0.8, 1), (37, 7.4, 1)],
        'screws': [(34, 3), (-34, 3), (0, -14.6)],
        'parts': {
            'SW1': ('Switch:SW_Push', 'LEFT CLICK', 'portable:SW_ChocV2_Hotswap', None, {'1': 'CLICK_L', '2': 'GND'}, (14.29, 0, 0)),
            'SW2': ('Switch:SW_Push', 'RIGHT CLICK', 'portable:SW_ChocV2_Hotswap', None, {'1': 'CLICK_R', '2': 'GND'}, (-14.29, 0, 0)),
            'J1': (wires(4)[0], 'TO CENTRE', wires(4)[1], None, numbered(CLICK_LINK), (9, -17.8, 90)),
            # 電池は、底板を開けて最後につなぐ。口は横を向く。
            'J2': ('Connector_Generic:Conn_01x02', 'BATTERY', 'Connector_JST:JST_PH_S2B-PH-K_1x02_P2.00mm_Horizontal', None, {'1': 'CELL', '2': 'GND'}, (-6, -18.05, 270)),
        },
        'texts': [('LEFT', 14.29, 9.3 - 3.2, 0), ('RIGHT', -14.29, 9.3 - 3.2, 0), ('+', -3.2, -18.4, 0), ('-', -3.2, -15.8, 0), ('BATTERY', -12, -12.6, 0)],
    },
}
