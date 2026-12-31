"""中央の基板と、左右の手に差し込むプラグの基板の部品・接続・位置を定義する。

座標は基板ごとに決め、部品面を上から見て右が +x、下が +y である。単位は mm とする。
CASE は、基板の座標をケースの 3D モデルの座標 (x は右、y は奥、z は上) に直す関数である。
"""
import math

from hands import XIAO, XIAO_GPIO, dims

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
    'sensor': lambda x, y: (x, BALL[0] - SENSOR_FACE * math.cos(TILT) + y * math.sin(TILT),
                            BALL[1] - SENSOR_FACE * math.sin(TILT) - y * math.cos(TILT)),
    'click': lambda x, y: (-x, -115 - y, 10.95),
}


def to_board(x, y):
    return ORIGIN[0] + x, ORIGIN[1] + y


SENSOR_BUS = ['GND', '3V3', 'SCLK', 'SDIO', 'CS', 'MOTION']
# 中央のモジュールの端子。センサーの速い信号は、無線の感度に影響しにくい P0.15 と P0.19 に割り当てる。
CENTRE_PINS = {'D11': 'SCLK', 'D12': 'SDIO', 'D4': 'CS', 'D5': 'MOTION', 'D3': 'CLICK_R', 'D6': 'CLICK_L'}


def numbered(nets, **extra):
    return {**{str(i + 1): net for i, net in enumerate(nets)}, **extra}


C0603 = 'portable:C_0603_1608Metric_Long'
C0805 = 'portable:C_0805_2012Metric_Long'
R0603 = 'portable:R_0603_1608Metric_Long'
SH4 = ('Connector_Generic_MountingPin:Conn_01x04_MountingPin', 'Connector_JST:JST_SH_SM04B-SRSS-TB_1x04-1MP_P1.00mm_Horizontal')
WIRES4 = ('Connector_Generic:Conn_01x04', 'portable:WirePads_1x04')
WIRES6 = ('Connector_Generic:Conn_01x06', 'portable:WirePads_1x06')
CLICK_LINK = ['GND', None, 'CLICK_L', 'CLICK_R']
# 左手のモジュールには電気だけを送る。USB の信号もつなぐと、PC につながる 1 つの口に 2 台のモジュールがぶら下がる。
RIGHT_LINK = ['GND', 'VBUS', 'USB_DM', 'USB_DP']
LEFT_LINK = ['GND', 'VBUS', None, None]
MODULE = {**{str(XIAO[n]): CENTRE_PINS.get(n) for n in XIAO_GPIO}, '12': '3V3', '13': 'GND', '14': 'VBUS_MODULE',
          '24': None, '25': None, '26': 'RST', '27': 'GND', '28': 'VBAT', '29': 'GND'}

