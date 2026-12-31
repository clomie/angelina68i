"""中央の基板と、左右をつなぐ小さな基板の部品・接続・位置を定義する。

座標は基板ごとに決め、部品面を上から見て右が +x、下が +y である。単位は mm とする。
CASE は、基板の座標をケースの 3D モデルの座標 (x は右、y は奥、z は上) に直す関数である。
"""
import math

# 接点の足が 1.5 mm しか無く、1.6 mm の基板では反対の面に出ないため、5 種類とも 1.2 mm にする。
THICKNESS = 1.2
ORIGIN = (100.0, 100.0)

BALL = (-65.0, 19.4)  # ボールの中心の y と z
TILT = math.radians(28)
# ボールの中心から、センサー基板の部品面までの距離。球の半径 17 と、仕様書の図 4 にある「基板の上面から面まで 7.40」の和である。
SENSOR_FACE = 17 + 7.4
CONTACT = (-25.4, 15.4)  # 8 極接点の中心の y と z

CASE = {
    'centre': lambda x, y: (x, -y, 5.2),
    'plug': lambda x, y: (20 + x, -43 - y, 7.65),
    'contact@right': lambda x, y: (32.374, CONTACT[0] - x, CONTACT[1] - y),
    'contact@centre': lambda x, y: (23.724, CONTACT[0] + x, CONTACT[1] - y),
    'sensor': lambda x, y: (x, BALL[0] - SENSOR_FACE * math.cos(TILT) + y * math.sin(TILT),
                            BALL[1] - SENSOR_FACE * math.sin(TILT) - y * math.cos(TILT)),
    'click': lambda x, y: (-x, -115 - y, 10.95),
}


def to_board(x, y):
    return ORIGIN[0] + x, ORIGIN[1] + y


SENSOR_BUS = ['GND', '3V3_EXT', 'SCLK', 'SDIO', 'CS', 'MOTION']
LINK = SENSOR_BUS + ['CLICK_L', 'CLICK_R']


def numbered(nets, **extra):
    return {**{str(i + 1): net for i, net in enumerate(nets)}, **extra}


C0603 = 'portable:C_0603_1608Metric_Long'
C0805 = 'portable:C_0805_2012Metric_Long'
R0603 = 'portable:R_0603_1608Metric_Long'
SH4 = ('Connector_Generic_MountingPin:Conn_01x04_MountingPin', 'Connector_JST:JST_SH_SM04B-SRSS-TB_1x04-1MP_P1.00mm_Horizontal', 'C160404')
SH6 = ('Connector_Generic_MountingPin:Conn_01x06_MountingPin', 'Connector_JST:JST_SH_SM06B-SRSS-TB_1x06-1MP_P1.00mm_Horizontal', 'C160405')
CLICK_LINK = {'1': 'GND', '2': None, '3': 'CLICK_L', '4': 'CLICK_R', 'MP': 'GND'}
USB_LINK = {'1': 'GND', '2': 'VBUS', '3': 'USB_DM', '4': 'USB_DP', 'MP': 'GND'}

