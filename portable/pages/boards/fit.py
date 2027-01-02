"""中央の部品を、ケースの中の位置に簡単な形で置く。電線の道の計算 (cables.py) で使う。"""

import math
import pathlib
import sys

ROOT = pathlib.Path(__file__).resolve().parents[2]
sys.path[:0] = [str(ROOT / 'case'), str(ROOT / 'tools')]
from build123d import *
import dims as d
import small
from small import BOARDS, CASE

T = small.THICKNESS
TI = small.TILT
# 部品面の外向き
FRONT = {'centre': (0, 0, -1), 'link@right': (0, 0, -1), 'link@left': (0, 0, -1), 'sensor': (0, -math.cos(TI), -math.sin(TI)), 'click': (0, 0, -1)}
# フットプリントの名前の一部と、部品の (長さ, 幅, 高さ)
SIZES = {'0603': (1.7, 0.9, 0.9), '0805': (2.1, 1.35, 1.35), 'SOT-23_': (2.5, 3.0, 1.15), 'SOT-23-6': (2.9, 3.0, 1.45), 'SC-82AB': (2.2, 2.1, 1.0)}


def box(x0, x1, y0, y1, z0, z1):
    return Pos((x0 + x1) / 2, (y0 + y1) / 2, (z0 + z1) / 2) * Box(abs(x1 - x0), abs(y1 - y0), abs(z1 - z0))


def rect(x, y, w, h):
    return [(x - w / 2, y - h / 2), (x + w / 2, y - h / 2), (x + w / 2, y + h / 2), (x - w / 2, y + h / 2)]


def prism(name, pts, z0, z1, f):
    """基板の座標の多角形を、部品面からの高さ z0 – z1 の立体にして、ケースの座標に置く。"""
    o = Vector(*f(0, 0))
    ex, ey = Vector(*f(1, 0)) - o, Vector(*f(0, 1)) - o
    pl = Plane(o, x_dir=ex, z_dir=ex.cross(ey))
    s = 1 if pl.z_dir.dot(Vector(*FRONT[name])) > 0 else -1
    return extrude(pl.offset(s * min(z0, z1)) * make_face(Polyline(*pts, close=True)), abs(z1 - z0), dir=pl.z_dir * s)


def bottom(x, y):
    """主基板は細かい部品が裏に付くので、裏の面を部品面として扱う。"""
    return x, -y, d.main_top - T


def face_of(name):
    return bottom if name == 'centre' else CASE[name]


parts = {}


def put(key, name, pts, z0, z1):
    parts[key] = prism(name, pts, z0, z1, face_of(name))


def small_parts(key, name):
    """細かい部品。主基板では裏に付く物だけを置く。"""
    board = BOARDS[name.split('@')[0]]
    for ref, (_, _, footprint, _, at) in board['parts'].items():
        size = next((v for k, v in SIZES.items() if k in footprint), None)
        if size:
            w, h, z = size if at[2] % 180 == 0 else (size[1], size[0], size[2])
            put(f'{key}{ref}', name, rect(at[0], at[1], w, h), 0, z)
    for i, (x, y) in enumerate(board['screws']):
        put(f'{key}screw{i}', name, rect(x, y, 3.6, 3.6), 0, 1.5)


for key, name in (('m', 'centre'), ('r', 'link@right'), ('l', 'link@left'), ('s', 'sensor'), ('c', 'click')):
    put(key + 'board', name, [p[:2] for p in BOARDS[name.split('@')[0]]['outline']], -T, 0)
    small_parts(key, name)
# 主基板の裏に 1 mm 出る足
parts['legs'] = Compound([Pos(x, y, 3.5) * Cylinder(0.7, 1) for x, y in (
    (16.6, -2.75), (14.6, -2.75), (12.6, -2.75), (18.8, -2.75), (10.4, -2.75), (-12.7, -3.85), (-17.7, -3.85), (-11.7, -6.35), (-18.7, -6.35), (-1.27, -3.07), (-4.45, -8.78))])
# 主基板の表のモジュール、電源スイッチ、リセットボタン
parts['top'] = (box(-8.9, 8.9, d.module_y - 10.5, d.module_y + 10.5, d.main_top, d.main_top + 1) + box(-6, 6, -18, -7, d.main_top + 1, d.main_top + 3)
                + box(-4.5, 4.5, -4.6, 2.7, d.main_top + 1, d.main_top + 4.2) + box(10.25, 18.95, -4.9, -0.6, d.main_top, d.main_top + 3.6)
                + box(-18.85, -11.55, -7.5, -1.5, d.main_top, d.main_top + 4.3))
for side in ('right', 'left'):
    n, k = 'link@' + side, side[0]
    f0 = d.centre_x - 20
    w, nw = d.contact_w / 2, d.contact_nose_w / 2
    put(k + 'contact', n, [(f0 - 4, -w), (f0 - 2, -w), (f0 - 2, -nw), (f0, -nw), (f0, nw), (f0 - 2, nw), (f0 - 2, w), (f0 - 4, w)], 0, 4)
    put(k + 'legs', n, rect(f0 - 5.65, 0, 1.5, 14.2), -T - 0.9, -T)
    put(k + 'legs2', n, rect(f0 - 4.9, 0, 1.7, 13.4), 0, 2.2)
    put(k + 'solder', n, rect(-6, 0, 1.5, 9.5), -T - 1, -T)
parts['sboard'] -= prism('sensor', rect(2.6, 0, 17.2, 8.7), -T - 1, 1, CASE['sensor'])
put('chip', 'sensor', rect(3.4, 0, 16.2, 10.1), 0, 1.65)
for i, (x, y) in enumerate(((3, 5.35), (4, -5.35), (-10.7, 5.6))):
    put(f'pins{i}', 'sensor', rect(x, y, 14 if i < 2 else 11.5, 0.9), -T - 1.6, -T)
put('cJ2', 'click', rect(17 - 2.45, -17.05, 7.6, 5.9), 0, 4.8)
put('cJ2plug', 'click', rect(7.5, -17.05, 6.5, 5.9), 0.5, 4.8)
for i, x in enumerate((-14.29 - 2.5, 14.29 - 2.5)):
    put(f'sock{i}', 'click', rect(x, -5.2, 10, 4.4), 0, 1.85)


def battery(length, width, thick, y):
    pl = Plane((0, y, d.bottom(y) + d.floor_t + 0.1), x_dir=(1, 0, 0), z_dir=(0, d.slope, 1))
    return pl * Pos(0, 0, thick / 2) * Box(width, length, thick)


BAT = battery(42, 30, 7, d.battery_y)