# 部品は (シンボル, 値, フットプリント, LCSC の番号, 接続, (x, y, 角度))。番号がある部品は JLCPCB に実装を頼み、無い部品は手ではんだ付けする。
# 型番・寸法・在庫は、2026-12-31 に LCSC・JLCPCB と各社の図面で確かめた。
BOARDS = {
    'centre': {
        'module': 'U2', 'flags': ('GND',),
        'wide': ('VBUS_IN', 'VBUS', 'VBUS_MODULE', 'BATT', 'VBAT'),
        # 配線プログラムに渡す指定。意味は tools/route/main.go の input に書いてある。
        # 静電気の保護部品は、線が端子を通り抜けるようにつなぐ。枝の先に付けると効きが落ちる。
        # USB の同じ信号の端子は J1 に 2 つずつある。D+ を B6、D- を B7 から出すと、2 本が交差せずに U1 へ届く。
        'chains': {'USB_DP': ['J1.B6', 'U1.3', 'U1.4', 'J4.4'], 'USB_DM': ['J1.B7', 'U1.1', 'U1.6', 'J4.3']},
        'drops': ('U1.2',),
        'seed': 62,  # 0 – 149 を試した中で、線の合計が最も短くビアも少なかった
        'title': '中央の主基板', 'mark': 'CENTRE rev 0.1', 'mark_at': (4, 21.5, 0),
        # 後ろの中央の張り出しは、USB-C コネクターの前の足を載せるためにある。
        'outline': [(-25.2, 10, 0.5), (-20.2, 10, 0.5), (-20.2, 0.95, 0.5), (-9.4, 0.95, 0.5), (-9.4, -0.6, 0.5), (-5.6, -0.6, 0.4), (-5.6, -1.35, 0.3),
                    (5.6, -1.35, 0.3), (5.6, -0.6, 0.4), (9.4, -0.6, 0.5), (9.4, 0.95, 0.5), (19.2, 0.95, 0.5), (19.2, 10, 0.5), (24.4, 10, 0.5),
                    (24.4, 33.2, 1), (-25.2, 33.2, 1)],
        'screws': [(-7.8, 8.9), (22, 12.4), (21.6, 30.4)],
        'parts': {
            # 端子の間隔が 0.5 mm で手はんだが難しいため、JLCPCB に実装を頼む。端子は伸ばしていない。
            'J1': ('Connector:USB_C_Receptacle_USB2.0_16P', 'USB-C', 'Connector_USB:USB_C_Receptacle_HRO_TYPE-C-31-M-12', 'C165948',
                   {**{p: 'GND' for p in ('A1', 'A12', 'B1', 'B12', 'SH')}, **{p: 'VBUS_IN' for p in ('A4', 'A9', 'B4', 'B9')},
                    'A5': 'CC1', 'B5': 'CC2', 'A6': 'USB_DP', 'B6': 'USB_DP', 'A7': 'USB_DM', 'B7': 'USB_DM', 'A8': None, 'B8': None}, (0, 0.95, 180)),
            'R1': ('Device:R', '5.1k', R0603, 'C23186', {'1': 'CC1', '2': 'GND'}, (2.9, 8, 90)),
            'R2': ('Device:R', '5.1k', R0603, 'C23186', {'1': 'CC2', '2': 'GND'}, (-2.9, 8, 90)),
            # USB の 2 本の線が交差せずに通り抜けるように、端子 1 – 3 を J1 へ向ける。
            'U1': ('portable:USBLC6-2SC6', 'USBLC6-2SC6', 'portable:SOT-23-6_Long', 'C7519',
                   {'1': 'USB_DM', '2': 'GND', '3': 'USB_DP', '4': 'USB_DP', '5': 'VBUS_IN', '6': 'USB_DM'}, (0, 11, 270)),
            'F1': ('Device:Polyfuse_Small', '500mA', 'portable:Fuse_1206_3216Metric_Long', None, {'1': 'VBUS_IN', '2': 'VBUS'}, (6.8, 11, 270)),
            # 口は左の面を向く。左手を外せば、ケースを閉じたままファームウェアを書き込める。
            'U2': ('portable:XIAO_nRF52840_Plus', 'XIAO nRF52840 Plus', 'portable:XIAO_nRF52840_Plus', None, MODULE, (-14.9, -dims.module_y, 180)),
            # モジュールの口にもケーブルを差したときに、その 5 V が後ろの口や左右の手へ流れ込まないように止める。
            'D1': ('Device:D_Schottky', 'B5819W', 'portable:D_SOD-123_Long', 'C8598', {'2': 'VBUS', '1': 'VBUS_MODULE'}, (-16.5, 9.7, 0)),
            # 電池の電流は Q1 が通す。電源スイッチは Q1 のゲートを GND へつなぐだけで、数 uA しか流れない。左右の手と同じ回路である。
            # 差したプラグの上と、天井に貼る電池や梁との間を空けてある。足は、底板へ差し込む足の頭を避ける。
            'J2': ('Connector_Generic:Conn_01x02', 'BATTERY', 'Connector_JST:JST_PH_B2B-PH-K_1x02_P2.00mm_Vertical', None, {'1': 'BATT', '2': 'GND'}, (14.9, 21.4, 90)),
            'Q1': ('Transistor_FET:Q_PMOS_GSD', 'AO3401A', 'portable:SOT-23_Long', 'C15127', {'1': 'PWR_ON', '2': 'BATT', '3': 'VBAT'}, (13.5, 12, 270)),
            'R3': ('Device:R', '1M', R0603, 'C22935', {'1': 'BATT', '2': 'PWR_ON'}, (16.8, 8, 0)),
            'SW1': ('Switch:SW_SPDT', 'POWER', 'portable:SW_Slide_SK-12D11VG3', None, {'2': 'PWR_ON', '1': 'GND', '3': None}, (dims.main_switch_x, -dims.switch_y, 180)),
            'SW2': ('Switch:SW_Push', 'RESET', 'portable:SW_Tact_THBP07-043', None, {'1': 'RST', '2': 'GND'}, (dims.main_reset_x, -dims.main_reset_y, 180)),
            'J3': ('Connector_Generic:Conn_01x06', 'TO SENSOR', 'portable:JST_ZH_S6B-ZR-3.4_1x06_Horizontal', None, numbered(SENSOR_BUS), (4, 29.2, 0)),
            # ここから先は電線を直接はんだ付けする。もう一方の端に JST SH のプラグが付いた電線を使う。
            'J4': (WIRES4[0], 'TO RIGHT PLUG', WIRES4[1], None, numbered(RIGHT_LINK), (22.6, 23.4, 0)),
            'J5': (WIRES4[0], 'TO LEFT PLUG', WIRES4[1], None, numbered(LEFT_LINK), (19.9, 23.4, 0)),
            'J6': (WIRES4[0], 'TO CLICK', WIRES4[1], None, numbered(CLICK_LINK), (11.2, 25.5, 0)),
        },
        'texts': [('RIGHT', 22.6, 17.2, 90), ('LEFT', 19.9, 17.5, 90), ('CLICK', 11.2, 19.3, 90), ('SENSOR', 4, 26.2, 0), ('+', 14.9, 24.4, 0), ('-', 14.9, 16.4, 0)],
    },
    'plug': {
        # 広い所の前の縁がケースの壁に掛かり、プラグが抜けるのを止める。基板ごと上下左右に約 0.4 mm 動く。
        'wide': ('VBUS', 'VBUS_PLUG'),
        'title': 'プラグ基板 (右手用・左手用で共用)', 'mark': 'PLUG rev 0.1', 'mark_at': (-3.5, 0, 0), 'mark_back': True,
        'outline': [(-8.7, -6, 0.5), (2.7, -6, 0.6), (2.7, -9.4, 0.5), (5.2, -9.4, 0.5), (5.2, -6, 0.6), (7, -6, 0.5),
                    (7, 6, 0.5), (5.2, 6, 0.6), (5.2, 9.4, 0.5), (2.7, 9.4, 0.5), (2.7, 6, 0.6), (-8.7, 6, 0.5)],
        'screws': [],
        'parts': {
            'J1': ('portable:USB_C_Plug_12P', 'TYPE-C-31-G-10', 'portable:USB_C_Plug_HRO_TYPE-C-31-G-10', 'C5370430',
                   {'A1': 'GND', 'B12': 'GND', 'SH': 'GND', 'A4': 'VBUS_PLUG', 'B9': 'VBUS_PLUG', 'A6': 'USB_DP', 'A7': 'USB_DM', 'A5': 'CC', 'B5': None,
                    'A10': None, 'A11': None, 'B2': None, 'B3': None}, (3.55, 0, 90)),
            'J2': (SH4[0], 'TO CENTRE', SH4[1], None, numbered(RIGHT_LINK, MP='GND'), (-5.4, 1.9, 270)),
            # 左右のモジュールが差さっている間だけ、プラグに 5 V を出す。
            # モジュールは CC を抵抗で GND へつないでいる。差さると CC の電圧が下がり、Q1 が 5 V を通す。
            # 向きを逆にすると、Q1 の中のダイオードを通って 5 V が出続ける。中央の側をソース (端子 2) にする。
            'Q1': ('Transistor_FET:Q_PMOS_GSD', 'AO3401A', 'Package_TO_SOT_SMD:SOT-23', 'C15127', {'1': 'CC', '2': 'VBUS', '3': 'VBUS_PLUG'}, (-2.15, -4, 270)),
            # CC はプラグの端子としてむき出しになる。C1 で静電気を受け止め、Q1 のゲートを守る。
            'C1': ('Device:C', '100nF', 'Capacitor_SMD:C_0603_1608Metric', 'C14663', {'1': 'VBUS', '2': 'CC'}, (-4.7, -4, 90)),
            'R1': ('Device:R', '56k', 'Resistor_SMD:R_0603_1608Metric', 'C23206', {'1': 'VBUS', '2': 'CC'}, (-6.27, -4, 90)),
            # 抜いた後に残る電気を逃がす。無いと、Q1 のわずかな漏れでテスターが電圧を示すことがある。
            'R2': ('Device:R', '56k', 'Resistor_SMD:R_0603_1608Metric', 'C23206', {'1': 'VBUS_PLUG', '2': 'GND'}, (-7.84, -4, 90)),
        },
        'texts': [],
    },
    'sensor': {
        # 原点はセンサーの光学中心である。上の帯は、センサーのすぐ近くにコンデンサーを置くためにある。
        # 下の帯は、センサーの足から線を引き出すためにある。ケースの底板の上面より低くなるため、底板をくぼませる。
        # 仕様書は、CP・CN・VCP の線を 5 mm 未満、幅 0.5 mm より太くするように求めている。
        'wide': ('CP', 'CN', 'VCP', 'VCSEL', '1V8', '3V3'),
        'title': 'センサー基板', 'mark': 'SENSOR\nrev 0.1', 'mark_at': (-10, 5, 0),
        'outline': [(-18.8, -9.3, 0.8), (17.7, -9.3, 0.8), (17.7, 7.3, 0.8), (-18.8, 7.3, 0.8)],
        'screws': [(-9.6, 0), (15.1, -0.6)],
        'parts': {
            # 回路は仕様書の図 6 と siderakb/pmw3610-pcb (CERN-OHL-P v2) を参考にした。
            'U1': ('portable:PMW3610DM-SUDU', 'PMW3610DM-SUDU', 'portable:PMW3610DM-SUDU', None,
                   {'1': 'VCSEL', '2': 'SDIO', '3': 'SCLK', '4': None, '5': 'CS', '6': '3V3', '7': 'NRESET', '8': 'MOTION', '9': 'VCP', '10': 'VCSEL',
                    '11': 'GND', '12': 'CP', '13': 'CN', '14': '1V8', '15': 'XYLASER', '16': 'XYLASER'}, (0, 0, 180)),
            'U2': ('portable:NCP563SQ18', 'NCP563SQ18', 'portable:SC-82AB_Long', None, {'1': 'GND', '2': '3V3', '3': '1V8', '4': None}, (-10.3, -7.1, 0)),
            'C1': ('Device:C', '4.7uF', C0805, None, {'1': '1V8', '2': 'GND'}, (-2.95, -7.6, 180)),
            'C2': ('Device:C', '100nF', C0603, None, {'1': '1V8', '2': 'GND'}, (0.6, -7.6, 0)),
            'C3': ('Device:C', '100nF', C0603, None, {'1': '3V3', '2': 'GND'}, (13, 3.6, 270)),
            'C4': ('Device:C', '100nF', C0603, None, {'1': 'CN', '2': 'CP'}, (3.95, -7.6, 0)),
            'C5': ('Device:C', '10nF', C0805, None, {'1': 'GND', '2': 'VCSEL'}, (7.7, -7.6, 0)),
            'C6': ('Device:C', '10uF', C0805, None, {'1': 'VCP', '2': 'GND'}, (14.2, -7.4, 0)),
            'C7': ('Device:C', '10nF', C0805, None, {'1': 'VCP', '2': 'GND'}, (13.9, -4.35, 0)),
            'C8': ('Device:C', '1uF', C0603, None, {'1': '3V3', '2': 'GND'}, (-14.1, -7.6, 180)),
            'C9': ('Device:C', '1uF', C0603, None, {'1': '1V8', '2': 'GND'}, (-7, -7.55, 90)),
            'R1': ('Device:R', '10k', R0603, None, {'1': '3V3', '2': 'NRESET'}, (16.7, 3.6, 270)),
            # 仕様書は電源が 1 ms 以上かけて立ち上がることを求めているが、U2 の出力はそれより速い見込みである。
            # R1 と C10 で NRESET を約 1 ms 遅らせ、電源が落ち着くまでセンサーを止めておく。
            'C10': ('Device:C', '100nF', C0603, None, {'1': 'NRESET', '2': 'GND'}, (14.85, 3.6, 90)),
            'J1': (WIRES6[0], 'TO CENTRE', WIRES6[1], None, numbered(SENSOR_BUS), (-16.6, 0, 0)),
        },
        'texts': [],
    },
    'click': {
        # 部品面はケースの下を向く。スイッチは反対の面から差す。
        'title': 'クリック基板', 'mark': 'CLICK rev 0.1', 'mark_at': (0, -1.5, 0),
        'outline': [(-37, 7.4, 1), (-37, 0.8, 1), (-31, -8.4, 1), (-3.6, -8.4, 1), (-3.6, -17.6, 1), (3.6, -17.6, 1), (3.6, -8.4, 1), (31, -8.4, 1), (37, 0.8, 1), (37, 7.4, 1)],
        'screws': [(34, 3), (-34, 3), (0, -14.6)],
        'parts': {
            'SW1': ('Switch:SW_Push', 'LEFT CLICK', 'portable:SW_ChocV2_Hotswap', None, {'1': 'CLICK_L', '2': 'GND'}, (14.29, 0, 0)),
            'SW2': ('Switch:SW_Push', 'RIGHT CLICK', 'portable:SW_ChocV2_Hotswap', None, {'1': 'CLICK_R', '2': 'GND'}, (-14.29, 0, 0)),
            'J1': (SH4[0], 'TO CENTRE', SH4[1], None, numbered(CLICK_LINK, MP='GND'), (26, -4.4, 180)),
        },
        'texts': [('LEFT', 14.29, 9.3 - 3.2, 0), ('RIGHT', -14.29, 9.3 - 3.2, 0)],
    },
}
