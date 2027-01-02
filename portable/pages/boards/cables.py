"""中央の中を通る電線と電池の線の道を決め、cables.json を書き出す。build123d の Python で実行する。

ケースや部品に近づきすぎる所と、つながったまま組み立てるときに長さが足りるかを表示する。問題があれば、0 以外の終了コードで終わる。
"""

import json
import sys

from fit import *  # ケースのフォルダーも、ここで読み込めるようになる
from ball import ball_cup, ball_ring
from centre import centre_case
from lids import centre_lid

OUT = ROOT / 'output/pages/boards/cables.json'
OUT.parent.mkdir(parents=True, exist_ok=True)
R = 0.4  # 電線の被覆の半径 (AWG28、外径 0.8 mm)
GAP = 0.3  # ケースや部品との間に空ける距離
STRIP = 1.5  # 両端で、基板の穴に入る長さ


def floor(y):
    return d.bottom(y) + d.floor_t


def holes(name, ref):
    """番号の順に並べた穴の (ケースの座標, 電線が出る向き)。電線は、細かい部品の付いた面から出る。"""
    return [(Vector(*face_of(name)(x, y)), Vector(*FRONT[name])) for x, y in small.wire_holes(name.split('@')[0], ref)]


class Line3:
    """折れ線の角を丸めた道。"""

    def __init__(self, points, radius=1.5):
        pts = [Vector(*p) for p in points]
        pts = pts[:1] + [b for a, b in zip(pts, pts[1:]) if (b - a).length > 0.01]  # 同じ点が続く所は 1 つにする
        self.p = [pts[0]]
        for a, b, c in zip(pts, pts[1:], pts[2:]):
            u, v = a - b, c - b
            lu, lv = u.length, v.length
            u, v = u.normalized(), v.normalized()
            angle = math.acos(max(-1, min(1, u.dot(v))))
            if angle > math.pi - 0.02:
                continue
            cut = min(radius / math.tan(angle / 2), 0.49 * lu, 0.49 * lv)
            r = cut * math.tan(angle / 2)
            w = (u + v).normalized()
            o = b + w * (r / math.sin(angle / 2))
            # 角の両側の接点を結ぶ弧
            e1, e2 = (b + u * cut - o).normalized(), (b + v * cut - o).normalized()
            turn = math.acos(max(-1, min(1, e1.dot(e2))))
            n = max(2, round(turn / 0.25))
            self.p += [o + (e1 * math.sin(turn * (1 - t / n)) + e2 * math.sin(turn * t / n)) * (r / math.sin(turn)) for t in range(n + 1)]
        self.p.append(pts[-1])
        self.length = sum((b - a).length for a, b in zip(self.p, self.p[1:]))

    def spaced(self, step):
        """道に沿って、ほぼ step ごとの点を返す。"""
        out = [self.p[0]]
        for a, b in zip(self.p, self.p[1:]):
            n = max(1, math.ceil((b - a).length / step))
            out += [a + (b - a) * (t / n) for t in range(1, n + 1)]
        return out


def solve(make, want):
    """余らせる量を 0 から 9 mm の間で変え、長さが want になる道を返す。"""
    lo, hi = 0, 9
    a, b = make(lo).length, make(hi).length
    assert a <= want <= b, f'長さが合う道が無い: {a:.1f} – {b:.1f} mm の間に {want} mm が無い'
    for _ in range(40):
        m = (lo + hi) / 2
        lo, hi = (m, hi) if make(m).length < want else (lo, m)
    return make(lo)


def bundle(start, end, length, via):
    """両端の穴を結ぶ電線の束。via は、電線の番号・余らせる量・両端の穴の位置から、途中の点を返す関数である。"""
    return [solve(lambda k: Line3([p, *via(i, k, p, q), q + v * 1.7, q]), length[i] - 2 * STRIP)
            for i, ((p, _), (q, v)) in enumerate(zip(holes(*start), holes(*end)))]