# 部品は (シンボル, 値, フットプリント, LCSC の番号, 接続, (x, y, 角度))。番号が None の部品は手ではんだ付けする。
# 型番・寸法・在庫は、2026-12-31 に LCSC・JLCPCB と各社の図面で確かめた。
BOARDS = {
    'centre': {
        'wide': ('VBUS_IN', 'VBUS', '5V_LEFT'),
        # 配線プログラムに渡す指定。意味は tools/route/main.go の input に書いてある。
        # 静電気の保護部品は、線が端子を通り抜けるようにつなぐ。枝の先に付けると効きが落ちる。
        # USB の同じ信号の端子は J1 に 2 つずつある。D+ を B6、D- を B7 から出すと、2 本が交差せずに U1 へ届く。
        'chains': {'USB_DP': ['J1.B6', 'U1.3', 'U1.4', 'J6.4'], 'USB_DM': ['J1.B7', 'U1.1', 'U1.6', 'J6.3'],
                   'SDIO': ['J3.4', 'U2.6', 'U2.1', 'J4.4'], 'SCLK': ['J3.3', 'U2.4', 'U2.3', 'J4.3'],
                   'MOTION': ['J3.6', 'U3.6', 'U3.1', 'J4.6'], 'CS': ['J3.5', 'U3.4', 'U3.3', 'J4.5']},
        'short': ('SDIO', 'SCLK', 'MOTION', 'CS', '3V3_EXT'),
        'drops': ('U1.2', 'U2.2', 'U3.2', 'C1.2'),
        'seed': 67,
        'title': '中央の主基板', 'mark': 'CENTRE rev 0.1', 'mark_at': (-14.5, 14.2, 0),
        # 後ろの中央の張り出しは、USB-C コネクターの前の足を載せるためにある。
        'outline': [(-25.2, 10, 0.5), (-20, 10, 0.5), (-20, 0.95, 0.5), (-9.4, 0.95, 0.5), (-9.4, -0.6, 0.5), (-5.6, -0.6, 0.5), (-5.6, -1.35, 0.3),
                    (5.6, -1.35, 0.3), (5.6, -0.6, 0.5), (9.4, -0.6, 0.5), (9.4, 0.95, 0.5), (10.4, 0.95, 0.5), (10.4, 33.2, 1), (-25.2, 33.2, 1)],
        'screws': [(6.5, 8.9), (-6.5, 8.9), (-21.5, 30.6)],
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
            'F1': ('Device:Polyfuse_Small', '500mA', 'portable:Fuse_0603_1608Metric_Long', 'C7472536', {'1': 'VBUS_IN', '2': 'VBUS'}, (5.5, 13, 0)),
            # 左手がつながると、左手側の接点が DET を GND へつなぎ、Q1 が左の接点へ 5 V を流す。外している間は 5 V が出ない。
            'Q1': ('Transistor_FET:Q_PMOS_GSD', 'AO3401A', 'portable:SOT-23_Long', 'C15127', {'1': 'GATE', '2': 'VBUS', '3': '5V_LEFT'}, (-14.5, 17.5, 180)),
            'R3': ('Device:R', '100k', R0603, 'C25803', {'1': 'VBUS', '2': 'GATE'}, (-10.5, 19, 90)),
            'R4': ('Device:R', '1k', R0603, 'C21190', {'1': 'GATE', '2': 'DET'}, (-14.5, 21.5, 180)),
            'J2': ('Connector_Generic:Conn_01x03', 'TO LEFT (male)', 'portable:POGO_HC_1x03_RightAngle', 'C56314281',
                   {'1': '5V_LEFT', '2': 'GND', '3': 'DET'}, (-22.074, 19.2, 270)),
            'J3': ('Connector_Generic_MountingPin:Conn_01x08_MountingPin', 'TO CONTACT', 'portable:FPC_XUNPU_05FB-8PH20', 'C2856828',
                   numbered(LINK, MP='GND'), (1.5, 22.25, 90)),
            # 接点から入った静電気を、センサーの手前で GND と 3.3 V へ逃がす。クリックの線の先はスイッチだけなので、守らない。
            'U2': ('portable:USBLC6-2SC6', 'USBLC6-2SC6', 'portable:SOT-23-6_Long', 'C7519',
                   {'1': 'SDIO', '2': 'GND', '3': 'SCLK', '4': 'SCLK', '5': '3V3_EXT', '6': 'SDIO'}, (-5.5, 23.5, 0)),
            'U3': ('portable:USBLC6-2SC6', 'USBLC6-2SC6', 'portable:SOT-23-6_Long', 'C7519',
                   {'1': 'MOTION', '2': 'GND', '3': 'CS', '4': 'CS', '5': '3V3_EXT', '6': 'MOTION'}, (-5.5, 19.5, 0)),
            'C1': ('Device:C', '1uF', C0603, 'C15849', {'1': '3V3_EXT', '2': 'GND'}, (-9.5, 24, 90)),
            'J4': (SH6[0], 'TO SENSOR', SH6[1], SH6[2], numbered(SENSOR_BUS, MP='GND'), (-12, 30.1, 0)),
            'J5': (SH4[0], 'TO CLICK', SH4[1], SH4[2], CLICK_LINK, (-2.75, 30.1, 0)),
            'J6': (SH4[0], 'TO PLUG', SH4[1], SH4[2], USB_LINK, (5.75, 30.1, 0)),
        },
        'texts': [('SENSOR', -12, 26.3, 0), ('CLICK', -2.75, 26.6, 0), ('PLUG', 5.75, 26.6, 0)],
    },
    'contact': {
        # 右手側と中央側で同じ基板を使う。端子 k どうしを結ぶだけなので、向かい合わせると k と 9 - k が触れ合う。
        'title': '接点基板 (右手側・中央側で共用)', 'mark': 'CONTACT rev 0.1', 'mark_at': (-8.5, 3.7, 0),
        'outline': [(-14.8, -1.9, 0.5), (14.8, -1.9, 0.5), (14.8, 2.6, 0.5), (8.1, 2.6, 0.6), (8.1, 7.4, 0.5), (-1.6, 7.4, 0.5), (-1.6, 5, 0.6), (-14.8, 5, 0.5)],
        'screws': [],
        'parts': {
            'J1': ('Connector_Generic:Conn_01x08', 'HC-CX 1x8PZ', 'portable:POGO_HC_1x08_Straight', 'C56314272', numbered([f'C{k}' for k in range(1, 9)]), (0, 0, 0)),
            'J2': ('Connector_Generic_MountingPin:Conn_01x08_MountingPin', 'FPC-05F-8PH15', 'portable:FPC_XUNPU_05F-8PH15', 'C2856815',
                   numbered([f'C{k}' for k in range(1, 9)], MP=None), (3.25, 4.35, 0)),
        },
        'texts': [],
    },
    'plug': {
        # 広い所の前の縁がケースの壁に掛かり、プラグが抜けるのを止める。基板ごと上下左右に約 0.4 mm 動く。
        'wide': ('VBUS',),
        'title': 'プラグ基板', 'mark': 'PLUG rev 0.1', 'mark_at': (-0.95, 0, 90),
        'outline': [(-7.8, -6, 0.5), (2.7, -6, 0.6), (2.7, -9.4, 0.5), (5.2, -9.4, 0.5), (5.2, -6, 0.6), (7, -6, 0.5),
                    (7, 6, 0.5), (5.2, 6, 0.6), (5.2, 9.4, 0.5), (2.7, 9.4, 0.5), (2.7, 6, 0.6), (-7.8, 6, 0.5)],
        'screws': [],
        'parts': {
            'J1': ('portable:USB_C_Plug_12P', 'TYPE-C-31-G-10', 'portable:USB_C_Plug_HRO_TYPE-C-31-G-10', 'C5370430',
                   {'A1': 'GND', 'B12': 'GND', 'SH': 'GND', 'A4': 'VBUS', 'B9': 'VBUS', 'A6': 'USB_DP', 'A7': 'USB_DM', 'A5': None, 'B5': None,
                    'A10': None, 'A11': None, 'B2': None, 'B3': None}, (3.55, 0, 90)),
            'J2': (SH4[0], 'TO CENTRE', SH4[1], SH4[2], USB_LINK, (-4.6, 0, 270)),
        },
        'texts': [],
    },
    'sensor': {
        # 原点はセンサーの光学中心である。上の帯は、センサーのすぐ近くにコンデンサーを置くためにある。
        # 下の帯は、センサーの足から線を引き出すためにある。ケースの底板の上面より低くなるため、底板をくぼませる。
        # 仕様書は、CP・CN・VCP の線を 5 mm 未満、幅 0.5 mm より太くするように求めている。
        'wide': ('CP', 'CN', 'VCP', 'VCSEL', '1V8', '3V3_EXT'),
        'title': 'センサー基板', 'mark': 'SENSOR\nrev 0.1', 'mark_at': (-10, 5, 0),
        'outline': [(-18.8, -9.3, 0.8), (17.7, -9.3, 0.8), (17.7, 7.3, 0.8), (-18.8, 7.3, 0.8)],
        'screws': [(-9.6, 0), (15.1, -0.6)],
        'parts': {
            # 回路は仕様書の図 6 と siderakb/pmw3610-pcb (CERN-OHL-P v2) を参考にした。
            'U1': ('portable:PMW3610DM-SUDU', 'PMW3610DM-SUDU', 'portable:PMW3610DM-SUDU', None,
                   {'1': 'VCSEL', '2': 'SDIO', '3': 'SCLK', '4': None, '5': 'CS', '6': '3V3_EXT', '7': 'NRESET', '8': 'MOTION', '9': 'VCP', '10': 'VCSEL',
                    '11': 'GND', '12': 'CP', '13': 'CN', '14': '1V8', '15': 'XYLASER', '16': 'XYLASER'}, (0, 0, 180)),
            'U2': ('portable:XC6206P182MR', 'XC6206P182MR', 'portable:SOT-23_Long', 'C21659', {'1': 'GND', '2': '1V8', '3': '3V3_EXT'}, (-10.1, -6.9, 180)),
            'C1': ('Device:C', '3.3uF', C0805, 'C7393948', {'1': '1V8', '2': 'GND'}, (-2.95, -7.6, 180)),
            'C2': ('Device:C', '100nF', C0603, 'C14663', {'1': '1V8', '2': 'GND'}, (0.6, -7.6, 0)),
            'C3': ('Device:C', '100nF', C0603, 'C14663', {'1': '3V3_EXT', '2': 'GND'}, (13, 3.6, 270)),
            'C4': ('Device:C', '100nF', C0603, 'C14663', {'1': 'CN', '2': 'CP'}, (3.95, -7.6, 0)),
            'C5': ('Device:C', '10nF', C0603, 'C57112', {'1': 'GND', '2': 'VCSEL'}, (7.3, -7.6, 0)),
            'C6': ('Device:C', '10uF', C0805, 'C95841', {'1': 'VCP', '2': 'GND'}, (14.2, -7.4, 0)),
            'C7': ('Device:C', '10nF', C0603, 'C57112', {'1': 'VCP', '2': 'GND'}, (13.45, -4.3, 0)),
            'C8': ('Device:C', '1uF', C0603, 'C15849', {'1': '3V3_EXT', '2': 'GND'}, (-14.1, -7.6, 180)),
            'C9': ('Device:C', '1uF', C0603, 'C15849', {'1': '1V8', '2': 'GND'}, (-7, -7.55, 90)),
            'R1': ('Device:R', '10k', R0603, 'C25804', {'1': '3V3_EXT', '2': 'NRESET'}, (16.7, 3.6, 270)),
            # 仕様書は電源が 1 ms 以上かけて立ち上がることを求めているが、U2 の出力はそれより速い見込みである。
            # R1 と C10 で NRESET を約 1 ms 遅らせ、電源が落ち着くまでセンサーを止めておく。
            'C10': ('Device:C', '100nF', C0603, 'C14663', {'1': 'NRESET', '2': 'GND'}, (14.85, 3.6, 90)),
            'J1': (SH6[0], 'TO CENTRE', SH6[1], SH6[2], numbered(SENSOR_BUS, MP='GND'), (-15.6, -1, 270)),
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
            'J1': (SH4[0], 'TO CENTRE', SH4[1], SH4[2], CLICK_LINK, (26, -4.4, 180)),
        },
        'texts': [('LEFT', 14.29, 9.3 - 3.2, 0), ('RIGHT', -14.29, 9.3 - 3.2, 0)],
    },
}
