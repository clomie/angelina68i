"""持ち運び版キーボードの費用を計算して、コスト表のページ用の JSON を書き出す。

基板は 5 枚、実装は 2 枚 (JLCPCB の最小の注文数) で計算する。金額は 100 円単位に丸める。
料金は 2026-10-22 版の JLCPCB の料金表、部品の単価は 2026-12-30 から 2027-01-02 に部品のページで読んだ値である。
joints.json は、実装を頼む板から joints.py で数えた、部品ごとの端子の数である。磁石付きの接点は自分で付けるので、そこに入らない。
"""
import collections
import json
import pathlib

OUT = pathlib.Path(__file__).resolve().parents[2] / 'output/pages/cost'
YEN = 162.46
SETUP, STENCIL, EXTENDED, JOINT, CONFIRM = 8.18, 1.53, 3.07, 0.0016, 0.45  # Economic
STD_SETUP, STD_STENCIL, STD_FEEDER, STD_PACK, FIXTURE = 25.56, 8.21, 1.53, 0.5, 16.42  # Standard
HAND, HAND_JOINT = 3.58, 0.0164  # 穴に足を通す部品を付ける手間 (注文ごと、端子ごと)
PCB = {'right': 13.80, 'left': 13.40, 'panel4': 20.88, 'panel3': 16.82, 'plug': 8.70}  # 見積もり画面の値
SHIPPING = 9.64
TAX = 0.6 * 0.1  # 個人で輸入するときの目安。代金の 6 割に 10 % がかかる
PRICE = {'C15849': .0087, 'C1779': .0195, 'C14663': .0039, 'C57112': .0045, 'C95841': .0379, 'C8598': .0236, 'C5370430': 1.0486,
         'C165948': .1871, 'C22775': .0014, 'C21190': .0015, 'C22808': .0017, 'C25804': .0014, 'C7519': .1665, 'C21659': .1632,
         'C23192': .0015, 'C47023': 1.7282, 'C81598': .0123, 'C5156480': .1493, 'C262553': .12, 'C15127': .079, 'C8545': .015,
         'C22935': .0014, 'C4190': .0014, 'PIN': 1.69, 'RECV': 1.48}
KIND_FEE = {'C95841', 'C5370430', 'C165948', 'C7519', 'C21659', 'C47023', 'C5156480', 'C262553', 'PIN', 'RECV'}
LEGS = {'PIN': 6, 'RECV': 6}  # 磁石付きの接点の足の数。実装に出すと、手間の料金がかかる

joints = json.loads((OUT / 'joints.json').read_text())
per = {code: n for _, code, n in joints['panel']}
per.update({'C81598': 2, 'C47023': 28, 'C5156480': 2, **LEGS})


def fees(parts, designs=1):
    smd = sum(n * per[c] for c, n in parts.items() if c not in LEGS)
    legs = sum(n * per[c] for c, n in parts.items() if c in LEGS)
    return 2 * sum(n * PRICE[c] for c, n in parts.items()) + 2 * smd * JOINT + CONFIRM + (HAND + 2 * legs * HAND_JOINT if legs else 0)


def economic(parts, designs=1):
    return fees(parts) + SETUP * designs + STENCIL + EXTENDED * len(KIND_FEE & set(parts))


def standard(parts, designs=1, fixture=False):
    return fees(parts) + STD_SETUP * designs + STD_STENCIL + STD_FEEDER * len(parts) + STD_PACK + FIXTURE * fixture


def change(parts, **delta):
    out = collections.Counter(parts)
    for code, n in delta.items():
        out[code] += n
    return collections.Counter({c: n for c, n in out.items() if n > 0})


def yen(dollars):
    return round(dollars * YEN, -2)


PIN, RECV, FFC, ESD, DIODE, IC, SOCKET = 'PIN', 'RECV', 'C262553', 'C7519', 'C81598', 'C47023', 'C5156480'
rows = joints['panel']


def count(hundreds):
    return collections.Counter(code for ref, code, _ in rows if ''.join(filter(str.isdigit, ref))[0] in hundreds)


link, sensor, main, click, port = (count(h) for h in ('12', '3', '4', '5', '67'))
panel = link + sensor + main + click + port
SIDE = {'right': 36, 'left': 32}  # ダイオードとソケットの数


