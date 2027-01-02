"""中央の部品を、ケースの中の位置に簡単な形で置く。FFC の道の計算 (cables.py) で使う。"""

import math
import pathlib
import sys

ROOT = pathlib.Path(__file__).resolve().parents[2]
sys.path[:0] = [str(ROOT / 'case'), str(ROOT / 'tools')]
from build123d import *
import dims as d
import small
from small import BOARDS, CASE, LATCH, SENSOR_X, CLICK_X, LINK_X

T = small.THICKNESS
INS = 3.7  # ケーブルが入る深さ (ふたの先から)
SLOT = 0.95  # 基板の面からケーブルの中心まで


def box(x0, x1, y0, y1, z0, z1):
    return Pos((x0 + x1) / 2, (y0 + y1) / 2, (z0 + z1) / 2) * Box(abs(x1 - x0), abs(y1 - y0), abs(z1 - z0))


def prism(name, pts, z0, z1, f):
    """基板の座標の多角形を、部品面からの高さ z0 – z1 の立体にして、ケースの座標に置く"""
    o = Vector(*f(0, 0))
    ex = Vector(*f(1, 0)) - o
    ey = Vector(*f(0, 1)) - o
    n = FRONT[name]
    pl = Plane(o, x_dir=ex, z_dir=ex.cross(ey))
    s = 1 if pl.z_dir.dot(Vector(*n)) > 0 else -1
    a = extrude(pl.offset(s * min(z0, z1)) * make_face(Polyline(*pts, close=True)), abs(z1 - z0), dir=pl.z_dir * s)
    return a


TI = small.TILT
# 部品面の外向き
FRONT = {'centre': (0, 0, -1), 'link@right': (0, 0, -1), 'link@left': (0, 0, -1), 'sensor': (0, -math.cos(TI), -math.sin(TI)), 'click': (0, 0, -1)}


def rect(x, y, w, h):
    return [(x - w / 2, y - h / 2), (x + w / 2, y - h / 2), (x + w / 2, y + h / 2), (x - w / 2, y + h / 2)]


parts = {}


def put(key, name, pts, z0, z1, f=None):
    parts[key] = prism(name, pts, z0, z1, f or CASE[name])


def conn(key, name, x, face, way, f=None):
    """AFC07。face はふたの先の y、way は口の向き"""
    f = f or CASE[name]
    y = lambda v: face - way * (LATCH - v)
    a = (
        prism(name, rect(x, (y(-0.75) + y(3.25)) / 2, 7.5, 4.0), 0, 2.0, f)
        + prism(name, rect(x, (y(3.25) + y(3.65)) / 2, 8.6, 0.4), 0, 2.0, f)
        + prism(name, rect(x, (y(-2.25) + y(-0.75)) / 2, 2.8, 1.5), 0, 0.6, f)
    )
    parts[key] = a


# 主基板: 部品面は裏なので、裏の面を原点にする
bottom = lambda x, y: (x, -y, d.main_top - T)
put('main', 'centre', [p[:2] for p in BOARDS['centre']['outline']], -T, 0, bottom)
for k, (x, face) in {'mJ1': (SENSOR_X, 22.5), 'mJ2': (20 + LINK_X, 14.8), 'mJ3': (-20 - LINK_X, 14.8), 'mJ4': (CLICK_X, 39)}.items():
    conn(k, 'centre', x, face, 1, bottom)
for ref, (*_, at) in BOARDS['centre']['parts'].items():
    if len(at) == 4 and ref[0] in 'QRD':
        w, h, z = {'Q': (2.9, 2.6, 1.15), 'R': (1.7, 0.9, 0.5), 'D': (3.8, 1.7, 1.25)}[ref[0]]
        if ref[0] == 'Q':
            w, h = h, w
        put('m' + ref, 'centre', rect(at[0], at[1], w, h), 0, z, bottom)
