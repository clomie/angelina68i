"""KiCad に 3D の形が無い部品を、図面の寸法から簡単な形で作る。build123d の Python で実行する。

座標は x が右、y は図面の下向きを反転した上向き、z は基板の上面から上である。
"""

import pathlib

from build123d import *

OUT = pathlib.Path(__file__).resolve().parents[2] / 'output/pages/work/models'
OUT.mkdir(parents=True, exist_ok=True)
METAL, GOLD, BLACK, DARK, IVORY = (0.78, 0.79, 0.8), (0.86, 0.68, 0.32), (0.09, 0.09, 0.1), (0.16, 0.17, 0.19), (0.93, 0.9, 0.82)


def B(x0, x1, y0, y1, z0, z1):
    return Pos((x0 + x1) / 2, (y0 + y1) / 2, (z0 + z1) / 2) * Box(abs(x1 - x0), abs(y1 - y0), abs(z1 - z0))


def C(x, y, d, z0, z1):
    return Pos(x, y, (z0 + z1) / 2) * Cylinder(d / 2, abs(z1 - z0))


def poly(p, z0, z1):
    return extrude(Plane.XY.offset(min(z0, z1)) * Polygon(*[(x, -y) for x, y in p], align=None), abs(z1 - z0), dir=(0, 0, 1))


def save(name, *items):
    kids = []
    for color, shape in items:
        for s in shape.solids() if hasattr(shape, 'solids') else [shape]:
            s.color = Color(*color)
            kids.append(s)
    export_step(Compound(children=kids), str(OUT / f'{name}.step'))
    print(name, len(kids))


T = 1.6
# MX 用ソケット (裏面)。本体の高さ 1.85 mm
body = poly([(-6, -4.7), (-4, -6.7), (4.7, -6.7), (4.7, -3), (-0.3, -3), (-2.5, -1), (-6, -1)], -T - 0.05, -T - 1.85)
body = fillet(body.edges().filter_by(Axis.Z), 0.35)
hubs = C(-3.81, 2.54, 2.9, -T - 0.2, -0.25) + C(2.54, 5.08, 2.9, -T - 0.2, -0.25)
hubs -= C(-3.81, 2.54, 1.7, -T - 1, 0.1) + C(2.54, 5.08, 1.7, -T - 1, 0.1)
tabs = (
    B(-8.1, -5.9, 1.75, 3.4, -T - 0.02, -T - 0.3)
    + B(-6.2, -5.9, 1.75, 3.4, -T - 0.02, -T - 1.3)
    + B(4.6, 6.8, 4.3, 5.95, -T - 0.02, -T - 0.3)
    + B(4.6, 4.9, 4.3, 5.95, -T - 0.02, -T - 1.3)
)
save('SW_MX_Hotswap', ((0.13, 0.12, 0.12), body), ((0.13, 0.12, 0.12), hubs), (METAL, tabs))
# 横押しのタクトスイッチ
case = B(-3.65, 3.65, -2.35, 3.65, 0.1, 4.3)
case = chamfer(case.edges().filter_by(Axis.Z), 0.3)
save(
    'SW_Tact_THBP07-043',
    (BLACK, case),
    (METAL, B(-3.7, 3.7, -2.2, 3.5, 3.9, 4.34) - B(-2.4, 2.4, -1, 2.4, 3.8, 4.5)),
    ((0.85, 0.85, 0.83), B(-1.5, 1.5, -3.15, -2.35, 1.8, 3.3)),
    (METAL, C(-2.5, 0, 0.7, -2.2, 0.3)),
    (METAL, C(2.5, 0, 0.7, -2.2, 0.3)),
    (METAL, B(-4, -3.1, 2.1, 2.9, -2.2, 0.3)),
    (METAL, B(3.1, 4, 2.1, 2.9, -2.2, 0.3)),
)
# XIAO nRF52840。USB-C の口は +x を向く
pcb = extrude(RectangleRounded(20.96, 17.8, 1.6), 1.2)
pads = []
for i in range(7):
    for sy in (1, -1):
        x = 7.62 - 2.54 * i
        pcb -= C(x, sy * 8.9, 1.0, -0.1, 1.3)
        pads.append(B(x - 0.8, x + 0.8, sy * 7.1, sy * 8.5, 1.2, 1.24))
        pads.append(C(x, sy * 8.9, 1.0, 0, 1.2) & B(x - 1, x + 1, sy * 8.38, sy * 8.9, 0, 1.2))


