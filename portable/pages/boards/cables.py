"""中央の中を通る FFC と電池の線の道を計算し、cables.json を書き出す。build123d の Python で実行する。

ケースや部品と重なる所と、間が 0.3 mm より狭い所を表示する。
"""

import json

from fit import *  # ケースのフォルダーも、ここで読み込めるようになる
from ball import ball_cup, ball_ring
from centre import centre_case
from lids import centre_lid

OUT = ROOT / 'output/pages/boards/cables.json'
OUT.parent.mkdir(parents=True, exist_ok=True)


def solve(make, lo, hi, want):
    a = make(lo).length - want
    assert a * (make(hi).length - want) <= 0, '長さが合う道が無い'
    for _ in range(50):
        m = (lo + hi) / 2
        v = make(m).length - want
        if a * v <= 0:
            hi = m
        else:
            lo, a = m, v
    return make(lo)


main = lambda x, face: mouth('centre', x, face, 1, bottom, (0, 0, -1))
cab = {}
A, A1, B1, B = ends_out((main(20 + LINK_X, 14.8), mouth('link@right', LINK_X, 9.7, 1)))
c = solve(lambda k: Path([A, A1, (A1[0] - 3, -k), (B1[0] + 3, -k), B1, B], 2.5), -2, 8, 30 - 2 * INS)
cab['R'] = (20 + LINK_X, c)
cab['L'] = (-20 - LINK_X, c)
A, A1, B1, B = ends_out((main(SENSOR_X, 22.5), mouth('sensor', SENSOR_X, 5.7, 1)))
cab['S'] = (
    SENSOR_X,
    solve(
        lambda k: Path(
            [A, A1, (-31.5, 0.43), (-37.54, k), (-44.5, 2.09), (-54.3, 2.95), (-59.62, -2.94), (-66, -2.73), (-72.4, -2.08), (-79.5, -0.82), B1, B], 2
        ),
        2,
        7,
        76 - 2 * INS,
    ),
)  # 余りは電池の上で逃がす
A, A1, B1, B = ends_out((main(CLICK_X, 39), mouth('click', -CLICK_X, -15.5, -1)))
cab['K'] = (
    CLICK_X,
    solve(
        lambda k: Path([A, A1, (-54.5, 3.0), (-59, -0.5), (-65, -0.5 - k), (-71, -0.6), (-80, -0.7), (-89.2, -0.7), (-90.6, 9.0), B1, B], 2.5),
        0,
        2.5,
        76 - 2 * INS,
    ),
)
case, lid, cup, ring = centre_case(), centre_lid(), Pos(0, d.ball_y, 0) * ball_cup(), Pos(0, d.ball_y, 0) * ball_ring()
world = {'case': case, 'lid': lid, 'cup': cup, 'battery': BAT, **parts}


def vol(a, b):
    x = a & b
    return 0 if x is None else sum(s.volume for s in (x.solids() if hasattr(x, 'solids') else []))


def near(a, b, g=0.6):
    a, b = a.bounding_box(), b.bounding_box()
    return all(getattr(a.min, c) - g < getattr(b.max, c) and getattr(b.min, c) - g < getattr(a.max, c) for c in 'XYZ')


R = {k: ribbon(x, c.e) for k, (x, c) in cab.items()}
# 電池の線。電池の手前の面から、ボール受けの下の、2 本の FFC の間を通って、クリック基板の J2 へ行く。電池にもともと付いている線なので、曲げ方は目安である
floor = lambda y: d.bottom(y) + d.floor_t
by = d.battery_y - 21
bz = floor(by) + 3.6
lead = []
for o in (0, 1.5):
    x = 1.2 + o
    px = -3.9  # 仕切りの切れ目 (x 0 – 10) を通る
    lead.append(
        [
            (x - 1, by + 0.2, bz),
            (x - 0.6, by - 2, bz),
            (x, by - 4.6, floor(by - 4.6) + 2.4),
            (x, by - 9, floor(by - 9) + 1.1),
            (x, -74, floor(-74) + 1.1),
            (x, -84, floor(-84) + 1.1),
            (x, -92, floor(-92) + 1.3),
            (x - 0.3, -94.6, 1.6),
            (x - 1.6, -96, 4.0),
            (-1.9 + o * 0.5, -97.2 - o * 0.5, 6.4),
            (px, -98.95 + 2 * o / 1.5, 7.45),
        ]
    )
