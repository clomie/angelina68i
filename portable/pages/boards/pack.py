"""「部品を載せた基板」のページを書き出す。build123d の Python で実行する。

KiCad の立体データ (glb) を、同じ形をまとめた小さなデータに直し、基板の面の画像を切り出す。
"""

import base64
import csv
import hashlib
import json
import pathlib
import struct
import sys

import numpy as np
from PIL import Image

ROOT = pathlib.Path(__file__).resolve().parents[2]
WORK, PAGE = ROOT / 'output/pages/work', ROOT / 'output/pages/boards'
PAGE.mkdir(parents=True, exist_ok=True)
sys.path[:0] = [str(ROOT / 'case'), str(ROOT / 'tools')]
import dims  # noqa: E402
import hands  # noqa: E402
from outlines import CENTRE, LEFT, RIGHT  # noqa: E402

P = json.loads((WORK / 'parts.json').read_text(encoding='utf-8'))
SHOP = list(csv.DictReader((ROOT / 'tools/shops.csv').open(encoding='utf-8')))
shapes = []
index = {}
b64 = lambda a: base64.b64encode(a.tobytes()).decode()
CT = {5120: np.int8, 5121: np.uint8, 5122: np.int16, 5123: np.uint16, 5125: np.uint32, 5126: np.float32}
NC = {'SCALAR': 1, 'VEC2': 2, 'VEC3': 3, 'VEC4': 4}


def shape(p, n, i, c, metal):
    lo, hi = p.min(0), p.max(0)
    size = np.maximum(hi - lo, 1e-6)
    q = np.round((p - lo) / size * 65535).astype('<u2')
    m = np.clip(np.round(n * 127), -127, 127).astype('i1')
    i = i.astype('<u2' if len(p) < 65536 else '<u4')
    key = hashlib.md5(i.tobytes() + (np.round(p, 2) + 0.0).tobytes() + str(c).encode()).hexdigest()
    if key not in index:
        index[key] = len(shapes)
        shapes.append(
            {
                'o': [round(float(v), 4) for v in lo],
                's': [round(float(v), 4) for v in size],
                'p': b64(q),
                'n': b64(m),
                'i': b64(i),
                'w': 4 if i.dtype.itemsize == 4 else 2,
                'c': c,
                'm': metal,
            }
        )
    return index[key]