def sides(*codes, more=None):
    """左右の基板を、別々の注文で実装に出す費用。ソケットを含むときは、料金の高い Standard になる。"""
    total = 0
    for n in SIDE.values():
        p = collections.Counter({c: 1 if c == IC else n for c in codes}) + collections.Counter(more or {})
        total += standard(p) if SOCKET in codes else economic(p)
    return total


SHOP = [  # 部品, 店, 買う数, 円
    ('無線モジュール XIAO nRF52840', '秋月電子', '1 個', 1780), ('トラックボールのセンサーとレンズ', 'TALP KEYBOARD', '1 組', 900),
    ('MX スイッチ用ソケット', 'TALP KEYBOARD', '70 個 (68 個使う)', 840), ('IO エキスパンダー MCP23017-E/SP', '秋月電子', '2 個', 520),
    ('磁石付きの接点、ピン側', 'マルツ', '2 個', 1193), ('磁石付きの接点、受け側', 'マルツ', '2 個', 1048),
    ('平たいケーブル (FFC) 30 mm', 'マルツ', '2 本', 544), ('平たいケーブル (FFC) 76 mm', 'マルツ', '2 本', 559),
    ('ダイオード 1N4148W', '秋月電子', '80 個 (68 個使う)', 320), ('コンデンサー 1 µF', '秋月電子', '40 個 (2 個使う)', 150), ('Choc 用ソケット', 'TALP KEYBOARD', '10 個 (2 個使う)', 120),
    ('リセットボタン', '秋月電子', '5 個 (1 個使う)', 100), ('ピンヘッダー', '秋月電子', '40 ピン (12 ピン使う)', 35), ('電源スイッチ', '秋月電子', '1 個', 25), ('電池用コネクター', '秋月電子', '1 個', 10)]
price = {name: cost for name, *_, cost in SHOP}
all_shop, diodes, small = sum(price.values()), price['ダイオード 1N4148W'], price['コンデンサー 1 µF'] + price['ピンヘッダー']
contacts = price['磁石付きの接点、ピン側'] + price['磁石付きの接点、受け側']
PANEL = {3: PCB['panel3'], 4: PCB['panel4'], 5: PCB['panel4'] + (PCB['panel4'] - PCB['panel3'])}  # 設計の種類の数ごとの基板代
ONE = {ESD: 1, 'C15849': 1, 'C14663': 2, 'C23192': 1}  # 口を左右の基板と一体にするときに、片側に載せる物
no_port = link + sensor + main + click
# 3.5 mm 4 極のジャック 2 個とプラグ 2 個は手はんだにする。中央は、左右への FFC のコネクター 2 個をやめ、静電気の保護 2 個を主基板に載せる
jack = change(sensor + main + click, C262553=-2, C7519=2)
# 1 台で手ではんだ付けする数。REST は左右の基板のピンヘッダーとコンデンサー、CONTACTS は接点 4 個、CENTRE は中央のほかの部品である
SOCKETS, CHIPS, DIODES, REST, CONTACTS, CENTRE = 136, 56, 136, 28, 24, 47
ALL = SOCKETS + CHIPS + DIODES + REST + CONTACTS + CENTRE
METHODS = [  # 番号, 名前, 説明, 手はんだの数, 板の設計の数, 左右の実装費, 中央の実装費, 国内の店
    ('now', '口を分けて、左右の基板と接点は手はんだ', '今の設計', ALL, 5, 0, economic(panel, 5), all_shop),
    ('contacts', '口を分けて、接点も実装に出す', '手はんだを減らしたいときの選択肢', ALL - CONTACTS, 5, 0, economic(change(panel, PIN=2, RECV=2), 5), all_shop - contacts),
    ('diodes', '口を分けて、ダイオードだけ左右で頼む', '手はんだを減らしたいときの選択肢', ALL - DIODES, 5, sides(DIODE), economic(panel, 5), all_shop - diodes),
    ('one', '口を一体にして、左右の細かい部品も頼む', '不採用: 高い', ALL - REST, 4, sides(more=ONE), economic(no_port, 4), all_shop - small),
    ('one-diodes', '口を一体にして、左右の細かい部品とダイオードも頼む', '不採用: 高い', ALL - REST - DIODES, 4, sides(DIODE, more=ONE), economic(no_port, 4), all_shop - small - diodes),
    ('jack', '3.5 mm 4 極プラグでつなぐ', '不採用: 線が 1 本減り、プラグが 14 mm 出る', ALL - REST - CONTACTS + 16, 3, 0, economic(jack, 3), all_shop - contacts - price['平たいケーブル (FFC) 30 mm'] - price['ピンヘッダー'] + 2 * 50 + 2 * 275)]