parts['legs'] = Compound(
    [
        Pos(x, y, 3.5) * Cylinder(0.7, 1)
        for x, y in (
            (16.6, -2.75),
            (14.6, -2.75),
            (12.6, -2.75),
            (18.8, -2.75),
            (10.4, -2.75),
            (-12.7, -3.85),
            (-17.7, -3.85),
            (-11.7, -6.35),
            (-18.7, -6.35),
            (-1.27, -3.07),
            (-4.45, -8.78),
        )
    ]
)
parts['top'] = (
    box(-8.9, 8.9, d.module_y - 10.5, d.module_y + 10.5, d.main_top, d.main_top + 1)
    + box(-6, 6, -18, -7, d.main_top + 1, d.main_top + 3)
    + box(-4.5, 4.5, -4.6, 2.7, d.main_top + 1, d.main_top + 4.2)
    + box(10.25, 18.95, -4.9, -0.6, d.main_top, d.main_top + 3.6)
    + box(-18.85, -11.55, -7.5, -1.5, d.main_top, d.main_top + 4.3)
)
for side in ('right', 'left'):
    n = 'link@' + side
    k = side[0]
    put(k + 'link', n, [p[:2] for p in BOARDS['link']['outline']], -T, 0)
    conn(k + 'J', n, LINK_X, 9.7 if side == 'right' else -9.7, 1 if side == 'right' else -1)
    f0 = d.centre_x - 20
    w, nw = d.contact_w / 2, d.contact_nose_w / 2
    put(k + 'con', n, [(f0 - 4, -w), (f0 - 2, -w), (f0 - 2, -nw), (f0, -nw), (f0, nw), (f0 - 2, nw), (f0 - 2, w), (f0 - 4, w)], 0, 4)
    put(k + 'U1', n, rect(-3.4, 0, 2.8, 2.9), 0, 1.45)
    put(k + 'legs', n, rect(f0 - 5.65, 0, 1.5, 14.2), -T - 0.9, -T)
    put(k + 'legs2', n, rect(f0 - 4.9, 0, 1.7, 13.4), 0, 2.2)
put('sensor', 'sensor', [p[:2] for p in BOARDS['sensor']['outline']], -T, 0)
parts['sensor'] -= prism('sensor', rect(2.6, 0, 17.2, 8.7), -T - 1, 1, CASE['sensor'])
put('chip', 'sensor', rect(3.4, 0, 16.2, 10.1), 0, 1.65)
conn('sJ1', 'sensor', SENSOR_X, 5.7, 1)
put('pins', 'sensor', rect(3, 5.35, 14, 0.9), -T - 1.6, -T)
put('pins2', 'sensor', rect(4, -5.35, 14, 0.9), -T - 1.6, -T)
put('small', 'sensor', rect(0.8, -7.6, 33, 2.6), 0, 1.3)
put('small2', 'sensor', rect(14.9, 3.6, 4.6, 2), 0, 1.3)
for i, (x, y) in enumerate(BOARDS['sensor']['screws']):
    put(f'sscrew{i}', 'sensor', rect(x, y, 3.6, 3.6), 0, 1.5)
put('click', 'click', [p[:2] for p in BOARDS['click']['outline']], -T, 0)
conn('cJ1', 'click', -CLICK_X, -15.5, -1)
put('cJ2', 'click', rect(17 - 2.45, -17.05, 7.6, 5.9), 0, 4.8)
put('cJ2plug', 'click', rect(7.5, -17.05, 6.5, 5.9), 0.5, 4.8)
for i, (x, y) in enumerate(((-14.29 - 2.5, -5.2), (14.29 - 2.5, -5.2))):
    put(f'sock{i}', 'click', rect(x, y, 10, 4.4), 0, 1.85)
for i, (x, y) in enumerate(BOARDS['click']['screws']):
    put(f'cscrew{i}', 'click', rect(x, y, 3.6, 3.6), 0, 1.5)
