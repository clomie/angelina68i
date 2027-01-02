"""持ち運び版キーボードの費用を計算して、コスト表のページ用の JSON を書き出す。

基板は 6 種類を 5 枚ずつ (JLCPCB の最小の注文数) 作り、部品は全部自分ではんだ付けする。金額は 100 円単位に丸める。
料金は 2026-10-22 版の JLCPCB の料金表、部品の値段は 2026-12-31 から 2027-01-02 に店のページで読んだ値である。
はんだ付けする端子の数は、solder/joints.py が書いた joints.json から読む。
"""
import collections
import csv
import json
import pathlib

ROOT = pathlib.Path(__file__).resolve().parents[2]
OUT = ROOT / 'output/pages/cost'
OUT.mkdir(parents=True, exist_ok=True)
YEN = 162.46
# 見積もり画面の値 (5 枚、2027-01-02)。左右は、今の基板の大きさで、厚さ 1.6 mm のときに読んだ。170 x 132 mm の板では、厚さ 1.2 mm と 1.6 mm の値段が同じだったので、1.2 mm でも変わらないと見る。
# 100 x 100 mm 以内の板は、どれも 2 ドルである。
PCB = {'right': 13.80, 'left': 13.40, 'main': 2.0, 'link': 2.0, 'sensor': 2.0, 'click': 2.0}
SHIPPING = 9.64
# 個人で輸入するときは、代金の 6 割が 1 万円以下なら税がかからない。超えると、その 6 割に約 10 % がかかる。
FREE, RATE = 10000, 0.1


def yen(dollars):
    return round(dollars * YEN, -2)


def tax(goods):
    base = 0.6 * goods * YEN
    return 0 if base <= FREE else base * RATE


# 部品、店、買う数、円、使う所 (基板と費目ごとの個数)
SHOP = [
    ('無線モジュール XIAO nRF52840', '秋月電子', '1 個', 1780, {'main-xiao': 1}),
    ('磁石付きの接点、ピン側', 'マルツ', '2 個', 1192.64, {'link-contact': 2}),
    ('磁石付きの接点、受け側', 'マルツ', '2 個', 1048.08, {'hands-contact': 2}),
    ('トラックボールのセンサーとレンズ', 'TALP KEYBOARD', '1 組', 900, {'sensor-sensor': 1}),
    ('MX スイッチ用ソケット', 'TALP KEYBOARD', '70 個 (68 個使う)', 840, {'hands-socket': 68}),
    ('静電気の保護 USBLC6-2SC6', 'マルツ', '4 個', 572, {'hands-small': 2, 'link-small': 2}),
    ('キーを読む IC MCP23017-E/SP', '秋月電子', '2 個', 520, {'hands-ic': 2}),
    ('電線 1 m x 10 色', '秋月電子', '1 組', 400, {'cable-cable': 20}),
    ('トランジスター IRLML6402', '秋月電子', '10 個 (2 個使う)', 330, {'main-small': 2}),
    ('ダイオード 1N4148W', '秋月電子', '80 個 (68 個使う)', 320, {'hands-diode': 68}),
    ('トランジスター 2N7002K', '秋月電子', '40 個 (1 個使う)', 200, {'main-small': 1}),
    ('コンデンサー 10 nF', '秋月電子', '5 個 (2 個使う)', 200, {'sensor-small': 2}),
    ('抵抗 1 kΩ', '秋月電子', '100 個 (6 個使う)', 150, {'main-small': 6}),
    ('抵抗 100 kΩ', '秋月電子', '100 個 (3 個使う)', 150, {'hands-small': 2, 'main-small': 1}),
    ('コンデンサー 0.1 µF', '秋月電子', '20 個 (6 個使う)', 150, {'hands-small': 2, 'sensor-small': 4}),
    ('コンデンサー 1 µF', '秋月電子', '40 個 (4 個使う)', 150, {'hands-small': 2, 'sensor-small': 2}),
    ('コンデンサー 10 µF', '秋月電子', '10 個 (1 個使う)', 150, {'sensor-small': 1}),
    ('Choc 用ソケット', 'TALP KEYBOARD', '10 個 (2 個使う)', 120, {'click-hand': 2}),
    ('抵抗 100 Ω', '秋月電子', '5 個 (2 個使う)', 100, {'main-small': 2}),
    ('抵抗 10 kΩ', '秋月電子', '5 個 (3 個使う)', 100, {'main-small': 2, 'sensor-small': 1}),
    ('コンデンサー 4.7 µF', '秋月電子', '20 個 (1 個使う)', 100, {'sensor-small': 1}),
    ('1.8 V の電源 NCP563SQ18', '秋月電子', '5 個 (1 個使う)', 100, {'sensor-small': 1}),
    ('リセットボタン', '秋月電子', '5 個 (1 個使う)', 100, {'main-hand': 1}),
    ('電源スイッチ', '秋月電子', '1 個', 25, {'main-hand': 1}),
    ('電池用コネクター', '秋月電子', '1 個', 10, {'click-hand': 1}),
]
# 使う数が、基板のデータから作った部品表と合うかを確かめる。接点の基板は 2 枚使う。
bought = collections.Counter()
for r in csv.DictReader((ROOT / 'output/hand/parts.csv').open(encoding='utf-8-sig')):
    if r['店'] and r['基板'] != '電線・電池':
        bought[{'right': 'hands', 'left': 'hands', 'centre': 'main'}.get(r['基板'], r['基板'])] += int(r['個数']) * (2 if r['基板'] == 'link' else 1)