options = []
for key, name, state, hand, designs, side, centre, shop in METHODS:
    pcb = PCB['right'] + PCB['left'] + PANEL[designs]
    row = {'pcb': yen(pcb), 'hands': yen(side), 'centre': yen(centre), 'shop': round(shop, -2), 'ship': yen(SHIPPING), 'tax': yen((pcb + side + centre) * TAX)}
    options.append({'id': key, 'method': name, 'state': state, 'hand': hand, **row, 'total': sum(row.values())})

assembly = economic(panel, 5)


def alone(parts, kinds):
    """その基板だけにかかる分。何枚かで使う部品の種類の料金は含めない。"""
    return fees(parts) - CONFIRM + SETUP + EXTENDED * kinds


def single(code):
    return EXTENDED + 2 * PRICE[code] + 2 * per[code] * JOINT


# 図に出す費目。基板、費目の番号、名前、種類、個数、円。費目の番号は drawing.py の item と対応する。
# 7 枚を並べた板の製造費は 1 枚の値段なので、基板ごとに分けない。
COUNT = {'main': (main, 0), 'link': (link, 0), 'port': (port, 0), 'sensor': (sensor, 2), 'click': (click, 0)}
known = {'link': {}, 'port': {}, 'sensor': {'power': single('C21659'), 'c10': single('C95841')}, 'main': {}, 'click': {}}
LABEL = {('sensor', 'power'): ('1.8 V の電源', '1 個'),
         ('sensor', 'c10'): ('10 µF のコンデンサー', '1 個'), ('link', 'small'): ('静電気の保護、FFC のコネクター', '4 個'), ('port', 'small'): ('静電気の保護、抵抗、コンデンサー', '6 個'),
         ('main', 'small'): ('FFC のコネクター、トランジスター、抵抗', f'{sum(main.values())} 個'), ('sensor', 'small'): ('FFC のコネクター、ほかの抵抗とコンデンサー', f'{sum(sensor.values()) - 2} 個'),
         ('click', 'small'): ('FFC のコネクター', '1 個')}
raw = [('hands', 'board', '基板の製造', 'pcb', '2 種類', (PCB['right'] + PCB['left']) * YEN), ('panel', 'board', '7 枚を並べた板の製造', 'pcb', '1 種類', PANEL[5] * YEN)]
for b, (parts_, kinds) in COUNT.items():
    raw.append((b, 'setup', '実装の基本料金', 'setup', '1 種類', SETUP * YEN))
    raw += [(b, i, *LABEL[b, i][:1], 'mount', LABEL[b, i][1], d * YEN) for i, d in known[b].items()]
    raw.append((b, 'small', LABEL[b, 'small'][0], 'mount', LABEL[b, 'small'][1], (alone(parts_, kinds) - SETUP - sum(known[b].values())) * YEN))
