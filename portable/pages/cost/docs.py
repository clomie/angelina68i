"""費用のページを Claude のアーティファクト (Data 型) に書き込むときの文書を、output/pages/cost/docs/ に作る。

引数は、「部品を載せた基板」のページの URL と、アップロードした JSON の番号 (options, boards, parts, shopping, extra, items, drawing の順) である。
"""

import datetime
import json
import pathlib
import sys

HERE = pathlib.Path(__file__).resolve().parent
OUT = HERE.parents[1] / 'output/pages/cost/docs'
OUT.mkdir(parents=True, exist_ok=True)
url, *blobs = sys.argv[1:]
T = {
    'options': ('作り方ごとの費用', '基板と部品の値段から cost.py で計算した見込み。'),
    'boards': ('基板ごとの費用', '製造、国内で買う部品、送料と税を、基板と共通の分に割り当てた見込み。'),
    'parts': ('業者に付けてもらうと増える額', 'JLCPCB の料金表から計算した目安。'),
    'shopping': ('国内の店で買う部品', '2026年12月31日から2027年1月2日に店のページで見た税込みの価格。送料は含まない。'),
    'extra': ('Sample: 合計に含めていない物の目安', 'ケースは重さからの計算、スイッチとキーキャップは推測で書いた。ねじ、磁石、送料は2027年1月3日に店のページで見た。'),
    'items': ('基板の中の費目', '基板ごとの費用を、板の製造と部品に分けた見込み。'),
    'drawing': ('図の形', 'KiCad の基板データから取り出した、基板と部品の形と位置。'),
}
now = datetime.datetime.now(datetime.timezone.utc).isoformat(timespec='seconds')
page = (HERE / 'page.html').read_text(encoding='utf-8')
assert page.count('href="../boards/"') == 1
out = {'dash_meta': {'title': '3分割キーボードの費用', 'lang': 'ja'}, 'files_index': {'text': page.replace('href="../boards/"', f'href="{url}"')}}
for (k, (t, d)), blob in zip(T.items(), blobs, strict=True):
    out['ds_' + k] = {
        'title': t,
        'description': d,
        'source': {'kind': 'file', 'url': '/_blob/' + blob, 'name': k + '.json', 'format': 'json'},
        'updated': {'at': now, 'by': 'Claude'},
    }
for k, v in out.items():
    (OUT / f'{k}.json').write_text(json.dumps(v, ensure_ascii=False), encoding='utf-8')
print(list(out))
