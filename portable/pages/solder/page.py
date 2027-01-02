"""「手はんだの細かさ」のページを書き出す。文は page.html にあり、部品の一覧・端子の形・値段をここで差し込む。"""

import csv
import json
import pathlib
import re
from collections import OrderedDict

from PIL import Image

ROOT = pathlib.Path(__file__).resolve().parents[2]
OUT = ROOT / 'output/pages/solder'
sh = json.loads((ROOT / 'output/pages/work/shapes.json').read_text())


def refs(s):
    r = s.split()
    n = [int(re.sub(r'\D', '', x)) for x in r]
    return '、'.join(r) if len(r) < 4 or n[-1] - n[0] != len(r) - 1 else f'{r[0]}〜{r[-1]}'


A = OrderedDict()
B = OrderedDict((k, OrderedDict()) for k in ('left', 'right', 'centre', 'link', 'sensor', 'click'))
for r in csv.DictReader((ROOT / 'output/hand/parts.csv').open(encoding='utf-8-sig')):
    n = int(r['個数'])
    mult = 2 if r['基板'] == 'link' else 1
    note = re.sub(r'^\d+ 個入り。?', '', r['注意'])
    if r['URL']:
        a = A.setdefault(r['URL'], [r['部品'], r['型番'], 0, r['店']])
        a[2] += n * mult
    if r['基板'] in B:
        k = (r['部品'], r['型番'])
        b = B[r['基板']]
        if k in b:
            b[k][0] = b[k][0] + ' ' + r['記号']
            b[k][3] += n
        else:
            b[k] = [r['記号'], r['部品'], r['型番'], n, r['店'], r['URL'], note]
B = {k: [[refs(' '.join(sorted(x[0].split(), key=lambda q: int(re.sub(r'\D', '', q))))), *x[1:]] for x in v.values()] for k, v in B.items()}


def pads(n):
    return [[round(x, 3), round(y, 3), w, h, d, 1 if s in (0, 2) else 0] for _, x, y, w, h, _r, d, s in sh[n]]


K = {
    k: pads(v)
    for k, v in dict(
        mx='SW_MX_Hotswap',
        d='D_SOD-123_Long',
        c='C_0603_1608Metric_Pad1.08x0.95mm_HandSolder',
        t6='SOT-23-6_Long',
        t4='SC-82AB_Long',
        sl='SW_Slide_SK-12D11VG3',
        ct='Contact_HC-CX_PH254_1x06',
        wire='WirePads_1x05',
        cap='C_0805_2012Metric_Pad1.18x1.45mm_HandSolder',
        u1='PMW3610DM-SUDU',
        dip='DIP-28_W7.62mm',
        q='SOT-23_Long',
        bat='JST_PH_S2B-PH-K_1x02_P2.00mm_Horizontal',
    ).items()
}
K['dip'] = [p for p in K['dip'] if p[1] < 11]
K['x'] = [p for p in pads('XIAO_nRF52840') if p[1] < -6]
body = dict(
    mx=[-5.85, -6.4, 10.4, 5.1],
    d=[-1.35, -0.8, 2.7, 1.6],
    c=[-0.8, -0.4, 1.6, 0.8],
    t6=[-0.8, -1.45, 1.6, 2.9],
    t4=[-0.625, -1, 1.25, 2],
    sl=[-4.35, -2.15, 8.7, 4.3],
    dip=[0.6, -1.4, 6.4, 12.9],
    q=[-0.65, -1.45, 1.3, 2.9],
    ct=[-12.33, 1.65, 24.66, 4],
    cap=[-1, -0.625, 2, 1.25],
)
# 商品ページの番号: (買う単位, 1 個の税込価格)。2026-12-31 から 2027-01-02 に店のページで確かめた。
STOCK = {
    'g111795': (5, 20),
    'g111797': (5, 20),
    'g130351': (100, 1.5),
    'g130357': (100, 1.5),
    'g102553': (10, 33),
    'g104256': (40, 5),
    'g109525': (5, 20),
    'g114559': (20, 7.5),
    'g107549': (40, 3.75),
    'g131147': (20, 5),
    'g117593': (10, 15),
    'g115631': (5, 40),
    'g116985': (40, 4),
    'g109486': (1, 260),
    'g117341': (1, 1780),
    'g115703': (1, 25),
    'g114890': (5, 20),
    'g112633': (1, 10),
    'g111640': (1, 400),
    'mx-kailh-pcbsocket-10': (10, 12),
    'pmw3610dm-sudu-lm18-lsi': (1, 900),
    'choc-kailh-pcbsocket-10': (10, 12),
    '15938409': (1, 143),
    '78938247': (1, 596.32),
    '78938275': (1, 524.04),
}
G = {'TALP KEYBOARD': [], '秋月電子': [], 'マルツ': []}
total = {k: 0 for k in G}
for u, (p, m, q, s) in A.items():
    unit, yen = STOCK[u.rstrip('/').split('/')[-1]]
    n = -(-q // unit) * unit
    total[s] += n * yen
    G[s].append([p, m, f'{q}個', (f'{n}個で' if n != q else '') + f'{round(n * yen):,}円', u, s])
buy = [
    ['TALP KEYBOARD', 'ソケットとセンサーです。', G['TALP KEYBOARD']],
    ['秋月電子', '無線モジュール、IC、トランジスター、ダイオード、抵抗、コンデンサー、スイッチ、ボタン、電池のコネクター、電線です。', G['秋月電子']],
    ['マルツ', '左右と中央をつなぐ磁石付きの接点と、静電気の保護部品です。接点は取り寄せです。', G['マルツ']],
]
print({k: round(v) for k, v in total.items()}, round(sum(total.values())), {k: len(v) for k, v in G.items()})
Z = {f.stem: list(Image.open(f).size) for f in sorted((OUT / 'img').glob('*.png'))}
WHERE = {'sensor': 'センサー基板 J1', 'link': '右の接点の基板 J2', 'link-left': '左の接点の基板 J2', 'click': 'クリック基板 J1'}
# 電線の長さと色は、「部品を載せた基板」のデータ (cables.json) から読む。
wires = [[c['from'], WHERE[c['ends'][1]], c['leads'], c['cut']] for c in json.loads((ROOT / 'output/pages/boards/cables.json').read_text()) if 'leads' in c]
P = json.dumps({'wires': wires, 'pads': K, 'body': body, 'boards': B, 'buy': buy, 'size': Z}, ensure_ascii=False, separators=(',', ':'))
t = pathlib.Path(__file__).with_name('page.html').read_text(encoding='utf-8')
assert t.count('/*DATA*/') == 1
(OUT / 'index.html').write_text(t.replace('/*DATA*/', P.replace('</', '<\\/')), encoding='utf-8')
print(len(P), {k: len(v) for k, v in B.items()})