raw.append(('shared', 'shared', '7 枚に共通の料金', 'mount', '', (STENCIL + CONFIRM + 2 * EXTENDED) * YEN))
assert abs(sum(r[5] for r in raw if r[3] in ('setup', 'mount')) - assembly * YEN) < 1, '実装費の割り当てに漏れがある'
for b, i, label, n, names in (
        ('hands', 'socket', 'MX スイッチ用ソケット', '68 個', ['MX スイッチ用ソケット']), ('hands', 'ic', 'キーを読む IC (IO エキスパンダー)', '2 個', ['IO エキスパンダー MCP23017-E/SP']),
        ('hands', 'diode', 'ダイオード', '68 個', ['ダイオード 1N4148W']), ('hands', 'small', 'コンデンサー、ピンヘッダー', '8 個', ['コンデンサー 1 µF', 'ピンヘッダー']),
        ('main', 'xiao', '無線モジュール', '1 個', ['無線モジュール XIAO nRF52840']), ('main', 'hand', '電源スイッチ、リセットボタン', '2 個', ['電源スイッチ', 'リセットボタン']),
        ('link', 'contact', '磁石付きの接点 (ピン側)', '2 個', ['磁石付きの接点、ピン側']), ('port', 'contact', '磁石付きの接点 (受け側)', '2 個', ['磁石付きの接点、受け側']),
        ('sensor', 'sensor', 'センサーとレンズ', '1 組', ['トラックボールのセンサーとレンズ']), ('click', 'hand', 'クリックのソケット、電池用コネクター', '3 個', ['Choc 用ソケット', '電池用コネクター']),
        ('cable', 'cable', '平たいケーブル (FFC)', '4 本', ['平たいケーブル (FFC) 30 mm', '平たいケーブル (FFC) 76 mm'])):
    raw.append((b, i, label, 'shop', n, sum(price.pop(x) for x in names)))