def side(s):
    """左右の接点へ。主基板の横から下りて前へ進み、余りは接点の基板の下、電池と壁の間で逃がす。"""
    def via(i, k, p, q):
        n = round((-18.9 - p.Y) / 2)  # 奥から数えた番号。奥の電線ほど低い所を通す
        z = -0.5 + 0.85 * n
        x = 17.4 + 0.9 * n
        return [(p.X, p.Y, z), (s * 16.5, p.Y - 3, z), (s * 16.5, -35.4, z), (s * x, -36.9, z), (s * x, -37.5, z - k), (s * x, q.Y, z - k), (s * x, q.Y, 2.5), (q.X, q.Y, 2.5)]
    return via


def sensor(i, k, p, q):
    """センサーへ。電池の手前の角の上を越え、ボール受けの横を床に沿って進み、センサー基板の下の縁をくぐって、前から穴に入る。余りは、ボール受けの横で上へ逃がす。"""
    n = 5 - i  # 左から数えた番号
    x = -12.9 + 0.95 * n
    low = lambda y: floor(y) + 0.8
    out = q + Vector(*FRONT['sensor']) * 1.7
    # 穴は左の縁に縦に並ぶ。上の穴へ行く電線ほど、右を上ってから左へ曲がる。
    side = q.X + 0.9 * n
    return [(p.X, p.Y, 2.6), (x, -33, 3.2), (x, -56, 3.2), (x, -57.5, low(-57.5)), (x, -58.6, low(-58.6)), (x - 2.5, -62.4, low(-62.4)), (x - 2.5, -64.9, low(-64.9)), (x - 2.5, -65.1, low(-65.1) + k),
            (x - 2.5, -67.6, low(-67.6) + k), (x - 2.5, -67.8, low(-67.8)), (side, -80, low(-80)), (side, -87.3, low(-87.3)), (side, out.Y - 1.2, out.Z - 2.2), (side, out.Y, out.Z)]


def click(i, k, p, q):
    """クリックの基板へ。電池の手前の角の上を越え、ボール受けの下と仕切りの切れ目を通る。余りは、クリックの基板の下で前へ逃がす。"""
    x = 8.6 + 0.95 * i
    low = lambda y: floor(y) + 0.8
    return [(p.X, p.Y, 2.6), (x, -33, 3.2), (x, -56, 3.2), (x, -57.5, low(-57.5)), (x, -62, low(-62)), (q.X, -76, low(-76)), (q.X, -95.5, low(-95.5)),
            (q.X, -97.2 - k, 2.4), (q.X, -97.2 - k, 5.4)]


# 切る長さ。番号の順に並べ、両端の被覆をむく分を含む。センサー基板は、上の穴ほど遠い。
LENGTH = {'R': [42] * 5, 'L': [42] * 5, 'S': [92, 92, 86, 86, 80, 80], 'K': [95] * 4}
W = {
    'R': bundle(('centre', 'J2'), ('link@right', 'J2'), LENGTH['R'], side(1)),
    'L': bundle(('centre', 'J3'), ('link@left', 'J2'), LENGTH['L'], side(-1)),
    'S': bundle(('centre', 'J1'), ('sensor', 'J1'), LENGTH['S'], sensor),
    'K': bundle(('centre', 'J4'), ('click', 'J1'), LENGTH['K'], click),
}
# 電池の線。電池の手前の面から、ボール受けの下を通って、クリック基板の J2 へ行く。電池にもともと付いている線なので、曲げ方は目安である。
by = d.battery_y - 21
bz = floor(by) + 3.6
W['B'] = [Line3([(x, by + 0.2, bz), (x, by - 2.5, bz), (x, by - 5, floor(by - 5) + 0.8), (x, -88, floor(-88) + 0.8), (x + 0.3, -92, floor(-92) + 0.9), (x + 0.3, -95.5, 1.0),
                 (x - 2, y + 0.6, 6), (-3.9, y, 7.45)]) for x, y in ((0.6, -98.95), (1.5, -96.95))]