for i, (x, y) in enumerate(BOARDS['centre']['screws']):
    put(f'mscrew{i}', 'centre', rect(x, y, 3.6, 3.6), 0, 1.5, bottom)


def battery(l, w, t, y):
    pl = Plane((0, y, d.bottom(y) + d.floor_t + 0.1), x_dir=(1, 0, 0), z_dir=(0, d.slope, 1))
    return pl * Pos(0, 0, t / 2) * Box(w, l, t)


BAT = battery(42, 30, 7, d.battery_y)


# ---- ケーブル
def mouth(name, x, face, way, f=None, n=None):
    """ふたの先の、ケーブルの中心の点と、ケーブルが出る向き"""
    f = f or CASE[name]
    n = Vector(*(n or FRONT[name]))
    p = Vector(*f(x, face)) + n * SLOT
    q = Vector(*f(x, face + way)) + n * SLOT
    return (p.Y, p.Z), ((q - p).Y, (q - p).Z)


def curve(ends, mids, rigid=6 - INS):
    (a, da), (b, db) = ends
    A = (a[0] + da[0] * rigid, a[1] + da[1] * rigid)
    B = (b[0] + db[0] * rigid, b[1] + db[1] * rigid)
    s = Spline(*[Vector(*p) for p in (A, *mids, B)], tangents=[Vector(*da), Vector(-db[0], -db[1])])
    return [Line(a, A), s, Line(B, b)]


def minr(s):
    r = 1e9
    for i in range(1, 400):
        u = i / 400
        h = 1e-3
        p, q, w = (s.position_at(u + k * h) for k in (-1, 0, 1))
        v1, v2 = (q - p), (w - q)
        ang = v1.get_angle(v2) * math.pi / 180
        if ang > 1e-9:
            r = min(r, v1.length / ang)
    return r


def ribbon(x, cs, t=0.2, w=3.5):
    out = []
    for c in cs:
        n = max(2, int(c.length / 0.4))
        pts = [c.position_at(i / n) for i in range(n + 1)]
        up, dn = [], []
        for i, p in enumerate(pts):
            g = c.tangent_at(i / n)
            m = Vector(-g.Y, g.X)
            up.append(p + m * t / 2)
            dn.append(p - m * t / 2)
        f = make_face(Polyline(*up, *dn[::-1], close=True))
        out.append(extrude(Plane.YZ.offset(x - w / 2) * f, w, dir=(1, 0, 0)))
    return Compound(out)


class Path:
    """折れ線の角を半径 r の弧にした道"""

    def __init__(self, pts, r):
        self.e = []
        self.r = 1e9
        P = [Vector(*p) for p in pts]
        cur = P[0]
        for i in range(1, len(P) - 1):
            a, b, c = P[i - 1], P[i], P[i + 1]
            u = (a - b).normalized()
            v = (c - b).normalized()
            ang = math.acos(max(-1, min(1, u.dot(v))))
            if math.pi - ang < 1e-3:
                continue
            rr = r
            t = rr / math.tan(ang / 2)
            m = 0.499 * min((a - b).length, (c - b).length)
            if t > m:
                t = m
                rr = t * math.tan(ang / 2)
            self.r = min(self.r, rr)
            p, q = b + u * t, b + v * t
            w = (u + v).normalized()
            ctr = b + w * (rr / math.sin(ang / 2))
            mid = ctr - w * rr
            if (p - cur).length > 1e-6:
                self.e.append(Line(cur, p))
            self.e.append(ThreePointArc(p, mid, q))
            cur = q
        if (P[-1] - cur).length > 1e-6:
            self.e.append(Line(cur, P[-1]))
        self.length = sum(x.length for x in self.e)


def ends_out(e, rigid=6 - INS):
    (a, da), (b, db) = e
    return a, (a[0] + da[0] * rigid, a[1] + da[1] * rigid), (b[0] + db[0] * rigid, b[1] + db[1] * rigid), b