assert not price, f'どの基板にも割り当てていない部品がある: {list(price)}'
raw += [('ship', 'ship', 'JLCPCB からの送料', 'other', '', SHIPPING * YEN), ('tax', 'tax', '輸入の税 (目安)', 'other', '', (PCB['right'] + PCB['left'] + PANEL[5] + assembly) * TAX * YEN)]
now = options[0]
items = []
for kinds, goal in ((('pcb',), now['pcb']), (('setup', 'mount'), now['centre']), (('shop',), now['shop']), (('other',), now['ship'] + now['tax'])):
    # 100 円単位に丸める。種類ごとの合計が上の内訳と合うように、端数の大きい費目から順に切り上げる
    group = [r for r in raw if r[3] in kinds]
    up = sorted(group, key=lambda r: r[5] % 100, reverse=True)[:int(goal / 100) - sum(int(r[5] // 100) for r in group)]
    items += [{'board': r[0], 'item': r[1], 'label': r[2], 'kind': r[3], 'count': r[4], 'cost': int(r[5] // 100 + (r in up)) * 100} for r in group]
order = [r[:2] for r in raw]
items.sort(key=lambda r: order.index((r['board'], r['item'])))
for r in items:
    r['id'], r['amount'] = f"{r['board']}-{r['item']}", f"{r['cost']:,} 円" if r['cost'] else '100 円未満'
PLACES = [  # 番号、図の番号、名前、まとまり、説明
    ('hands', 1, '左右の基板 (2 枚)', '左右の基板', 'キーの基板。全部手ではんだ付けする'), ('panel', '', '7 枚を並べた板の製造', '小さな基板 7 枚', '100 x 100 mm の板 1 枚として頼む'),
    ('main', 2, '主基板', '小さな基板 7 枚', '無線モジュールと電源のスイッチを載せる'), ('link', 3, '接点の基板 (2 枚)', '小さな基板 7 枚', '中央の側の接点を載せる'), ('port', 4, '口の基板 (2 枚)', '小さな基板 7 枚', '左右の側の接点を載せ、左右の基板に重ねる'),
    ('sensor', 5, 'センサー基板', '小さな基板 7 枚', 'トラックボールの動きを読む'), ('click', 6, 'クリック基板', '小さな基板 7 枚', 'クリックのスイッチ 2 個を載せる'), ('shared', '', '7 枚に共通の料金', '小さな基板 7 枚', '静電気の保護と FFC のコネクターの種類の料金、はんだを塗る型の代金など'),
    ('cable', 7, '平たいケーブル 4 本', 'そのほか', '主基板と、中央のほかの 4 枚をつなぐ'), ('ship', '', 'JLCPCB からの送料', 'そのほか', ''), ('tax', '', '輸入の税 (目安)', 'そのほか', '')]
boards = []
for key, no, name, group, what in PLACES:
    split = {k: sum(r['cost'] for r in items if r['board'] == key and r['kind'] == k) for k in ('pcb', 'setup', 'mount', 'shop', 'other')}
    boards.append({'id': key, 'no': no, 'board': name, 'group_id': {'左右の基板': 'hands', '小さな基板 7 枚': 'small'}.get(group, 'rest'), 'group': group, 'what': what, **split, 'cost': sum(split.values())})
assert sum(r['cost'] for r in boards) == sum(r['cost'] for r in items) == now['total'], '図の金額の合計が、全体の合計と合わない'


def part(name, where, code):
    n = panel[code]
    return {'part': name, 'where': where, 'count': n, 'state': '頼む', 'cost': yen(EXTENDED + 2 * n * PRICE[code] + 2 * n * per[code] * JOINT)}


parts = [
    {'part': '5 種類の基板を実装に出す基本料金と、はんだを塗る型の代金', 'where': '中央の基板、口の基板', 'count': 5, 'state': '頼む', 'cost': yen(5 * SETUP + STENCIL + CONFIRM)},
    part('静電気の保護', '接点の基板、口の基板', ESD), part('FFC のコネクター', '中央の基板', FFC),
    part('1.8 V の電源', 'センサー基板', 'C21659'), part('10 µF のコンデンサー', 'センサー基板', 'C95841')]
rest = panel - collections.Counter({c: 99 for c in (ESD, FFC, 'C21659', 'C95841')})
parts.append({'part': '抵抗、コンデンサー、トランジスターなど残り全部', 'where': '中央の基板、口の基板', 'count': sum(rest.values()), 'state': '頼む', 'cost': max(0, yen(assembly) - sum(p['cost'] for p in parts))})
parts.append({'part': '磁石付きの接点', 'where': '接点の基板、口の基板', 'count': 4, 'state': '手はんだ', 'cost': yen(economic(change(panel, PIN=2, RECV=2), 5) - assembly)})
steps = [sides(DIODE), sides(DIODE, IC), sides(DIODE, IC, SOCKET)]
for name, n, before, after in (('ダイオード', 68, 0, steps[0]), ('IO エキスパンダー', 2, steps[0], steps[1]), ('MX スイッチ用ソケット', 68, steps[1], steps[2])):
    parts.append({'part': name, 'where': '左右の基板', 'count': n, 'state': '手はんだ', 'cost': yen(after - before)})

shopping = [{'part': n, 'shop': s, 'amount': a, 'cost': c} for n, s, a, c in SHOP]
extra = [
    {'item': 'ケース (安い樹脂)', 'range': '約 3,700 円', 'note': '室温なら第一候補。長く持つときと暑いときに弱い'},
    {'item': 'ケース (ナイロン)', 'range': '約 10,000〜15,000 円', 'note': '樹脂かナイロンの、どちらか片方'},
    {'item': 'スイッチとキーキャップ 68 個', 'range': '約 7,000〜20,000 円', 'note': '推測。手持ちを使えば要らない'},
    {'item': '電池', 'range': '未定', 'note': '後から足す。国内で買える品はまだ見つけていない'},
    {'item': 'ボール、ねじ、磁石、ゴム足', 'range': '未計算', 'note': ''},
    {'item': '国内の店の送料、ケースの送料、通関の手数料', 'range': '未計算', 'note': 'マルツの送料は、接点とケーブルを一緒に頼むと無料になる見込み'}]

code = {'label': 'cost.py', 'value': pathlib.Path(__file__).read_text(), 'type': 'code', 'lang': 'python'}
for name, rows, meta in (('options', options, [code]), ('boards', boards, [code]), ('items', items, [code]), ('parts', parts, [code]), ('shopping', shopping, [code]), ('extra', extra, [])):
    (OUT / f'{name}.json').write_text(json.dumps({'rows': rows, 'meta': meta}, ensure_ascii=False))
for r in options:
    print(r['id'], {k: int(r[k]) for k in ('hand', 'pcb', 'hands', 'centre', 'shop', 'ship', 'tax', 'total')})
for r in boards + parts:
    print(list(r.values()))
for r in items:
    print(r['id'], r['label'], r['kind'], r['count'], r['cost'])
print('図の合計', sum(b['cost'] for b in boards), '部品ごとの合計', sum(p['cost'] for p in parts if p['state'] == '頼む'), '実装費', yen(assembly), '国内', sum(s['cost'] for s in shopping))
