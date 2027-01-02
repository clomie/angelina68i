# 設計のページ

設計を目で確かめるための 3 つの Web ページである。どれも、基板とケースの設計データから作る。

| フォルダー | ページ | 内容 |
|---|---|---|
| `boards/` | 部品を載せた基板 | 部品を載せた基板を、指やマウスで回して見る。基板どうしのつなぎ方も示す |
| `solder/` | 手はんだの細かさ | はんだ付けする端子の大きさと数、買う物、付ける順番、電線の長さと色、組み立て図 |
| `cost/` | 3分割キーボードの費用 | 1 台の費用の見込みと、基板ごとの内訳、1 つ前の設計との違い、実装を業者に頼むと増える額 |

## 作り方

macOS に KiCad 10 と Python 3.13 を入れ、`portable/` で次のように実行する。数分かかる。

```
python3.13 -m venv .venv
.venv/bin/pip install -r pages/requirements.txt
pages/build.sh
```

`portable/output/pages/` に書き出す。途中のデータは、その中の `work/` に置く。
最後に、次のように見る。「部品を載せた基板」はデータを別のファイルから読み込むため、HTML のファイルを直接開いても表示できない。

```
python3 -m http.server 8000 --bind 127.0.0.1 --directory output/pages
```

ブラウザで `http://127.0.0.1:8000/boards/`・`/solder/`・`/cost/` を開く。

GitHub Actions の「[portable のページ](https://github.com/clomie/angelina68i/actions/workflows/portable-pages.yml)」でも作る。
実行結果のページの Artifacts にある `portable-pages` をダウンロードし、展開したフォルダーを同じ方法で見る。

## ファイル

| ファイル | 内容 |
|---|---|
| `build.sh` | 下のスクリプトを順に実行する |
| `boards/parts3d.py` | KiCad に 3D の形が無い部品を、図面の寸法から簡単な形で作る |
| `boards/attach.py` | 部品に 3D の形を付けた基板と、外した基板を、作業用に書き出す |
| `boards/fit.py`、`boards/cables.py` | 電線と電池の線の道、電線の長さと色を決める |
| `boards/pack.py`、`boards/index.html` | ページのデータと画像、ページの本体 |
| `solder/joints.py` | 端子の数と間隔を表示し、端子の形と数を取り出す |
| `solder/images.py` | 組み立て図の PDF を画像に直す |
| `solder/page.py`、`solder/page.html` | 部品の一覧と値段、ページの本体 |
| `cost/drawing.py` | 図の形を取り出す |
| `cost/cost.py` | 費用を計算する。料金と部品の単価もここに書いてある |
| `cost/page.html`、`cost/preview.py` | ページの本体と、それを単体で開ける HTML にするスクリプト |
| `cost/docs.py` | Claude のアーティファクトに書き込む文書を作る |

## 設計を変えたとき

基板・ケース・`tools/shops.csv` を変えたら、`build.sh` で作り直す。
次の所は設計データから作れないため、手で直す。

- 3 つの HTML にある説明の文。部品の付け方や個数を書いた所もある。
- `solder/page.html` の、端子の数と合計金額。`solder/joints.py` が表示する数から計算する。
- 部品の値段。`cost/cost.py` の `SHOP` と、`solder/page.py` の `STOCK` の両方にある。合計が一致することを確かめる。個数が部品表と違うと、`cost.py` が止まる。
- `cost/cost.py` にある、JLCPCB の見積もり画面で読んだ基板代。
- `cost/drawing.py` の `LABELS`。図に金額を書く位置である。
- `boards/cables.py` と `boards/fit.py` にある、電線の道と切る長さ、部品の形。`cables.py --check` が「問題なし」以外を表示したら、道か長さを直す。

## Claude のアーティファクト

同じ 3 つのページを、Claude のアーティファクトにも置いている。作り直したら、そちらも更新して内容をそろえる。

- 「部品を載せた基板」と「手はんだの細かさ」では、`output/pages/` の `boards/` と `solder/` をそのまま保存する。
- 「3分割キーボードの費用」は、表とグラフの部品を Claude が用意する型 (Data) で作っている。
  `output/pages/cost/` の JSON を先にアップロードし、その番号を `cost/docs.py` に渡して、できた文書を書き込む。
  ここで作る `cost/index.html` は、型の関数と配色を、このページが使う分だけまねた物である。数字と図は同じだが、文字や色は少し違う。