def usb(x0, x1, z, w=8.94, h=3.26, wall=0.28, cut=6):  # 口が +x を向く USB-C の殻
    pl = Plane((x0, 0, z), x_dir=(0, 1, 0), z_dir=(1, 0, 0))
    s = extrude(pl * RectangleRounded(w, h, h / 2 - 0.06), x1 - x0)
    m = extrude(pl.offset(x1 - x0 - cut) * RectangleRounded(w - 2 * wall, h - 2 * wall, h / 2 - wall - 0.06), cut + 0.1)
    return s - m


def tongue(x0, x1, z, w=6.7, h=0.7):
    return B(x0, x1, -w / 2, w / 2, z - h / 2, z + h / 2)


shield = B(-8.2, 2.2, -5.3, 5.3, 1.2, 3.0)
shield = fillet(shield.edges().group_by(Axis.Z)[-1] + shield.edges().filter_by(Axis.Z), 0.4)
save(
    'XIAO_nRF52840',
    ((0.07, 0.08, 0.1), pcb),
    *[(GOLD, p) for p in pads],
    (METAL, shield),
    (METAL, usb(4.55, 11.85, 2.8)),
    (DARK, tongue(6, 11.2, 2.8)),
    (METAL, B(3.0, 4.3, 5, 7, 1.2, 1.7)),
    ((0.9, 0.88, 0.8), B(3.0, 3.8, -6.6, -5, 1.2, 1.8)),
    (DARK, B(-10.1, -8.8, -3, 3, 1.2, 1.9)),
)
# 横向きのスライドスイッチ。つまみは左 (切) の位置
box = B(-4.35, 4.35, -2.15, 2.15, 0.1, 3.6)
box = fillet(box.edges().filter_by(Axis.Z), 0.3)
save(
    'SW_Slide_SK-12D11VG3',
    (METAL, box - B(-2.2, 2.2, -2.3, -1.6, 1.1, 3.3)),
    (DARK, B(-2.2, 2.2, -1.9, -1.5, 1.1, 3.3)),
    (BLACK, B(-2, 0, -5.15, -1.9, 1.2, 3.2)),
    *[(METAL, C(2 * i - 2, 0, 0.6, -2.2, 0.2)) for i in range(3)],
    *[(METAL, B(x - 0.45, x + 0.45, -0.2, 0.2, -2.2, 0.3)) for x in (-4.1, 4.1)],
)
# FFC のコネクター (AFC07-S06FCA-00)。口は図面の +y、ここでは -y を向く。黒いふたは閉じた位置
house = B(-3.75, 3.75, -3.25, 0.75, 0.05, 1.95) - B(-2.1, 2.1, -3.4, -0.6, 0.55, 1.25)
house = chamfer(house.edges().group_by(Axis.Z)[-1], 0.15)
save(
    'Jushuo_AFC07-S06FCA-00_1x6-1MP_P0.50_Horizontal',
    (IVORY, house),
    (BLACK, B(-4.3, 4.3, -3.65, -3.27, 0.1, 2.0) - B(-2.1, 2.1, -3.8, -3.1, 0.55, 1.25)),
    (BLACK, B(-4.3, -3.77, -3.27, -1.2, 0.5, 1.6)),
    (BLACK, B(3.77, 4.3, -3.27, -1.2, 0.5, 1.6)),
    *[(GOLD, B(x - 0.1, x + 0.1, 0.7, 2.1, 0.02, 0.22)) for x in (-1.25, -0.75, -0.25, 0.25, 0.75, 1.25)],
    *[(METAL, B(x - 0.5, x + 0.5, -2.2, -0.2, 0.02, 0.2)) for x in (-3.0, 3.0)],
)