used = collections.Counter()
for *_, uses in SHOP:
    for where, n in uses.items():
        used[where.split('-')[0]] += n
used.pop('cable')
assert bought == used, f'SHOP の個数が部品表と合わない: {bought} {used}'

joints = json.loads((ROOT / 'output/pages/work/joints.json').read_text())
hand = sum(n * (2 if b == 'link' else 1) for b, n in joints.items())
all_shop = sum(r[3] for r in SHOP)
goods = sum(PCB.values())
now = {'pcb': yen(goods), 'mount': 0, 'shop': round(all_shop, -2), 'ship': yen(SHIPPING), 'tax': round(tax(goods), -2)}
# 1 つ前の設計 (コミット 1d91f39) の費用。このスクリプトの同じコミットの版で計算した値である。
OLD = {'pcb': 8500, 'mount': 9700, 'shop': 8100, 'ship': 1600, 'tax': 1100}
options = [
    {'id': 'now', 'method': '全部自分ではんだ付けする', 'state': '今の設計', 'hand': hand, **now, 'total': sum(now.values())},
    {'id': 'before', 'method': '小さな基板 7 枚の細かい部品を、業者に付けてもらう', 'state': '1 つ前の設計', 'hand': 427, **OLD, 'total': sum(OLD.values())},
]

# 図に出す費目。基板、費目の番号、名前、種類、個数、円。費目の番号は drawing.py の item と対応する。
LABEL = {
    'hands-socket': ('MX スイッチ用ソケット', '68 個'), 'hands-ic': ('キーを読む IC', '2 個'), 'hands-diode': ('ダイオード', '68 個'),
    'hands-contact': ('磁石付きの接点 (受け側)', '2 個'), 'hands-small': ('静電気の保護、抵抗、コンデンサー', '8 個'),
    'main-xiao': ('無線モジュール', '1 個'), 'main-hand': ('電源スイッチ、リセットボタン', '2 個'), 'main-small': ('トランジスター、抵抗', '14 個'),
    'link-contact': ('磁石付きの接点 (ピン側)', '2 個'), 'link-small': ('静電気の保護', '2 個'),
    'sensor-sensor': ('センサーとレンズ', '1 組'), 'sensor-small': ('1.8 V の電源、抵抗、コンデンサー', '12 個'),
    'click-hand': ('クリックのソケット、電池用コネクター', '3 個'), 'cable-cable': ('電線', '20 本'),
}
shop, count = collections.Counter(), collections.Counter()
for *_, cost, uses in SHOP:
    for where, n in uses.items():
        # 何枚かの基板で使う部品の値段は、使う数で分ける。
        shop[where] += cost * n / sum(uses.values())
        count[where] += n
for where, n in count.items():
    assert LABEL[where][1].split()[0] == str(n), (where, n)