boards = {}
for b in P:
    d = (WORK / f'{b}.glb').read_bytes()
    n = struct.unpack('<I', d[12:16])[0]
    j = json.loads(d[20 : 20 + n])
    bin_ = d[20 + n + 8 :]

    def acc(k):
        a = j['accessors'][k]
        v = j['bufferViews'][a['bufferView']]
        t = np.dtype(CT[a['componentType']])
        c = NC[a['type']]
        off = v.get('byteOffset', 0) + a.get('byteOffset', 0)
        st = v.get('byteStride')
        if st and st != t.itemsize * c:
            return np.stack([np.frombuffer(bin_, t, c, off + st * r) for r in range(a['count'])])
        return np.frombuffer(bin_, t, a['count'] * c, off).reshape(-1, c)

    def local(x):
        M = np.eye(4)
        if 'matrix' in x:
            return np.array(x['matrix']).reshape(4, 4).T
        if 'scale' in x:
            M = np.diag(x['scale'] + [1])
        if 'rotation' in x:
            a, bb, c, w = x['rotation']
            R = np.eye(4)
            R[:3, :3] = [
                [1 - 2 * (bb * bb + c * c), 2 * (a * bb - c * w), 2 * (a * c + bb * w)],
                [2 * (a * bb + c * w), 1 - 2 * (a * a + c * c), 2 * (bb * c - a * w)],
                [2 * (a * c - bb * w), 2 * (bb * c + a * w), 1 - 2 * (a * a + bb * bb)],
            ]
            M = R @ M
        if 'translation' in x:
            T = np.eye(4)
            T[:3, 3] = x['translation']
            M = T @ M
        return M

    Z = np.array([[1000, 0, 0, 0], [0, 0, -1000, 0], [0, 1000, 0, 0], [0, 0, 0, 1.0]])  # y が上の m から、z が上の mm へ
    parts = {}
    body = None
    raw = {}

    def walk(k, M, ref, R):
        global body
        x = j['nodes'][k]
        L = local(x)
        name = x.get('name', '')
        if name in P[b]['parts']:
            ref = name
            parts[ref] = {'t': M @ L, 's': []}
            R = np.eye(4)
        elif ref:
            R = R @ L
        else:
            M = M @ L
        if 'mesh' in x:
            for pr in j['meshes'][x['mesh']]['primitives']:
                mt = j['materials'][pr['material']]['pbrMetallicRoughness']
                c = [round(v, 3) for v in mt['baseColorFactor'][:3]]
                p = acc(pr['attributes']['POSITION']).astype(float)
                nn = acc(pr['attributes']['NORMAL']).astype(float)
                i = acc(pr['indices']).ravel()
                if ref:
                    pp = (R[:3, :3] @ p.T).T + R[:3, 3]
                    m = (R[:3, :3] @ nn.T).T
                    raw.setdefault((ref, tuple(c)), []).append((pp * 1000, m, i))
                else:
                    W = Z @ M
                    pp = (W[:3, :3] @ p.T).T + W[:3, 3]
                    m = (W[:3, :3] @ nn.T).T / 1000
                    raw.setdefault((None, (0, 0, 0)), []).append((pp, m, i))
        for q in x.get('children', []):
            walk(q, M @ L if name in P[b]['parts'] else M, ref, R)

    for r in j['scenes'][0]['nodes']:
        walk(r, np.eye(4), None, np.eye(4))
    for (ref, c), g in raw.items():
        off = np.cumsum([0] + [len(x[0]) for x in g[:-1]])
        k = shape(
            np.vstack([x[0] for x in g]),
            np.vstack([x[1] for x in g]),
            np.concatenate([x[2].astype(np.int64) + o for x, o in zip(g, off)]),
            list(c),
            max(c) - min(c) < 0.06 and min(c) > 0.45,
        )
        if ref:
            parts[ref]['s'].append(k)
        else:
            body = k
    out = []
    for ref, v in parts.items():
        W = Z @ v['t']
        W = W @ np.diag([0.001, 0.001, 0.001, 1])
        out.append({'r': ref, 't': [round(float(q), 4) for q in W.T.ravel()], 's': v['s'], 'a': bool(P[b]['parts'][ref]['lcsc'])})
    x0, y0, x1, y1 = P[b]['box']
    for s in ('top', 'bottom'):
        im = Image.open(WORK / f'{b}-{s}.png').convert('RGBA')
        im = im.crop(im.getchannel('A').point(lambda v: 255 if v > 40 else 0).getbbox())
        bg = Image.new('RGB', im.size, (30, 62, 45))
        bg.paste(im, (0, 0), im)
        big = 3072 if b in ('right', 'left') else 2048 if b in ('centre', 'click') else 1280
        bg.thumbnail((big, big), Image.LANCZOS)
        bg.save(PAGE / f'{b}-{s}.jpg', quality=86, optimize=True)
        bg.thumbnail((1024 if b in ('right', 'left') else 640,) * 2, Image.LANCZOS)
        bg.save(PAGE / f'{b}-{s}-s.jpg', quality=82, optimize=True)
    for q in out:
        v = P[b]['parts'][q['r']]
        row = [r for r in SHOP if (r['LCSC'] == v['lcsc'] if v['lcsc'] else r['フットプリント'] == v['fp'] and r['値'] in ('', v['value']))]
        assert len(row) == 1, (b, q['r'], v, len(row))
        q['n'] = row[0]['部品']
        q['m'] = row[0]['型番']
        q['k'] = v['pads']
    boards[b] = {'box': [x0, -y1, x1, -y0], 't': P[b]['t'], 'body': body, 'parts': out}
    print(b, len(out), '部品', sorted(set(P[b]['parts']) - set(parts))[:12])