# 磁石付きの接点 (HC-CX)。合わさる面は図面の +y、ここでは -y を向く。本体の高さ 4 mm、端子の中心は面から 2 mm。磁石の大きさは図面に無いので目安である
def contact(name, pin):
    f = -5.65
    body = B(-12.33, 12.33, f + 2, -1.65, 0.02, 4) + B(-11.31, 11.31, f, f + 2, 0.02, 4)
    mags = [B(s * 7.9, s * 10.9, f - 0.02, f + 2, 0.6, 3.4) for s in (1, -1)]
    for m in mags:
        body -= m
    items = [((0.1, 0.1, 0.11), body), *[(METAL, m) for m in mags]]
    for i in range(6):
        x = 2.54 * i - 6.35
        items.append((GOLD, B(x - 0.25, x + 0.25, -1.65, 0.25, 1.75, 2.25) + B(x - 0.25, x + 0.25, -0.25, 0.25, -1.65, 2.25)))
        items.append(
            (
                GOLD,
                extrude(Plane((x, f, 2), x_dir=(1, 0, 0), z_dir=(0, -1, 0)) * Circle(0.45), 1.0)
                if pin
                else extrude(Plane((x, f, 2), x_dir=(1, 0, 0), z_dir=(0, -1, 0)) * Circle(0.9), 0.03),
            )
        )
    save(name, *items)


contact('Contact_HC-CX_PH254_1x06', True)
contact('Contact_HC-CX_FH254_1x06', False)
# 口の基板と左右の基板を貫くピン。余りを切った後の長さで描く
save('PinPair_P2.54mm', *[(GOLD, B(x - 0.32, x + 0.32, -0.32, 0.32, -4.1, 1.4)) for x in (0, 2.54)])
# マウス用センサー。部品面から 1.65 mm 出る
chip = B(-11.5, 4.7, -5.05, 5.05, -0.9, 1.65)
chip = chamfer(chip.edges().group_by(Axis.Z)[-1], 0.2)
legs = [
    B(x - 0.22, x + 0.22, y * 5.05, y * 5.6, 0.4, 0.75) + B(x - 0.22, x + 0.22, y * 5.2, y * 5.6, -2.8, 0.75)
    for x, y in [(3.18 - 1.78 * i, 1) for i in range(8)] + [(-10.17 + 1.78 * i, -1) for i in range(8)]
]
save('PMW3610DM-SUDU', ((0.1, 0.1, 0.11), chip), *[(METAL, l) for l in legs], ((0.35, 0.36, 0.38), C(-9.9, 3.6, 1.1, 1.6, 1.68)))
# Choc V2 用ソケット。部品面に付く
body = poly([(-7.1, -5.5), (-2.4, -5.5), (-1.9, -7.4), (2.1, -7.4), (2.1, -4.4), (-1.5, -4.0), (-2.7, -2.1), (-7.1, -2.1)], 0.05, 1.85)
body = fillet(body.edges().filter_by(Axis.Z), 0.3)
save(
    'SW_ChocV2_Hotswap',
    ((0.13, 0.12, 0.12), body),
    ((0.13, 0.12, 0.12), C(0, 5.9, 2.9, -1, 0.2) - C(0, 5.9, 1.6, -1.1, 0.1)),
    ((0.13, 0.12, 0.12), C(-5, 3.8, 2.9, -1, 0.2) - C(-5, 3.8, 1.6, -1.1, 0.1)),
    (METAL, B(2, 4.4, 5, 6.9, 0.02, 0.3)),
    (METAL, B(2, 2.3, 5, 6.9, 0.02, 1.3)),
    (METAL, B(-9.4, -7, 2.8, 4.7, 0.02, 0.3)),
    (METAL, B(-7.3, -7, 2.8, 4.7, 0.02, 1.3)),
)