case, lid, cup, ring = centre_case(), centre_lid(), Pos(0, d.ball_y, 0) * ball_cup(), Pos(0, d.ball_y, 0) * ball_ring()
world = {'case': case, 'lid': lid, 'cup': cup, 'battery': BAT, **parts}
BOUNDS = {name: solid.bounding_box() for name, solid in world.items()}
bad = []
for k, lines in W.items():
    near = {}
    for i, c in enumerate(lines):
        pts = c.spaced(0.8)
        for p in pts:
            # 両端は基板の穴に入るので調べない。
            if min((p - pts[0]).length, (p - pts[-1]).length) < 1.0:
                continue
            for name, solid in world.items():
                b = BOUNDS[name]
                if any(getattr(b.min, a) - 1.5 > getattr(p, a) or getattr(b.max, a) + 1.5 < getattr(p, a) for a in 'XYZ'):
                    continue
                g = -1 if any(s.is_inside(p) for s in solid.solids()) else solid.distance_to(Vertex(p)) - R
                if g < near.get(name, (9,))[0]:
                    near[name] = (g, i + 1, tuple(round(q, 1) for q in p))
    print(k, f'{len(lines)} 本、道のり {min(c.length for c in lines):.1f} – {max(c.length for c in lines):.1f} mm、近い所', {m: round(v[0], 2) for m, v in sorted(near.items(), key=lambda t: t[1][0])[:5]})
    bad += [f'{k} の {v[1]} 番と {m} の間が {v[0]:.2f} mm {v[2]}' for m, v in near.items() if v[0] < GAP]
# 電線どうしは、触れてもよいが、重なってはいけない。
every = [(f'{k}{i + 1}', c.spaced(0.6)) for k, lines in W.items() for i, c in enumerate(lines)]
for i, (a, pa) in enumerate(every):
    for b, pb in every[i + 1:]:
        g, at = min((((p - q).length, tuple(round(v, 1) for v in p)) for p in pa for q in pb), key=lambda t: t[0])
        if g < 2 * R - 0.1:
            bad.append(f'{a} と {b} の中心の間が {g:.2f} mm {at}')

# つながったまま組み立てられるか。基板は、電線の付いたまま 1 枚ずつ底の側から入れる。
# 先に入れた基板と、ケースの外で持っている基板の間の距離が、電線の長さより短ければよい。
print('組み立て: 電線の長さと、相手をケースの外へ出したときの穴どうしの距離の差 (小さいほど余裕が無い)')
for k, a, b, move in (('S', ('sensor', 'J1'), ('centre', 'J1'), 0), ('K', ('click', 'J1'), ('centre', 'J4'), 0),
                      ('R', ('centre', 'J2'), ('link@right', 'J2'), -d.link_shift), ('L', ('centre', 'J3'), ('link@left', 'J2'), d.link_shift)):
    here, there = holes(*a), holes(*b)
    # 相手の基板を、その場所の底の面より 10 mm または 20 mm 下まで出す。
    for out in (10, 20):
        drop = max(q.Z for q, _ in there) - d.bottom(max(q.Y for q, _ in there)) + out
        spare = min(n - 2 * STRIP - (p - (q + Vector(move, 0, -drop))).length for n, (p, _), (q, _) in zip(LENGTH[k], here, there))
        print(f'  {k}: 底から {out} mm 外で {spare:.1f} mm')
        if out == 10 and spare < 0:
            bad.append(f'{k} の電線が短く、相手をケースの外へ出せない')
print('\n'.join(bad) or '問題なし')

if '--check' in sys.argv:
    sys.exit(bool(bad))