# 左右の基板に通すピンは、口の基板の側だけで描く
for b in ('right', 'left'):
    boards[b]['parts'] = [q for q in boards[b]['parts'] if P[b]['parts'][q['r']]['fp'] != 'PinPair_P2.54mm']
# 接点の基板は左右で同じ設計だが、主基板の側を向くコネクターだけを付ける。口の基板は左右で同じ物を使う
v = boards['link']
boards['link-left'] = {**v, 'img': 'link', 'parts': [q for q in v['parts'] if q['r'] != 'J2']}
boards['port-left'] = {**boards['port'], 'img': 'port'}
boards['link'] = {**v, 'parts': [q for q in v['parts'] if q['r'] != 'J3']}


# キーボードの中での置き方。列ごとの 4x4 行列 (基板の座標から、ケースの座標へ)
def mat(X, Y, Z_, o):
    return [*X, 0, *Y, 0, *Z_, 0, *[round(v, 4) for v in o], 1]


def at(ox, oy, z, cx, cy, turn=False):  # (cx,cy) は KiCad の原点
    k = -1 if turn else 1
    return mat((k, 0, 0), (0, k, 0), (0, 0, 1), (ox - k * cx, oy + k * cy, z))


H = hands.ORIGIN
c = 100.0
T = 1.2
dz = (0, dims.sensor_dir[1], dims.sensor_dir[2])
uy = (0, dims.sensor_dir[2], -dims.sensor_dir[1])
f = 17 + 7.4 - T
o = [0, dims.ball_y + f * dz[1], dims.ball_z + f * dz[2]]
place = [
    ['right', at(0, 0, dims.pcb_z, *H)],
    ['left', at(0, 0, dims.pcb_z, *H)],
    ['centre', at(0, 0, dims.main_top - T, c, c)],
    ['link', mat((1, 0, 0), (0, -1, 0), (0, 0, -1), (20 - c, dims.port_y - c, dims.link_z + T))],
    ['link-left', mat((-1, 0, 0), (0, 1, 0), (0, 0, -1), (-20 + c, dims.port_y + c, dims.link_z + T))],
    ['click', mat((-1, 0, 0), (0, 1, 0), (0, 0, -1), (c, -115 + c, dims.click_pcb))],
    ['sensor', mat((1, 0, 0), uy, dz, (-c, o[1] + c * uy[1], o[2] + c * uy[2]))],
    ['port', mat((1, 0, 0), (0, -1, 0), (0, 0, -1), (hands.PORT_X - c, dims.port_y - c, dims.link_z + T))],
    ['port-left', mat((-1, 0, 0), (0, 1, 0), (0, 0, -1), (-hands.PORT_X + c, dims.port_y + c, dims.link_z + T))],
]


def loop(s):
    f = s.face()
    f = f if hasattr(f, 'outer_wire') else f.face()
    w = f.outer_wire()
    return [[round(q.X, 2), round(q.Y, 2)] for q in (w.position_at(k / 160) for k in range(160))]


data = json.dumps(
    {
        'shapes': shapes,
        'boards': boards,
        'place': place,
        'outlines': [[[x, y, round(dims.bottom(y), 2)] for x, y in loop(s)] for s in (RIGHT, LEFT, CENTRE)],
        'ball': [0, dims.ball_y, dims.ball_z, dims.ball_d / 2],
        'slope': dims.slope,
        'battery': [dims.battery_y, round(dims.bottom(dims.battery_y) + dims.floor_t + 0.1, 3)],
    },
    separators=(',', ':'),
)
(PAGE / 'boards.json').write_text(data)
# 読み込みの進み具合を示すため、データの大きさをページに書き込む
html = pathlib.Path(__file__).with_name('index.html').read_text(encoding='utf-8')
assert html.count('BOARDS_SIZE') == 1
(PAGE / 'index.html').write_text(html.replace('BOARDS_SIZE', str(len(data))), encoding='utf-8')