raw = [(b, 'board', '基板の製造 (各 5 枚)', 'pcb', n, sum(PCB[k] for k in keys) * YEN)
       for b, n, keys in (('hands', '2 種類', ('right', 'left')), *((b, '1 種類', (b,)) for b in ('main', 'link', 'sensor', 'click')))]
raw += [(*where.split('-'), *LABEL[where][:1], 'shop', LABEL[where][1], cost) for where, cost in shop.items()]
raw.append(('ship', 'ship', 'JLCPCB からの送料', 'other', '', SHIPPING * YEN))
if now['tax']:
    raw.append(('tax', 'tax', '輸入の税 (目安)', 'other', '', tax(goods) * YEN))
items = []
for kind, goal in (('pcb', now['pcb']), ('shop', now['shop']), ('other', now['ship'] + now['tax'])):
    # 100 円単位に丸める。種類ごとの合計が上の内訳と合うように、端数の大きい費目から順に切り上げる
    group = [r for r in raw if r[3] == kind]
    up = sorted(group, key=lambda r: r[5] % 100, reverse=True)[:int(goal / 100) - sum(int(r[5] // 100) for r in group)]
    items += [{'board': r[0], 'item': r[1], 'label': r[2], 'kind': r[3], 'count': r[4], 'cost': int(r[5] // 100 + (r in up)) * 100} for r in group]
PLACES = [  # 番号、図の番号、名前、まとまり、説明
    ('hands', 1, '左右の基板 (2 枚)', '左右の基板', 'キーの基板。中央とつなぐ接点も載せる'),
    ('main', 2, '主基板', '中央の基板 5 枚', '無線モジュールと電源のスイッチを載せる'), ('link', 3, '接点の基板 (2 枚)', '中央の基板 5 枚', '左右とつなぐ接点を載せる'),
    ('sensor', 4, 'センサー基板', '中央の基板 5 枚', 'トラックボールの動きを読む'), ('click', 5, 'クリック基板', '中央の基板 5 枚', 'クリックのスイッチ 2 個を載せる'),
    ('cable', 6, '電線 20 本', 'そのほか', '主基板と、中央のほかの 4 枚をつなぐ'), ('ship', '', 'JLCPCB からの送料', 'そのほか', ''), ('tax', '', '輸入の税 (目安)', 'そのほか', '')]
order = [p[0] for p in PLACES]
items.sort(key=lambda r: (order.index(r['board']), r['kind'] != 'pcb', -r['cost']))
for r in items:
    r['id'], r['amount'] = f"{r['board']}-{r['item']}", f"{r['cost']:,} 円" if r['cost'] else '100 円未満'
boards = []
for key, no, name, group, what in PLACES:
    split = {k: sum(r['cost'] for r in items if r['board'] == key and r['kind'] == k) for k in ('pcb', 'shop', 'other')}
    if sum(split.values()):
        boards.append({'id': key, 'no': no, 'board': name, 'group_id': {'左右の基板': 'hands', '中央の基板 5 枚': 'small'}.get(group, 'rest'), 'group': group, 'what': what, **split, 'cost': sum(split.values())})
assert sum(r['cost'] for r in boards) == sum(r['cost'] for r in items) == options[0]['total'], '図の金額の合計が、全体の合計と合わない'

# ここから、部品を業者に付けてもらう場合に増える額。料金表と、JLCPCB で頼める同じ働きの部品の値段で計算した目安である。実装は 2 組からしか頼めない。
SETUP, STENCIL, EXTENDED, JOINT, CONFIRM = 8.18, 1.53, 3.07, 0.0016, 0.45  # Economic
STD_SETUP, STD_STENCIL, STD_FEEDER, STD_PACK = 25.56, 8.21, 1.53, 0.5  # Standard。MX のソケットは、Standard でしか頼めない
PANEL3 = 16.82  # 3 種類の小さな基板を 1 枚に並べた板 (5 枚) の値段
PARTS = {  # 1 個のドル、端子の数、種類の料金がかかるか
    'esd': (.1665, 6, 1), 'small': (.0039, 2, 0), 'diode': (.0123, 2, 0), 'ic': (1.7282, 28, 1), 'socket': (.1493, 2, 1), 'power': (.1632, 3, 1),
    'c10': (.0379, 2, 1), 'pmos': (.079, 3, 0), 'nmos': (.015, 3, 0)}


def fees(parts):
    return 2 * sum(n * PARTS[p][0] + n * PARTS[p][1] * JOINT for p, n in parts.items()) + CONFIRM


def economic(parts, designs=1):
    return fees(parts) + SETUP * designs + STENCIL + EXTENDED * sum(PARTS[p][2] for p in parts)


def standard(parts):
    return fees(parts) + STD_SETUP + STD_STENCIL + STD_FEEDER * len(parts) + STD_PACK


def sides(**parts):
    """左右の基板を、別々の注文で実装に出す費用。"""
    total = 0
    for keys in (36, 32):
        p = {name: keys if n == 'keys' else n for name, n in parts.items()}
        total += standard(p) if 'socket' in p else economic(p)
    return total


centre = economic({'esd': 2, 'small': 11 + 10, 'pmos': 2, 'nmos': 1, 'power': 1, 'c10': 1}, 3) + PANEL3 - 3 * 2.0
steps = [0, sides(diode='keys'), sides(diode='keys', esd=1, small=3), sides(diode='keys', esd=1, small=3, ic=1), sides(diode='keys', esd=1, small=3, ic=1, socket='keys')]
parts = [{'part': '細かい部品 28 個', 'where': '主基板、接点の基板、センサー基板', 'count': 28, 'state': '手はんだ', 'cost': yen(centre)}]
for name, n, before, after in zip(('ダイオード', '静電気の保護、抵抗、コンデンサー', 'キーを読む IC', 'MX スイッチ用ソケット'), (68, 8, 2, 68), steps, steps[1:]):
    parts.append({'part': name, 'where': '左右の基板', 'count': n, 'state': '手はんだ', 'cost': yen(after - before)})

shopping = [{'part': n, 'shop': s, 'amount': a, 'cost': round(c)} for n, s, a, c, _ in SHOP]
extra = [
    {'item': 'ケース (安い樹脂)', 'range': '約 4,000 円', 'note': '室温なら第一候補。長く持つときと暑いときに弱い'},
    {'item': 'ケース (ナイロン)', 'range': '約 11,000〜16,000 円', 'note': '樹脂かナイロンの、どちらか片方'},
    {'item': 'スイッチとキーキャップ 68 個', 'range': '約 7,000〜20,000 円', 'note': '推測。手持ちを使えば要らない'},
    {'item': '電池', 'range': '未定', 'note': '後から足す。国内で買える品はまだ見つけていない'},
    {'item': 'ねじ 46 本', 'range': '約 540 円', 'note': 'マルツで 3 種類を 50 本ずつ買う'},
    {'item': '磁石 8 個', 'range': '110 円', 'note': 'ダイソーの直径 6 mm、厚さ 3 mm の 8 個入り'},
    {'item': 'ボール、ゴム足', 'range': '未計算', 'note': ''},
    {'item': '国内の店の送料', 'range': '約 550〜1,500 円', 'note': '無線モジュールと Choc V2 スイッチを TALP KEYBOARD で、ねじをマルツで買うと、秋月電子の 550 円だけになる'},
    {'item': 'ケースの送料', 'range': '約 1,300〜1,600 円', 'note': 'JLC3DP から OCS か UPS で送る場合。DMM.make は送料無料'}]

code = {'label': 'cost.py', 'value': pathlib.Path(__file__).read_text(), 'type': 'code', 'lang': 'python'}
for name, rows, meta in (('options', options, [code]), ('boards', boards, [code]), ('items', items, [code]), ('parts', parts, [code]), ('shopping', shopping, [code]), ('extra', extra, [])):
    (OUT / f'{name}.json').write_text(json.dumps({'rows': rows, 'meta': meta}, ensure_ascii=False))
for r in options + boards + parts:
    print(list(r.values()))
for r in items:
    print(r['id'], r['label'], r['kind'], r['count'], r['cost'])
print('税込みの部品代', round(all_shop), '店ごと', {s: round(sum(r[3] for r in SHOP if r[1] == s)) for s in {r[1] for r in SHOP}})