tube = [sweep(Plane(Spline(*p) @ 0, z_dir=Spline(*p) % 0) * Circle(0.45), path=Spline(*p)) for p in lead]
print('電池の線', [round(Spline(*p).length, 1) for p in lead])
for k, t in {**R, 'B': Compound(tube)}.items():
    for m, w in {**world, **{'ffc' + n: r for n, r in R.items() if n != k}}.items():
        if near(t, w):
            v = vol(t, w)
            g = t.distance_to(w)
            if v > 0.02 or g < 0.3:
                print(
                    '  ',
                    k,
                    m,
                    '間',
                    round(g, 2),
                    '重なり',
                    round(v, 2),
                    [tuple(round(q, 1) for q in (*z.bounding_box().min, *z.bounding_box().max)) for z in (t & w).solids()][:3] if v > 0.02 else '',
                )
out = []
text = dict(
    R=('右の接点へ行く FFC (30 mm)', '右の接点へ', [2, 3], '中央の主基板の J2 と、右の接点の基板の J2 をつなぐ。'),
    L=('左の接点へ行く FFC (30 mm)', '左の接点へ', [2, 4], '中央の主基板の J3 と、左の接点の基板の J3 をつなぐ。'),
    K=(
        'クリックの基板へ行く FFC (76 mm)',
        'クリックの基板へ',
        [2, 5],
        '中央の主基板の J4 と、クリックの基板の J1 をつなぐ。電池の電気も通す。ボール受けの下を通る。',
    ),
    S=(
        'センサーの基板へ行く FFC (76 mm)',
        'センサーの基板へ',
        [2, 6],
        '中央の主基板の J1 と、センサーの基板の J1 をつなぐ。電池の上からボール受けの下へ通る。',
    ),
)
NET = dict(
    R='GND、3.3 V、割り込み、SDA、SCL、GND',
    L='GND、3.3 V、割り込み、SDA、SCL、GND',
    K='GND、電池の +、電池の +、左クリック、右クリック、GND',
    S='GND、3.3 V、SCLK、SDIO、CS、MOTION',
)
for k, (x, c) in cab.items():
    pts = []
    for e in c.e:
        n = max(1, int(e.length / 0.7)) if e.geom_type == GeomType.CIRCLE else max(1, int(e.length / 3))
        pts += [e.position_at(i / n) for i in range(n)]
    pts.append(c.e[-1].position_at(1))
    name, short, ends, t = text[k]
    (ax, ay), (bx, by_) = [(p.X, p.Y) for p in (pts[0], pts[-1])]

    # 両端は、コネクターの中に 3.7 mm 入っている
    def inner(p, q):
        v = (p - q).normalized()
        return p + v * INS

    pts = [inner(pts[0], pts[1]), *pts, inner(pts[-1], pts[-2])]
    out.append(
        {
            'id': k,
            'name': name,
            'short': short,
            'ends': ends,
            'x': x,
            'yz': [[round(p.X, 2), round(p.Y, 2)] for p in pts],
            'text': t
            + '両端のコネクターの黒いふたを引き出し、差してから戻す。はんだ付けは要らない。心線の並びは、キーボードを上から見て左から '
            + NET[k]
            + ' である。',
        }
    )
L = [[[round(v, 2) for v in Spline(*p).position_at(i / 40)] for i in range(41)] for p in lead]
n = [round(v, 2) for v in (-5.9, -97.95, 7.45)]
out.append(
    {
        'id': 'B',
        'name': '電池の線 (2 本、後から足す)',
        'short': '電池から (後から)',
        'ends': [None, 5],
        'ghost': 1,
        'colors': ['#35373a', '#d8342b'],
        'w': L,
        'plug': {'at': [-5.2, -97.95, 7.45], 'flange': [2.0, 5.8, 4.5], 'body': [4.6, 4.8, 3.2], 'in': [-3.3, 0, -0.5]},
        'text': f'電池に付いている線で、白いプラグ (JST PH 2 極) をクリックの基板に差す。はんだ付けは要らない。電池が無い間は、この線も無い。道のりは約 {round(Spline(*lead[0]).length)} mm。底板を開けたまま差すため、100 mm 以上の物を選ぶ。',
    }
)
OUT.write_text(json.dumps(out, ensure_ascii=False, separators=(',', ':')), encoding='utf-8')
print(OUT.stat().st_size, [len(c.get('yz', [])) for c in out])