# 電線の色。信号の 1 文字ごとに決め、秋月電子の 10 色の電線をちょうど 1 色ずつ使う。
COLORS = {'G': ('黒', '#35373a'), 'V': ('赤', '#d8342b'), 'B': ('橙', '#ee7d22'), 'K': ('黄', '#e9c62c'), 'C': ('黄', '#e9c62c'), 'D': ('緑', '#2f9a55'),
          'S': ('青', '#2f6fd0'), 'M': ('白', '#f1efe8'), 'I': ('紫', '#8650b3'), 'L': ('灰', '#8d9194'), 'R': ('茶', '#7d4f2e')}
ABOUT = {  # 名前、短い名前、両端の基板、説明
    'S': ('センサーへの電線 (6 本)', 'センサーへ', ('centre', 'J1'), 'sensor', 'センサーの電源と信号を通す。電池の手前を越え、ボール受けの横を通る。'),
    'R': ('右の接点への電線 (5 本)', '右の接点へ', ('centre', 'J2'), 'link', '右手の電源と信号を通す。余った長さは、電池と壁の間に入れる。'),
    'L': ('左の接点への電線 (5 本)', '左の接点へ', ('centre', 'J3'), 'link-left', '左手の電源と信号を通す。余った長さは、電池と壁の間に入れる。'),
    'K': ('クリックと電池への電線 (4 本)', 'クリックへ', ('centre', 'J4'), 'click', '左右のクリックの信号と、電池の + を通す。ボール受けの下を通る。'),
}
TO = {'S': 'SENSOR', 'R': 'RIGHT', 'L': 'LEFT', 'K': 'CLICK'}  # 主基板の穴の横に印刷した名前
point = lambda p: [round(v, 2) for v in p]
out = []
for k, (name, short, (board, ref), far, about) in ABOUT.items():
    nets = [BOARDS[board]['parts'][ref][3][str(i + 1)] for i in range(len(W[k]))]
    letters = [small.letter(n) for n in nets]
    size = LENGTH[k]
    size = f'どれも {size[0]} mm' if len(set(size)) == 1 else '順に ' + '、'.join(map(str, size)) + ' mm'
    marks = '、'.join(f'{n} ({COLORS[n][0]})' for n in letters)
    lines = []
    for c, (p, u), (q, v) in zip(W[k], holes(board, ref), holes({'link': 'link@right', 'link-left': 'link@left'}.get(far, far), {'R': 'J2', 'L': 'J2'}.get(k, 'J1'))):
        # 両端は穴を抜け、反対の面に少し出る。
        lines.append([point(p - u * (T + 0.6)), *map(point, c.p), point(q - v * (T + 0.6))])
    out.append({'id': k, 'name': name, 'short': short, 'ends': [board, far], 'colors': [COLORS[n][1] for n in letters], 'w': lines,
                'from': f'{ref} ({TO[k]})', 'leads': [[n, *COLORS[n]] for n in letters], 'cut': size,
                'text': f'{about}両端を基板の穴に通し、反対の面ではんだ付けする。同じ文字の穴どうしをつなぐ。1 番から {marks} で、切る長さは{size} である (両端の 1.5 mm ずつを含む)。色は、この図での割り当てである。'})
out.append({
    'id': 'B', 'name': '電池の線 (2 本、後から足す)', 'short': '電池から (後から)', 'ends': [None, 'click'], 'ghost': 1, 'colors': ['#35373a', '#d8342b'],
    'w': [[point(p) for p in c.p] for c in W['B']],
    'plug': {'at': [-5.2, -97.95, 7.45], 'flange': [2.0, 5.8, 4.5], 'body': [4.6, 4.8, 3.2], 'in': [-3.3, 0, -0.5]},
    'text': f'電池に付いている線で、白いプラグ (JST PH 2 極) をクリックの基板に差す。はんだ付けは要らない。電池が無い間は、この線も無い。道のりは約 {round(W["B"][0].length)} mm。底板を開けたまま差すため、100 mm 以上の物を選ぶ。',
})
OUT.write_text(json.dumps(out, ensure_ascii=False, separators=(',', ':')), encoding='utf-8')
